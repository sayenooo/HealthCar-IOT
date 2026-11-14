from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import importlib.util
import json
import pytest

file=Path(__file__).resolve().parents[1]/'scripts/inspect_cao_gis_archive.py'
spec=importlib.util.spec_from_file_location('cao_inventory',file)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def sample_zip(tmp_path, members):
    archive=tmp_path/'GIS.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED) as z:
        for name,data in members:z.writestr(name,data)
    return archive

def test_header_only_and_always_never_independent_validation(tmp_path):
    zipfile=sample_zip(tmp_path,[('GIS/vehicle0001.csv',
        b'volt,current,soc,max_single_volt,min_single_volt,max_temp,min_temp,timestamp\n1,2,3,4,5,6,7,8\n'),
        ('GIS/model.pkl',b'not a pickle parser'),('readme.txt',b'notice')])
    result=mod.inspect(zipfile)
    assert result['files_total']==3
    assert result['formats']=={'.csv':1,'.pkl':1,'.txt':1}
    assert result['csv_schema_samples'][0]['column_count']==8
    assert result['fault_labels_inspected'] is False
    assert result['sensor_semantics_verified'] is False
    assert result['vehicle_nonoverlap_confirmed'] is False
    assert result['independent_battery_ev_validation'] is False
    assert result['models_trained'] is False
    assert len(result['archive_sha256'])==64

def test_pickle_only_archive_inventory_no_execution(tmp_path):
    archive=sample_zip(tmp_path,[('GIS/suspicious.pkl',b'\x80\x04evil')])
    assert mod.inspect(archive)['csv_schema_samples']==[]

def test_zip_path_traversal_refused(tmp_path):
    archive=sample_zip(tmp_path,[('../escape.csv',b'a,b\n1,2')])
    with pytest.raises(mod.ArchiveInventoryError,match='unsafe ZIP'):
        mod.inspect(archive)

def test_bad_zip_is_blocked(tmp_path):
    archive=tmp_path/'GIS.zip';archive.write_bytes(b'bad')
    assert mod.main(['--archive',str(archive)])==2

def test_no_raw_rows_returned(tmp_path):
    archive=sample_zip(tmp_path,[('vehicle.csv',b'current,soc\nSECRET_USER_VALUE,42\n')])
    result=mod.inspect(archive)
    assert 'SECRET_USER_VALUE' not in json.dumps(result)
    assert 'current' in json.dumps(result)

def test_other_zip_name_allowed_but_not_approved(tmp_path):
    archive=sample_zip(tmp_path,[('inside.txt',b'ok')])
    renamed=tmp_path/'foo.zip';archive.rename(renamed)
    assert mod.inspect(renamed)['status']=='ZIP_STRUCTURE_ONLY_EXTERNAL_EV_VALIDATION_OPEN'
