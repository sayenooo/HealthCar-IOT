"""Differential tests against the unchanged original prepare_external.py formulas."""
import hashlib
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from score_battery_v11_candidate import (
    SourceInputError, frozen_old_features_from_snippets,
    score_research_candidate)
from test_score_battery_v11_candidate import snippets

BASE = [f'{channel}__{stat}' for channel in
        ('volt','current','soc','max_single_volt','min_single_volt',
         'max_temp','min_temp','cell_voltage_spread','temperature_spread')
        for stat in ('mean','std','min','max','q25','median','q75','first',
                     'last','delta','mean_abs_diff','std_diff')]
NAMES=[f'{pool}__{base}' for pool in ('median','iqr','q90') for base in BASE]


def original_snippet_features(a):
    # Copied faithfully from frozen prepare_external.py, as a differential
    # test oracle, not imported from the candidate scorer under test.
    x=np.column_stack([a[:,:7],a[:,3]-a[:,4],a[:,5]-a[:,6]])
    q=np.quantile(x,[.25,.5,.75],axis=0);dx=np.diff(x,axis=0)
    return np.stack([x.mean(0),x.std(0),x.min(0),x.max(0),
        q[0],q[1],q[2],x[0],x[-1],x[-1]-x[0],
        np.abs(dx).mean(0),dx.std(0)],axis=1).ravel()


def original_aggregate(v):
    a=np.asarray(v)
    return np.r_[np.median(a,0),np.quantile(a,.75,axis=0)
                 -np.quantile(a,.25,axis=0),np.quantile(a,.9,axis=0)]

@pytest.mark.parametrize('n',[1,2,3,40,255,256])
def test_324_exact_differential_on_qc_valid_snippets(n):
    raw=snippets(seed=99,n=n)
    answer=frozen_old_features_from_snippets(raw,NAMES)
    expected=original_aggregate([original_snippet_features(x) for x in raw])
    assert list(answer)==NAMES
    np.testing.assert_allclose(list(answer.values()),expected,rtol=1e-12,atol=1e-12)

@pytest.mark.parametrize('n',[257,259,290])
def test_archive_member_sha_reservoir_reproduces_original_selection(n):
    raw=snippets(seed=22,n=n)
    names=[f'battery/car11/seg_{i:04d}.pkl' for i in range(n)]
    selected=sorted(range(n),key=lambda i:
        hashlib.sha256(names[i].encode()).digest())[:256]
    expected=original_aggregate([original_snippet_features(raw[i]) for i in selected])
    got=frozen_old_features_from_snippets(raw,NAMES,member_names=names)
    np.testing.assert_allclose(list(got.values()),expected,rtol=1e-12,atol=1e-12)
    permutation=np.random.default_rng(17).permutation(n)
    second=frozen_old_features_from_snippets(raw[permutation],NAMES,
        member_names=[names[i] for i in permutation])
    np.testing.assert_allclose(list(second.values()),list(got.values()),rtol=1e-12,atol=1e-12)

@pytest.mark.parametrize('failure',['schema_reversed','schema_extra','many_unnamed',
                                    'duplicate_member','missing_member','bad_extrema'])
def test_extractor_rejects_incompatible_source_evidence(failure):
    data=snippets(seed=28,n=7)
    names=list(NAMES)
    members=[str(i)+'.pkl' for i in range(7)]
    if failure=='schema_reversed':names.reverse()
    elif failure=='schema_extra':names.append('fault_label')
    elif failure=='many_unnamed':data=snippets(n=257)
    elif failure=='duplicate_member':members[-1]=members[0]
    elif failure=='missing_member':members=members[:-1]
    else:data[0,0,3]=data[0,0,4]-1
    with pytest.raises(SourceInputError):
        frozen_old_features_from_snippets(data,names,
            member_names=None if failure=='many_unnamed' else members)


def test_true_frozen_feature_names_and_mapping_complete():
    out=frozen_old_features_from_snippets(snippets(n=15),NAMES)
    assert len(out)==324
    assert list(out)[:3]==['median__volt__mean',
                          'median__volt__std','median__volt__min']
    assert 'q90__temperature_spread__std_diff' in out


@pytest.mark.parametrize('group',['old','response','combined'])
def test_raw_end_to_end_research_scoring_uses_frozen_324(group):
    from score_battery_v11_candidate import score_source_vehicle_from_raw
    from test_score_battery_v11_candidate import synthetic_bundle
    bundle=synthetic_bundle(group)
    bundle['old_feature_names']=NAMES
    bundle['input_feature_names']=(list(NAMES) if group=='old' else
                                   list(NAMES)+bundle['input_feature_names'][-12:]
                                   if group=='combined' else bundle['input_feature_names'])
    a=snippets(n=19)
    result=score_source_vehicle_from_raw(bundle,snippets=a)
    manual=score_research_candidate(bundle,
        old_features=frozen_old_features_from_snippets(a,NAMES)
                     if group!='response' else None,
        snippets=a if group!='old' else None)
    for key in manual:
        assert result[key]==manual[key]
    assert result['complete_source_history_independently_verified'] is False
    assert result['independent_ev_fault_validation_passed'] is False


def test_raw_end_to_end_rejects_incomplete_history_over256():
    from score_battery_v11_candidate import score_source_vehicle_from_raw
    from test_score_battery_v11_candidate import synthetic_bundle
    bundle=synthetic_bundle('old')
    bundle['old_feature_names']=NAMES
    bundle['input_feature_names']=NAMES
    with pytest.raises(SourceInputError):
        score_source_vehicle_from_raw(bundle,snippets=snippets(n=257))
