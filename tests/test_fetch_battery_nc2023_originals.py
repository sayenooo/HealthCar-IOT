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


def test_oversized_partial_file_blocks_before_network(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources';dest.mkdir()
    (dest/(records[0]['name']+'.part')).write_bytes(b'X'*(records[0]['size']+1))
    with pytest.raises(dl.SourceDownloadError,match='existing partial'):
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


class FakeRange(io.BytesIO):
    def __init__(self, data, *, offset, size, url, status=206, content_range=None):
        super().__init__(data)
        self.status=status
        self.headers={'Content-Range': content_range if content_range is not None
                      else f'bytes {offset}-{size-1}/{size}'}
        self.url=url
    def geturl(self): return self.url


def test_resume_valid_http_206_range_and_complete_original_md5(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources';dest.mkdir()
    first=records[0];source=files[first['name']]
    prefix=len(source)//3
    (dest/(first['name']+'.part')).write_bytes(source[:prefix])
    observed=[]
    def opener(request):
        if isinstance(request,str):
            name=next(n for n,file_id in dl.ALLOWED.items() if request.endswith(str(file_id)))
            return io.BytesIO(files[name])
        assert isinstance(request,dl.urllib.request.Request)
        assert request.headers['Range']==f'bytes={prefix}-'
        assert request.headers['Accept-encoding']=='identity'
        observed.append(request)
        return FakeRange(source[prefix:],offset=prefix,size=len(source),url=first['url'])
    result=dl.fetch_to_directory(dest,records,opener=opener)
    assert len(observed)==1
    assert result[0]['status']=='RESUMED_AND_VERIFIED'
    assert (dest/first['name']).read_bytes()==source
    assert not (dest/(first['name']+'.part')).exists()
    assert dl.fetch_to_directory(dest,records,opener=lambda _:pytest.fail('network call'))[0]['status']=='PRESENT_AND_VERIFIED'


@pytest.mark.parametrize('status,content_range',[
    (200,None),
    (206,'bytes 0-5/100'),
    (206,'bytes 0-999/999'),
])
def test_resume_refuses_server_that_ignores_or_forges_ranges(tmp_path,status,content_range):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    first=records[0];payload=files[first['name']];prefix=len(payload)//4
    dest=tmp_path/'sources';dest.mkdir()
    part=dest/(first['name']+'.part');part.write_bytes(payload[:prefix])
    def wrong(_):
        return FakeRange(payload[prefix:],offset=prefix,size=len(payload),
                         url=first['url'],status=status,content_range=content_range)
    with pytest.raises(dl.SourceDownloadError,match='safe HTTP Range'):
        dl.fetch_to_directory(dest,records,opener=wrong)
    assert part.read_bytes()==payload[:prefix]
    assert not (dest/first['name']).exists()


def test_resume_detects_tampered_partial_even_if_remainder_is_correct(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    first=records[0];payload=files[first['name']];prefix=len(payload)//2
    dest=tmp_path/'sources';dest.mkdir()
    part=dest/(first['name']+'.part');part.write_bytes(b'Z'*prefix)
    def opener(request):
        if isinstance(request,str):
            name=next(n for n,ident in dl.ALLOWED.items() if request.endswith(str(ident)))
            return io.BytesIO(files[name])
        return FakeRange(payload[prefix:],offset=prefix,size=len(payload),url=first['url'])
    with pytest.raises(dl.SourceDownloadError,match='size/MD5 mismatch'):
        dl.fetch_to_directory(dest,records,opener=opener)
    assert part.stat().st_size==len(payload)
    assert not (dest/first['name']).exists()


def test_completed_partial_verified_without_any_network(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'sources';dest.mkdir()
    for rec in records:
        (dest/(rec['name']+'.part')).write_bytes(files[rec['name']])
    results=dl.fetch_to_directory(dest,records,
                                  opener=lambda _:pytest.fail('network used'))
    assert len(results)==3
    assert all(x['status']=='RESUMED_AND_VERIFIED' for x in results)
    assert all((dest/r['name']).read_bytes()==files[r['name']] for r in records)


def test_midstream_failure_keeps_precisely_written_part_and_can_resume(tmp_path):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    first=records[0];payload=files[first['name']]
    dest=tmp_path/'sources'
    class Interrupted(io.BytesIO):
        def __init__(self,data):super().__init__(data);self.invocations=0
        def read(self,size):
            self.invocations+=1
            if self.invocations>1:raise ConnectionError('network interrupted')
            return super().read(7)
    with pytest.raises(ConnectionError,match='interrupted'):
        dl.fetch_to_directory(dest,records,opener=lambda _:Interrupted(payload))
    part=dest/(first['name']+'.part')
    assert part.read_bytes()==payload[:7]
    def resume(request):
        if isinstance(request,str):
            name=next(n for n,ident in dl.ALLOWED.items() if request.endswith(str(ident)))
            return io.BytesIO(files[name])
        assert request.headers['Range']=='bytes=7-'
        return FakeRange(payload[7:],offset=7,size=len(payload),url=first['url'])
    result=dl.fetch_to_directory(dest,records,opener=resume)
    assert result[0]['status']=='RESUMED_AND_VERIFIED'
    assert (dest/first['name']).read_bytes()==payload


def test_blocked_cli_explains_exact_technical_failure_without_claiming_pass(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(dl, 'pinned_manifest', lambda: [])
    def fail_download(target, records):
        raise dl.SourceDownloadError('server did not honor exact safe HTTP Range resume')
    monkeypatch.setattr(dl, 'fetch_to_directory', fail_download)
    assert dl.main(['--dest',str(tmp_path/'out')]) == 2
    record=json.loads(capsys.readouterr().out)
    assert record['status']=='BLOCKED'
    assert 'safe HTTP Range' in record['reason']
    assert record['original_archives_verified'] is False
    assert record['external_ev_validation'] is False


def test_real_urlopen_network_timeout_is_bounded(tmp_path,monkeypatch):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    timeouts=[]
    def urlopen(request,timeout=None):
        timeouts.append(timeout)
        name=next(k for k,v in dl.ALLOWED.items() if str(request).endswith(str(v)))
        return io.BytesIO(files[name])
    monkeypatch.setattr(dl.urllib.request,'urlopen',urlopen)
    outcome=dl.fetch_to_directory(tmp_path/'download',records)
    assert len(outcome)==3 and timeouts==[90,90,90]


def test_insufficient_disk_blocks_before_any_public_network_request(tmp_path,monkeypatch):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    from collections import namedtuple
    Usage=namedtuple('Usage','total used free')
    monkeypatch.setattr(dl.shutil,'disk_usage',lambda _:Usage(10**9,10**9-1,1))
    dest=tmp_path/'source_cache'
    with pytest.raises(dl.SourceDownloadError,match='insufficient free space'):
        dl.fetch_to_directory(dest,records,
            opener=lambda _:pytest.fail('must check space before network'))
    assert not list(dest.glob('*.part'))


def test_verified_downloads_do_not_need_new_disk_reserve(tmp_path,monkeypatch):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'source_cache';dest.mkdir()
    for item in records:
        (dest/item['name']).write_bytes(files[item['name']])
    monkeypatch.setattr(dl.shutil,'disk_usage',
        lambda _:pytest.fail('no disk check needed when archives already verified'))
    result=dl.fetch_to_directory(dest,records,
        opener=lambda _:pytest.fail('no network for existing verified archives'))
    assert all(entry['status']=='PRESENT_AND_VERIFIED' for entry in result)


def test_resume_disk_check_counts_only_missing_bytes(tmp_path,monkeypatch):
    origin,path,freeze,files=fixture(tmp_path)
    records=original_records(path,freeze,origin)
    dest=tmp_path/'source_cache';dest.mkdir()
    first=records[0];prefix=first['size']//2
    (dest/(first['name']+'.part')).write_bytes(files[first['name']][:prefix])
    from collections import namedtuple
    Usage=namedtuple('Usage','total used free')
    missing=sum(item['size'] for item in records)-prefix
    monkeypatch.setattr(dl.shutil,'disk_usage',
        lambda _:Usage(10**11,10**11-(missing+512*1024*1024),missing+512*1024*1024))
    def serve(request):
        if isinstance(request,dl.urllib.request.Request):
            return FakeRange(files[first['name']][prefix:],
                offset=prefix,size=first['size'],url=first['url'])
        identity=int(request.rsplit('/',1)[1])
        name=next(name for name,ident in dl.ALLOWED.items() if ident==identity)
        return io.BytesIO(files[name])
    result=dl.fetch_to_directory(dest,records,opener=serve)
    assert result[0]['status']=='RESUMED_AND_VERIFIED'
    assert len(result)==3
