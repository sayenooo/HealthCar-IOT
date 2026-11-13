"""Strict decoder for ONE SHA-pinned original CUPRA research Parquet source.

Not a general Parquet decoder. Used only after the original Thermal ZIP and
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

GRID_SHA = "a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe"
ROWS = 90579
COLUMNS = (
    "time", "asset_id", "session_id",
    "temp", "temp_age_s", "temp_source_time",
    "stator", "stator_age_s", "stator_source_time",
    "speed", "speed_age_s", "speed_source_time",
    "ambient", "ambient_age_s", "ambient_source_time",
    "aux", "aux_age_s", "aux_source_time",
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
            if [fields[2],fields[3],fields[4]] != [8,3,3]:
                raise ValueError("unexpected source page encoding")
            n = fields[1]
            level_length = int.from_bytes(decompressed[:4],"little")
            if level_length > len(decompressed)-4:
                raise ValueError("truncated original definition levels")
            defined = _hybrid(decompressed[4:4+level_length],1,n)
            if not np.isin(defined,[0,1]).all():
                raise ValueError("invalid source definition levels")
            indices = decompressed[4+level_length:]
            if not indices:
                raise ValueError("missing source index stream")
            idx = _hybrid(indices[1:],indices[0],int(defined.sum()))
            if len(idx) and (int(idx.max())>=len(dictionary) or int(idx.min())<0):
                raise ValueError("original source dictionary index out of range")
            values = iter(dictionary[int(i)] for i in idx)
            data.extend(next(values) if flag else None for flag in defined)
        else:
            raise ValueError("unsupported original source Parquet page kind")
        cursor = after
    if cursor != end or len(data) != ROWS:
        raise ValueError("incomplete original source column "+name)
    return name,data



def original_source_timestamp(column, series):
    """Restore the original sensor's microsecond clock from float64 nanoseconds.

    The one approved Thermal grid stores ambient_source_time as float64
    nanoseconds, with up to 128 ns IEEE754 representation residue. The
    original source timestamps and age_s are millisecond precision. Round
    only this column to microseconds, not source values or target times.
    This source-specific rule is allowed only under the pinned grid SHA.
    """
    parsed = pd.to_datetime(series, unit="ns")
    if column == "ambient_source_time":
        parsed = parsed.dt.round("us")
    return parsed


def decode_pinned_grid(raw):
    """Decode only exact original Thermal 10-second grid bytes to DataFrame.

    Caller must first establish the original ZIP SHA as well; arbitrary data
    or generic Parquet files are never allowed through this experimental path.
    """
    if not isinstance(raw,bytes) or len(raw)>20000000 or hashlib.sha256(raw).hexdigest()!=GRID_SHA:
        raise ValueError("unapproved original Thermal grid SHA-256")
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
    if footer[3]!=ROWS or len(footer[4])!=1 or len(footer[4][0][1])!=18:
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
        if key=="time" or key.endswith("_source_time"):
            frame[key] = original_source_timestamp(key, frame[key])
        elif key not in ("asset_id","session_id"):
            frame[key] = pd.to_numeric(frame[key],errors="raise")
    if frame.groupby("asset_id").size().to_dict() != {
        "CUP2":27109,"CUP3":6958,"CUP4":34934,"CUP5":21578
    } or frame.session_id.nunique()!=1683:
        raise ValueError("decoded original Thermal source inventory differs")
    return frame
