"""Strict decoder for ONE SHA-pinned original charging-monitoring research Parquet source.

Not a general Parquet decoder. Used only after the original Charging ZIP and
the embedded processed-grid SHA have been independently verified. Requires
'thrift', NumPy, pandas and the host's libsnappy.so.1; otherwise use PyArrow.
"""
import ctypes
import hashlib

import numpy as np
import pandas as pd
from thrift.Thrift import TType
from thrift.protocol import TCompactProtocol
from thrift.transport import TTransport

GRID_SHA = "e5598a49be5c4584e7c1329a38712ffbb53dc8a7a88cf127e50d1174bf198cd3"
ROWS = 237582
COLUMNS = (
    "time_s", "trial_id", "current", "current_age_s", "current_source_s",
    "voltage", "voltage_age_s", "voltage_source_s", "status", "status_age_s",
    "status_source_s", "temperature", "temperature_age_s", "temperature_source_s",
    "soc", "soc_age_s", "soc_source_s",
)


def _thrift(protocol, kind, depth=0):
    if depth > 24:
        raise ValueError("unexpected Parquet metadata nesting")
    scalars = {
        TType.BOOL: protocol.readBool, TType.BYTE: protocol.readByte,
        TType.I16: protocol.readI16, TType.I32: protocol.readI32,
        TType.I64: protocol.readI64, TType.DOUBLE: protocol.readDouble,
        TType.STRING: protocol.readBinary,
    }
    if kind in scalars:
        return scalars[kind]()
    if kind == TType.STRUCT:
        protocol.readStructBegin()
        fields = {}
        while True:
            _, field_type, field_id = protocol.readFieldBegin()
            if field_type == TType.STOP:
                break
            fields[field_id] = _thrift(protocol, field_type, depth+1)
            protocol.readFieldEnd()
        protocol.readStructEnd()
        return fields
    if kind in (TType.LIST, TType.SET):
        subtype, length = (protocol.readListBegin() if kind == TType.LIST
                           else protocol.readSetBegin())
        if length > 100000:
            raise ValueError("oversized source metadata list")
        items = [_thrift(protocol, subtype, depth+1) for _ in range(length)]
        protocol.readListEnd() if kind == TType.LIST else protocol.readSetEnd()
        return items
    if kind == TType.MAP:
        key_type, value_type, length = protocol.readMapBegin()
        pairs = [(_thrift(protocol, key_type, depth+1),
                  _thrift(protocol, value_type, depth+1))
                 for _ in range(length)]
        protocol.readMapEnd()
        return pairs
    raise ValueError("unsupported original Parquet metadata type")


def _varint(stream, position):
    number = 0
    for shift in range(0,70,7):
        if position >= len(stream):
            raise ValueError("truncated RLE stream")
        byte = stream[position]
        position += 1
        number |= (byte & 127) << shift
        if byte < 128:
            return number, position
    raise ValueError("RLE varint overflow")


def _hybrid(encoded, bitwidth, required):
    if not (0 <= bitwidth <= 20 and 0 <= required <= ROWS):
        raise ValueError("source RLE width/count outside fixed schema")
    results = []
    cursor = 0
    while len(results) < required:
        header, cursor = _varint(encoded, cursor)
        if header & 1:
            count = (header >> 1) * 8
            if count == 0:
                raise ValueError("empty packed RLE group")
            size = (count * bitwidth + 7) // 8
            if count > ROWS+16 or cursor+size > len(encoded):
                raise ValueError("truncated source bitpack")
            if bitwidth:
                bits = np.unpackbits(
                    np.frombuffer(encoded[cursor:cursor+size], dtype=np.uint8),
                    bitorder="little",
                )
                powers = 1 << np.arange(bitwidth, dtype=np.int64)
                matrix = bits[:count*bitwidth].reshape(count,bitwidth).astype(np.int64)
                results.extend((matrix @ powers).tolist())
            else:
                results.extend([0]*count)
            cursor += size
        else:
            count = header >> 1
            if count == 0:
                raise ValueError("empty RLE group")
            size = (bitwidth+7)//8
            if count > ROWS+16 or cursor+size > len(encoded):
                raise ValueError("truncated source RLE run")
            value = int.from_bytes(encoded[cursor:cursor+size],"little") if size else 0
            results.extend([value]*count)
            cursor += size
        if len(results) > ROWS+16:
            raise ValueError("original source RLE overrun")
    return np.asarray(results[:required],dtype=np.int64)


def _plain_dictionary(data, physical_type, number):
    if physical_type in (2,5):
        if len(data) != number*8:
            raise ValueError("unexpected numeric dictionary byte count")
        return np.frombuffer(data,dtype="<i8" if physical_type==2 else "<f8")
    if physical_type == 6:
        values = []
        cursor = 0
        for _ in range(number):
            if cursor+4 > len(data):
                raise ValueError("truncated source string dictionary")
            n = int.from_bytes(data[cursor:cursor+4],"little")
            cursor += 4
            if n > 256 or cursor+n > len(data):
                raise ValueError("invalid source string dictionary")
            values.append(data[cursor:cursor+n].decode("utf-8"))
            cursor += n
        if cursor != len(data):
            raise ValueError("unexpected dictionary bytes")
        return values
    raise ValueError("unsupported original source physical type")


