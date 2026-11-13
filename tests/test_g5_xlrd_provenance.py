"""Original Charging spreadsheet parser must be attested by G5 and G6."""
from pathlib import Path
import sys
from importlib import metadata

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]
import preflight_g5_environment as environment
import run_component_checks as runner
from healthcar.g5_reproducibility import REPRODUCIBILITY_DISTRIBUTIONS


def test_xlrd_version_is_required_and_attested_in_both_runs():
    assert 'xlrd' in environment.REQUIRED
    assert 'xlrd' in runner.REPRODUCIBILITY_DISTRIBUTIONS
    assert 'xlrd' in REPRODUCIBILITY_DISTRIBUTIONS


def test_original_component_summary_records_xlrd_version(monkeypatch):
    monkeypatch.setattr(runner.metadata,'version',lambda name:'TEST_'+name)
    values=runner.installed_dependency_versions()
    assert values['xlrd']=='TEST_xlrd'
    assert set(values)==set(REPRODUCIBILITY_DISTRIBUTIONS)


def test_missing_xlrd_blocks_even_when_other_versions_and_inputs_pass(tmp_path):
    # Synthetic resolver for dependency-contract test only: NOT a real
    # original 5-package source integrity or scientific validation run.
    source=tmp_path/'source';source.mkdir()
    files={c:source/(c+'.zip') for c in
        ('battery','motor','inverter','thermal','charging')}
    for path in files.values():path.write_bytes(b'synthetic')
    def resolver(path,registry):
        assert path==source and set(registry)==set(files)
        return files
    def version(name):
        if name=='xlrd':
            raise metadata.PackageNotFoundError('xlrd')
        return environment.REQUIRED[name]
    report=environment.evaluate(source,python_version=(3,12),
                                 distribution_version=version,resolver=resolver)
    assert report['status']=='blocked'
    assert report['issues']==['dependency_mismatch:xlrd']
    assert report['models_executed'] is False
    assert report['g5_full_acceptance'] is False
