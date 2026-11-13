import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from healthcar.research_replay import run

@pytest.fixture
def scenario(tmp_path):
    directory = tmp_path / 'input'
    shutil.copytree(ROOT / 'examples/research_replay', directory)
    # Existing Windows clones may still hold CRLF from an earlier checkout
    # before .gitattributes required canonical LF for byte-hashed JSONL.
    # Normalize only the *synthetic test copy* and only when its exact LF
    # bytes authenticate against the manifest's stored SHA-256. Production
    # replay still rejects altered bytes without any normalization.
    manifest = json.loads((directory / 'scenario.json').read_text(encoding='utf-8'))
    for item in manifest['streams']:
        source = directory / item['path']
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != item['sha256']:
            original_lf = data.replace(b'\r\n', b'\n')
            assert original_lf != data, 'fixture source changed, not Windows CRLF'
            assert hashlib.sha256(original_lf).hexdigest() == item['sha256'], (
                'fixture source SHA does not match manifest: ' + item['id']
            )
            source.write_bytes(original_lf)
    return directory / 'scenario.json'

def test_all_components_and_reproducibility(scenario, tmp_path):
    a = run(scenario, tmp_path/'a'); b = run(scenario, tmp_path/'b')
    assert a == b and a['status'] == 'passed'
    assert {s['identity']['component'] for s in a['streams']} == {'battery','motor','inverter','thermal','charging'}
    assert sum(s['counts']['records'] for s in a['streams']) == 15
    assert sum(s['counts'].get('unavailable', 0) for s in a['streams']) == 4
    assert not a['fully_integrated']
    for p in (tmp_path/'a').glob('*.jsonl'):
        assert p.read_bytes() == (tmp_path/'b'/p.name).read_bytes()
    with pytest.raises(FileExistsError):
        run(scenario, tmp_path/'a')

@pytest.mark.parametrize('failure', ['missing', 'malformed', 'hash', 'identity', 'duplicate', 'order', 'unknown_time', 'clock', 'tasks'])
def test_fail_closed(scenario, tmp_path, failure):
    m=json.loads(scenario.read_text()); s=m['streams'][0]; path=scenario.parent/s['path']
    rows=[json.loads(x) for x in path.read_text().splitlines()]
    if failure=='missing': path.unlink()
    elif failure=='malformed': path.write_text('{invalid\n')
    elif failure=='hash': s['sha256']='0'*64
    elif failure=='identity': s['identity']['asset_id']='wrong'
    elif failure=='clock': s['time_basis']='wrong'
    elif failure=='tasks': s['tasks'].append('not_supplied')
    else:
        if failure=='duplicate': rows.append(rows[-1])
        elif failure=='order': rows.reverse()
        elif failure=='unknown_time': rows[0]['as_of']=None
        data=''.join(json.dumps(r)+'\n' for r in rows).encode();path.write_bytes(data);s['sha256']=hashlib.sha256(data).hexdigest()
    scenario.write_text(json.dumps(m))
    result=run(scenario,tmp_path/'out')
    assert result['status']=='failed' and result['error']
    assert not (tmp_path/'out'/f"{s['id']}.jsonl").exists()
    assert 'FAILED' in (tmp_path/'out/report.md').read_text()

@pytest.mark.parametrize('failure',['escape','duplicate_id','duplicate_path','mode'])
def test_bad_manifest_rejected_before_output(scenario,tmp_path,failure):
    m=json.loads(scenario.read_text())
    if failure=='escape': m['streams'][0]['path']='../outside'
    elif failure=='duplicate_id': m['streams'][1]['id']=m['streams'][0]['id']
    elif failure=='duplicate_path': m['streams'][1]['path']=m['streams'][0]['path']
    else: m['mode']='inference'
    scenario.write_text(json.dumps(m))
    with pytest.raises(ValueError): run(scenario,tmp_path/'out')
    assert not (tmp_path/'out').exists()

def test_cli(scenario,tmp_path):
    cmd=[sys.executable,str(ROOT/'scripts/run_research_replay.py'),'--manifest',str(scenario),'--output-dir',str(tmp_path/'out')]
    assert subprocess.run(cmd,capture_output=True).returncode==0
    assert subprocess.run(cmd,capture_output=True).returncode==1
