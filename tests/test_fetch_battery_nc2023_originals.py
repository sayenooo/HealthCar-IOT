"""Offline adversarial tests for public original-source downloader (no network)."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import pytest

SOURCE = Path(__file__).resolve().parents[1]/'scripts/fetch_battery_nc2023_originals.py'
spec=importlib.util.spec_from_file_location('frozen_nc2023_dl',SOURCE)
dl=importlib.util.module_from_spec(spec)
spec.loader.exec_module(dl)


def fixture(tmp_path):
    origin=tmp_path/'research'
    path=origin/'data/source_audit/fault_metadata.json'
    path.parent.mkdir(parents=True)
    originals={name:(name*9).encode('utf-8') for name in dl.ALLOWED}
    rows=[{'name':name,'size':len(data),
           'computed_md5':hashlib.md5(data).hexdigest(),
           'download_url':f'https://ndownloader.figshare.com/files/{dl.ALLOWED[name]}'}
          for name,data in originals.items()]
    payload=json.dumps({'files':rows,'download_disabled':False})
    path.write_text(payload)
    freeze=origin/'protocols/feature_augmentation_v11_freeze.json'
    freeze.parent.mkdir(parents=True)
    freeze.write_text(json.dumps({'stage':'DEVELOPMENT_ONLY',
        'hashes':{'data/source_audit/fault_metadata.json':
                  hashlib.sha256(path.read_bytes()).hexdigest()}}))
    return origin,path,freeze,originals


def original_records(path,freeze,origin):
    return dl.pinned_manifest(frozen=freeze,source=path,battery=origin)


def test_offline_three_exact_originals_downloaded_and_idempotently_verified(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    urls=[]
    def local_response(url):
        urls.append(url)
        file_id=int(url.rsplit('/',1)[1])
        name=next(k for k,v in dl.ALLOWED.items() if v==file_id)
        return io.BytesIO(files[name])
    dest=tmp_path/'safe_source_dir'
    first=dl.fetch_to_directory(dest,records,opener=local_response)
    assert len(first)==3
    assert {x['status'] for x in first}=={'DOWNLOADED_AND_VERIFIED'}
    second=dl.fetch_to_directory(dest,records,opener=lambda _:pytest.fail('network used'))
    assert {x['status'] for x in second}=={'PRESENT_AND_VERIFIED'}
    assert len(urls)==3
    assert not list(dest.glob('*.part'))

@pytest.mark.parametrize('change',[
    lambda rows: rows[0].update(download_url='https://hostile.example/battery'),
    lambda rows: rows[0].update(name='../../x.tar.gz'),
    lambda rows: rows[0].update(computed_md5='x'*32),
    lambda rows: rows.pop(),
    lambda rows: rows[1].update(name=rows[0]['name']),
])
def test_wrong_or_tampered_public_manifest_does_not_run(tmp_path,change):
    origin,path,freeze,_=fixture(tmp_path)
    payload=json.loads(path.read_text())
    change(payload['files'])
    path.write_text(json.dumps(payload))
    # Even if someone tries to recompute the freeze, allowlist should block.
    freeze.write_text(json.dumps({'stage':'DEVELOPMENT_ONLY','hashes':{
        'data/source_audit/fault_metadata.json':
        hashlib.sha256(path.read_bytes()).hexdigest()}}))
    with pytest.raises(dl.SourceDownloadError):
        original_records(path,freeze,origin)


def test_same_size_corruption_refused_before_download(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources';dest.mkdir()
    first=records[0]
    (dest/first['name']).write_bytes(b'Z'*first['size'])
    with pytest.raises(dl.SourceDownloadError,match='MD5'):
        dl.fetch_to_directory(dest,records,opener=lambda _:pytest.fail('network used'))


def test_partial_file_blocks_without_overwrite(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources';dest.mkdir()
    (dest/(records[0]['name']+'.part')).write_bytes(b'forensic_partial')
    with pytest.raises(dl.SourceDownloadError,match='incomplete'):
        dl.fetch_to_directory(dest,records,opener=lambda _:pytest.fail('network used'))


def test_corrupt_in_transit_keeps_part_and_prevents_valid_rename(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources'
    class WrongBytes(io.BytesIO):
        def __init__(self):super().__init__(b'X'*records[0]['size'])
    with pytest.raises(dl.SourceDownloadError,match='mismatch'):
        dl.fetch_to_directory(dest,records,opener=lambda _:WrongBytes())
    assert (dest/(records[0]['name']+'.part')).exists()
    assert not (dest/records[0]['name']).exists()


def test_bad_frozen_manifest_hash_fails_closed(tmp_path):
    origin,path,freeze,_=fixture(tmp_path)
    path.write_text(path.read_text()+' ')
    with pytest.raises(dl.SourceDownloadError,match='frozen SHA256'):
        original_records(path,freeze,origin)