def _read_column(source, metadata, snappy):
    name = metadata[3][0].decode("utf-8")
    if metadata[4]!=1 or metadata[2]!=[0,3,8] or metadata[5]!=ROWS:
        raise ValueError("unexpected original column compressor/encoding")
    cursor = metadata.get(11,metadata[9])
    end = cursor + metadata[7]
    dictionary = None
    data = []
    while cursor < end:
        buffer = TTransport.TMemoryBuffer(source[cursor:cursor+1024])
        page = _thrift(TCompactProtocol.TCompactProtocol(buffer),TType.STRUCT)
        start = cursor+buffer._buffer.tell()
        after = start+page[3]
        if after > end:
            raise ValueError("source Parquet page outside column")
        compressed = source[start:after]
        input_buffer = ctypes.create_string_buffer(compressed,len(compressed))
        decoded_length = ctypes.c_size_t(0)
        if snappy.snappy_uncompressed_length(
            input_buffer,len(compressed),ctypes.byref(decoded_length)
        ) != 0 or decoded_length.value!=page[2]:
            raise ValueError("original Snappy decompressed-size mismatch")
        dest = ctypes.create_string_buffer(decoded_length.value)
        if snappy.snappy_uncompress(
            input_buffer,len(compressed),dest,ctypes.byref(decoded_length)
        ) != 0:
            raise ValueError("corrupt original Snappy page")
        decompressed = dest.raw
        if page[1] == 2:
            if dictionary is not None or page[7][2] != 0:
                raise ValueError("unexpected dictionary page")
            dictionary = _plain_dictionary(decompressed,metadata[1],page[7][1])
        elif page[1] == 0:
            if dictionary is None:
                raise ValueError("missing original source dictionary")
            fields = page[5]
            if fields[2] not in (0,8) or [fields[3],fields[4]] != [3,3]:
                raise ValueError("unexpected source page encoding")
            n = fields[1]
            level_length = int.from_bytes(decompressed[:4],"little")
            if level_length > len(decompressed)-4:
                raise ValueError("truncated original definition levels")
            defined = _hybrid(decompressed[4:4+level_length],1,n)
            if not np.isin(defined,[0,1]).all():
                raise ValueError("invalid source definition levels")
            values_raw = decompressed[4+level_length:]
            if fields[2] == 8:
                if not values_raw:
                    raise ValueError("missing source index stream")
                idx = _hybrid(values_raw[1:],values_raw[0],int(defined.sum()))
                if len(idx) and (int(idx.max())>=len(dictionary) or int(idx.min())<0):
                    raise ValueError("original source dictionary index out of range")
                values = iter(dictionary[int(i)] for i in idx)
            elif fields[2] == 0 and metadata[1] == 5:
                if len(values_raw) != int(defined.sum())*8:
                    raise ValueError("malformed original double-precision value page")
                values = iter(np.frombuffer(values_raw,dtype="<f8"))
            else:
                raise ValueError("unsupported original non-dictionary source page")
            data.extend(next(values) if flag else None for flag in defined)
        else:
            raise ValueError("unsupported original source Parquet page kind")
        cursor = after
    if cursor != end or len(data) != ROWS:
        raise ValueError("incomplete original source column "+name)
    return name,data


def decode_pinned_grid(raw):
    """Decode only exact original Charging 100ms grid bytes to DataFrame.

    Caller must first establish the original ZIP SHA as well; arbitrary data
    or generic Parquet files are never allowed through this experimental path.
    """
    if not isinstance(raw,bytes) or len(raw)>20000000 or hashlib.sha256(raw).hexdigest()!=GRID_SHA:
        raise ValueError("unapproved original Charging grid SHA-256")
    if raw[:4]!=b"PAR1" or raw[-4:]!=b"PAR1":
        raise ValueError("bad original source Parquet framing")
    meta_bytes = int.from_bytes(raw[-8:-4],"little")
    if not (0<meta_bytes<100000 and meta_bytes+8<len(raw)):
        raise ValueError("unexpected original source footer")
    footer = _thrift(
        TCompactProtocol.TCompactProtocol(
            TTransport.TMemoryBuffer(raw[-8-meta_bytes:-8])
        ),TType.STRUCT
    )
    if footer[3]!=ROWS or len(footer[4])!=1 or len(footer[4][0][1])!=17:
        raise ValueError("original source Parquet dimensions changed")
    metadata = [chunk[3] for chunk in footer[4][0][1]]
    names = [col[3][0].decode("utf-8") for col in metadata]
    if tuple(names) != COLUMNS:
        raise ValueError("original source Parquet schema changed")
    try:
        snappy = ctypes.CDLL("libsnappy.so.1")
    except OSError as exc:
        raise ImportError("source-only decoder requires system libsnappy.so.1") from exc
    snappy.snappy_uncompressed_length.argtypes = (
        ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p)
    snappy.snappy_uncompress.argtypes = (
        ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_void_p)
    columns = dict(_read_column(raw,col,snappy) for col in metadata)
    frame = pd.DataFrame(columns)
    for key in COLUMNS:
        if key!="trial_id":
            frame[key] = pd.to_numeric(frame[key],errors="raise")
    if len(frame)!=ROWS or frame.trial_id.nunique()!=313 or not frame.trial_id.notna().all():
        raise ValueError("decoded original Charging grid source identity/row inventory differs")
    return frame
