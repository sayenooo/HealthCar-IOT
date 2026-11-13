"""Offline synthetic tests for the one-file original Thermal Parquet fallback.

No alternate real/source ZIP is introduced. Full original-grid acceptance
remains a separate private-package run; these tests exercise only decoding.
"""
import io
import os
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import read_pinned_thermal_grid as reader


def test_rle_runs_and_little_endian_bit_packed_index_groups():
    assert reader._hybrid(bytes([0x08,0x01]),1,4).tolist()==[1,1,1,1]
    assert reader._hybrid(bytes([0x03,0xAA]),1,8).tolist()==[0,1,0,1,0,1,0,1]
    assert reader._hybrid(bytes([0x03,0xE4,0xE4]),2,8).tolist()==[0,1,2,3,0,1,2,3]
    assert reader._hybrid(bytes([0x08,0x0D]),4,4).tolist()==[13]*4


def test_source_dictionary_double_and_text_encoding():
    import struct
    raw=struct.pack('<ddd',-15.25,0.,18.5)
    assert np.allclose(reader._plain_dictionary(raw,5,3),[-15.25,0,18.5])
    encoded=(3).to_bytes(4,'little')+b'ABC'+(2).to_bytes(4,'little')+b'xy'
    assert reader._plain_dictionary(encoded,6,2)==['ABC','xy']


def test_refuse_any_altered_original_grid_without_trying_to_parse():
    with pytest.raises(ValueError,match='unapproved original Thermal grid'):
        reader.decode_pinned_grid(b'PAR1'+b'\0'*100+b'PAR1')
    with pytest.raises(ValueError,match='unapproved original Thermal grid'):
        reader.decode_pinned_grid(b'')


def test_truncated_dictionary_and_bad_rle_fail_closed():
    with pytest.raises(ValueError,match='truncated source string dictionary'):
        reader._plain_dictionary(b'\x03\x00\x00',6,1)
    with pytest.raises(ValueError,match='truncated'):
        reader._hybrid(bytes([0x03]),2,8)
    with pytest.raises(ValueError,match='outside fixed schema'):
        reader._hybrid(b'\0',21,1)
