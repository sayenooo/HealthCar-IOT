"""Offline launcher guards: provenance, isolated writes and honest failure status."""
import hashlib
import json
from pathlib import Path
import runpy
import stat
import sys
import zipfile

import pytest


@pytest.fixture
def launcher():
    return runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/run_component_checks.py'))


def test_archive_identity_uses_bytes_not_name(tmp_path, launcher):
    path = tmp_path / 'renamed.zip'
    path.write_bytes(b'original')
    registry = {'battery': {'sha256': hashlib.sha256(b'original').hexdigest(), 'file': 'official.zip'}}
    assert launcher['resolve_archives'](tmp_path, registry) == {'battery': path}
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash-mismatched'):
        launcher['resolve_archives'](tmp_path, registry)


@pytest.mark.parametrize('member', ['../escape', '/absolute', 'WrongRoot/file', 'Package/../../escape', 'Package\\escape'])
def test_archive_paths_checked_before_extraction(tmp_path, launcher, member):
    archive = tmp_path / 'source.zip'
    with zipfile.ZipFile(archive, 'w') as target:
        target.writestr('Package/valid.txt', 'first valid entry')
        # ZipInfo(str) normalizes backslashes to '/' on Windows.
        # Set the raw member name explicitly to exercise unsafe ZIP bytes.
        if '\\' in member:
            info = zipfile.ZipInfo('Package/placeholder')
            info.filename = member
            target.writestr(info, 'bad')
        else:
            target.writestr(member, 'bad')
    destination = tmp_path / 'output'
    with pytest.raises(ValueError, match='Unsafe archive'):
        launcher['extract_package'](archive, destination, 'Package')
    assert not destination.exists()


def test_archive_symlink_rejected(tmp_path, launcher):
    archive = tmp_path / 'source.zip'
    info = zipfile.ZipInfo('Package/link')
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, 'w') as target:
        target.writestr(info, '/outside')
    with pytest.raises(ValueError, match='Unsafe archive'):
        launcher['extract_package'](archive, tmp_path / 'output', 'Package')


def test_failed_verifier_is_not_reported_as_passed(tmp_path, launcher):
    script = tmp_path / 'fail.py'
    script.write_text("print('deliberate failure')\nraise SystemExit(7)\n")
    result = launcher['run_step']('failed', script, [], tmp_path, tmp_path, 10)
    assert result['status'] == 'failed' and result['exit_code'] == 7
    assert 'deliberate failure' in Path(result['log']).read_text()


def test_existing_work_directory_preserved(tmp_path, launcher, monkeypatch):
    repository = tmp_path / 'repo'
    (repository / 'components').mkdir(parents=True)
    (repository / 'components/research_packages.json').write_text(json.dumps({'packages': {}}))
    work = tmp_path / 'work'
    work.mkdir()
    marker = work / 'keep.txt'
    marker.write_text('keep')
    monkeypatch.setitem(launcher['main'].__globals__, 'ROOT', repository)
    monkeypatch.setattr(sys, 'argv', ['run', '--packages-dir', str(tmp_path), '--work-dir', str(work)])
    with pytest.raises(SystemExit) as exc:
        launcher['main']()
    assert exc.value.code == 2 and marker.read_text() == 'keep'
