"""Read-only structural inventory for Cao et al. GIS.zip (NOT EV validation).

Reads ONLY ZIP central directory and CSV column header fragments.
Never extracts archive members, unpickles content, trains or scores a model.
"""
from __future__ import annotations
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile

MAX_ARCHIVE = 3 * 1024**3
MAX_MEMBER_ENTRIES = 200000
MAX_PREVIEW_FILES = 12
MAX_CSV_HEADER_BYTES = 16384

class ArchiveInventoryError(ValueError):
    pass

def need(ok, message):
    if not ok:
        raise ArchiveInventoryError(message)

def file_sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as file:
        while chunk := file.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()

def safe_members(infos):
    need(len(infos) <= MAX_MEMBER_ENTRIES, 'archive entry count exceeds inventory limit')
    for info in infos:
        p = PurePosixPath(info.filename.replace('\\','/'))
        need(not p.is_absolute() and '..' not in p.parts and '\x00' not in info.filename,
             'unsafe ZIP member path encountered')
        mode = info.external_attr >> 16
        need(not stat.S_ISLNK(mode), 'ZIP symbolic link refused')
        need(info.file_size >= 0 and info.compress_size >= 0, 'invalid member size')
        yield info

def csv_columns(archive, info):
    # No observation rows are read; a truncated first-line header is sufficient
    # for pilot inventory but NEVER verifies field units, meaning, or labels.
    with archive.open(info) as stream:
        prefix = stream.readline(MAX_CSV_HEADER_BYTES)
    first = prefix.split(b'\n',1)[0].split(b'\r',1)[0]
    need(len(first) < MAX_CSV_HEADER_BYTES, 'CSV header exceeds maximum safe preview')
    try:
        decoded = first.decode('utf-8-sig')
        encoding = 'utf-8-sig'
    except UnicodeDecodeError:
        decoded = first.decode('gb18030', errors='replace')
        encoding = 'gb18030-replacement'
    columns = next(csv.reader(io.StringIO(decoded)), [])
    return {'column_count':len(columns),'column_headers':columns[:35],
            'header_encoding':encoding,'not_signal_validated':True}

def inspect(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(), 'local GIS ZIP missing or unsafe')
    need(path.suffix.lower()=='.zip', 'expected downloaded GIS.zip, not a pickle or extracted directory')
    need(0 < path.stat().st_size <= MAX_ARCHIVE, 'GIS ZIP must be 0-3 GiB for this metadata-only pilot')
    need(zipfile.is_zipfile(path), 'not a valid ZIP central directory')
    digest=file_sha256(path)
    with zipfile.ZipFile(path) as archive:
        entries = list(safe_members(archive.infolist()))
        files = [x for x in entries if not x.is_dir()]
        formats=Counter((PurePosixPath(x.filename).suffix.lower() or '<none>') for x in files)
        csvs=[x for x in files if x.filename.lower().endswith('.csv')]
        headers=[]
        for info in csvs[:MAX_PREVIEW_FILES]:
            # A sample fragment only. Never classify source compatibility by
            # guessed variable names; its semantics are still unknown.
            try:
                meta=csv_columns(archive,info)
            except (ArchiveInventoryError,UnicodeError,zipfile.BadZipFile,RuntimeError) as exc:
                meta={'preview_error_type':type(exc).__name__}
            headers.append(meta)
    return {'status':'ZIP_STRUCTURE_ONLY_EXTERNAL_EV_VALIDATION_OPEN',
            'archive_basename':path.name,'archive_bytes':path.stat().st_size,
            'archive_sha256':digest,'files_total':len(files),
            'formats':dict(sorted(formats.items())),
            'csv_schema_samples':headers,
            'fault_labels_inspected':False,
            'vehicle_nonoverlap_confirmed':False,
            'sensor_semantics_verified':False,
            'models_trained':False,'external_evs_scored':0,
            'independent_battery_ev_validation':False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',required=True,type=Path)
    args=p.parse_args(argv)
    try:
        result=inspect(args.archive)
        code=0
    except (ArchiveInventoryError, OSError, ValueError, zipfile.BadZipFile, RuntimeError) as exc:
        result={'status':'BLOCKED_STRUCTURE_NOT_READ','error_type':type(exc).__name__,
                'reason':str(exc)[:200],
                'independent_battery_ev_validation':False}
        code=2
    print(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False))
    return code

if __name__=='__main__':
    raise SystemExit(main())
