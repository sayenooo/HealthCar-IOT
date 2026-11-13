"""Reject G5 source, manifest and output symlinks BEFORE resolving paths."""
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'), str(ROOT/'scripts')]
from run_g5_canonical import execute
from run_g5_two_replays import run_twice
from run_g5_offline_scenario import run_scenario, ScenarioError
import preflight_g5_environment

def forbidden(*args,**kwargs):
    raise AssertionError('no original model or source hash may run for alias input')

def alias(path,target,*,directory=False):
    try:
        path.symlink_to(target,target_is_directory=directory)
    except (OSError,NotImplementedError) as exc:
        pytest.skip(f'unsupported symlinks: {exc}')

@pytest.mark.parametrize('exists',[True,False])
def test_canonical_rejects_output_link_even_when_dangling(tmp_path,exists):
    target=tmp_path/'destination'
    if exists:target.mkdir()
    link=tmp_path/'output_alias';alias(link,target,directory=True)
    with pytest.raises(ValueError,match='symlinks are forbidden'):
        execute('scenario',tmp_path/'sources',link,
                checker=forbidden,runner=forbidden)
    if not exists:assert not target.exists()

def test_canonical_rejects_source_link_before_preflight(tmp_path):
    source=tmp_path/'original';source.mkdir()
    link=tmp_path/'alias';alias(link,source,directory=True)
    with pytest.raises(ValueError,match='symlinks are forbidden'):
        execute('scenario',link,tmp_path/'fresh',
                checker=forbidden,runner=forbidden)

@pytest.mark.parametrize('exists',[True,False])
def test_double_original_run_rejects_output_alias(tmp_path,exists):
    source=tmp_path/'original';source.mkdir()
    target=tmp_path/'destination'
    if exists:target.mkdir()
    link=tmp_path/'output_alias';alias(link,target,directory=True)
    with pytest.raises(ValueError,match='symlinks are forbidden'):
        run_twice('scenario',source,link,checker=forbidden,single_run=forbidden)
    if not exists:assert not target.exists()

def test_double_original_run_rejects_source_alias(tmp_path):
    source=tmp_path/'original';source.mkdir()
    link=tmp_path/'source_alias';alias(link,source,directory=True)
    with pytest.raises(ValueError,match='symlinks are forbidden'):
        run_twice('scenario',link,tmp_path/'fresh',
                  checker=forbidden,single_run=forbidden)

@pytest.mark.parametrize('kind',['manifest','source','output'])
def test_underlying_five_source_scenario_aliases_rejected(tmp_path,kind):
    manifest=tmp_path/'manifest.json';manifest.write_text('{}')
    source=tmp_path/'source';source.mkdir()
    output=tmp_path/'result'
    link=tmp_path/'alias'
    if kind=='manifest':
        alias(link,manifest);manifest=link
    elif kind=='source':
        alias(link,source,directory=True);source=link
    else:
        alias(link,tmp_path/'missing_target',directory=True);output=link
    with pytest.raises(ScenarioError,match='aliases are forbidden'):
        run_scenario(manifest,source,output)
    assert not (tmp_path/'missing_target').exists()

def test_preflight_report_alias_denied_without_writing(tmp_path,monkeypatch):
    source=tmp_path/'source';source.mkdir()
    target=tmp_path/'uncreated.json'
    link=tmp_path/'report_alias';alias(link,target)
    monkeypatch.setattr(preflight_g5_environment,'evaluate',
                        lambda *_:{'status':'ready'})
    with pytest.raises(SystemExit) as err:
        preflight_g5_environment.main(
            ['--packages-dir',str(source),'--report',str(link)])
    assert err.value.code==2 and not target.exists()


def test_canonical_manifest_alias_denied_before_large_archive_hashing(tmp_path):
    original=tmp_path/'manifest.json';original.write_text('{}')
    fake=tmp_path/'manifest_alias';alias(fake,original)
    with pytest.raises(ValueError,match='manifest, source and output symlinks are forbidden'):
        execute(fake,tmp_path/'source',tmp_path/'fresh',checker=forbidden,runner=forbidden)


def test_two_run_manifest_alias_denied_before_large_archive_hashing(tmp_path):
    original=tmp_path/'manifest.json';original.write_text('{}')
    fake=tmp_path/'manifest_alias';alias(fake,original)
    with pytest.raises(ValueError,match='manifest, source and output symlinks are forbidden'):
        run_twice(fake,tmp_path/'source',tmp_path/'fresh',checker=forbidden,single_run=forbidden)
