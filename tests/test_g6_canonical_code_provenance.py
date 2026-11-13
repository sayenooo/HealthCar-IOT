"""G6 must detect changing source reader/orchestration bytes, even if outputs match."""
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT/'scripts')]
import run_component_checks as runner
from healthcar import g5_reproducibility as replay


def test_all_canonical_source_readers_and_g5_launchers_are_attested():
    needed = {
        'scripts/read_pinned_thermal_grid.py',
        'scripts/read_pinned_charging_grid.py',
        'scripts/run_g5_offline_scenario.py',
        'scripts/preflight_g5_environment.py',
        'scripts/run_g5_canonical.py',
        'scripts/run_g5_two_replays.py',
        'scripts/run_g5_g6_windows.ps1',
        'requirements-integration.txt',
    }
    assert needed.issubset(set(runner.CANONICAL_G5_PROVENANCE_FILES))
    hashes = runner.canonical_g5_code_hashes()
    assert set(hashes) == set(runner.CANONICAL_G5_PROVENANCE_FILES)
    for relative, digest in hashes.items():
        assert digest == hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()


def test_single_byte_change_in_pinned_decoder_changes_provenance(tmp_path):
    for name in runner.CANONICAL_G5_PROVENANCE_FILES:
        path=tmp_path/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b'original source/launcher bytes\n')
    first=runner.canonical_g5_code_hashes(tmp_path)
    path=tmp_path/'scripts/read_pinned_thermal_grid.py'
    path.write_bytes(path.read_bytes()+b'# altered source clock policy\n')
    second=runner.canonical_g5_code_hashes(tmp_path)
    changed={name for name in first if first[name]!=second[name]}
    assert changed=={'scripts/read_pinned_thermal_grid.py'}


def test_missing_or_symlinked_canonical_file_fails_closed(tmp_path):
    import pytest
    for name in runner.CANONICAL_G5_PROVENANCE_FILES:
        path=tmp_path/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('trusted')
    target=tmp_path/'scripts/read_pinned_thermal_grid.py'
    target.unlink()
    with pytest.raises(ValueError,match='Missing or unsafe'):
        runner.canonical_g5_code_hashes(tmp_path)
    actual=tmp_path/'trusted_original.py'
    actual.write_text('same source')
    try:
        target.symlink_to(actual)
    except (OSError, NotImplementedError) as exc:
        pytest.skip('Windows user cannot create symlinks: '+str(exc))
    with pytest.raises(ValueError,match='Missing or unsafe'):
        runner.canonical_g5_code_hashes(tmp_path)


def test_g6_comparator_declines_identical_streams_with_different_reader_hashes(monkeypatch):
    base = {
        'manifest_sha256':'a'*64,
        'source_package_sha256':{'thermal':'b'*64},
        'code_sha256':{'scripts/read_pinned_thermal_grid.py':'c'*64},
        'python':'3.12',
        'dependency_versions':{'pyarrow':'26.0.0','xlrd':'2.0.1'},
        'streams':{'thermal':'d'*64},
        'record_counts':{'thermal':362316},
    }
    revised={**base,'code_sha256':{'scripts/read_pinned_thermal_grid.py':'e'*64}}
    def attestor(path):
        return base if str(path)=='first' else revised
    monkeypatch.setattr(replay,'evidence',attestor)
    result=replay.compare('first','second')
    assert result['status']=='incomparable'
    assert result['provenance_mismatches']==['code_sha256']
    assert result['stream_mismatches']==[]
    assert result['g5_full_acceptance'] is False
