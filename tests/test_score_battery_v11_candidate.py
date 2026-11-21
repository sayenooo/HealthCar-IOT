"""Synthetic schema, numerical parity, research-only v11 scoring tests."""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from score_battery_v11_candidate import (
    SourceInputError, RESPONSE_NAMES, check_raw_snippets, check_old_features,
    v10_design_from_snippets, response_for_vehicle, score_research_candidate,
    research_threshold_decision)

@pytest.mark.parametrize('value',[0.24913440856444635,0.24913440856444646,
                                  np.nextafter(0.24913440856444635,0).item()])
def test_observed_brand3_roundoff_abstains_without_moving_threshold(value):
    threshold=0.24913440856444635
    result=research_threshold_decision(value,threshold)
    assert result['strict_review_flag']==(value>threshold)
    assert result['review_flag'] is None
    assert result['decision_status']=='NUMERICAL_BOUNDARY_ABSTAIN'

@pytest.mark.parametrize('score,expected',[(0.2,False),(0.3,True)])
def test_clear_scores_keep_original_strict_rule(score,expected):
    result=research_threshold_decision(score,0.24913440856444635)
    assert result['review_flag'] is expected
    assert result['decision_status']=='DECIDED'

@pytest.mark.parametrize('score',[float('nan'),float('inf'),True,-0.1,1.1])
def test_invalid_numerical_decisions_rejected(score):
    with pytest.raises(SourceInputError):research_threshold_decision(score,0.25)

NAMES=[f'original_aggregate_{i}' for i in range(324)]

def snippets(seed=42,n=9):
    r=np.random.default_rng(seed)
    a=np.zeros((n,128,8),dtype=float)
    a[:,:,0]=r.uniform(320,410,(n,128))
    a[:,:,1]=r.normal(0,25,(n,128))
    a[:,:,2]=r.uniform(.15,.95,(n,128))
    a[:,:,3]=r.uniform(3.7,4.2,(n,128))
    a[:,:,4]=a[:,:,3]-r.uniform(.001,.09,(n,128))
    a[:,:,5]=r.uniform(30,60,(n,128))
    a[:,:,6]=a[:,:,5]-r.uniform(.1,5,(n,128))
    a[:,:,7]=np.arange(128)[None,:]+r.uniform(0,2,(n,1))
    return a

def synthetic_bundle(group='combined'):
    r=np.random.default_rng(12)
    training=r.normal(size=(48, 324 if group=='old' else (12 if group=='response' else 336)))
    labels=np.arange(48)%2
    model=LogisticRegression(random_state=3, max_iter=800).fit(training,labels)
    baseline=snippets(94,n=40)
    x,y=v10_design_from_snippets(baseline)
    scale=StandardScaler().fit(x)
    ridge=Ridge(alpha=10.).fit(scale.transform(x),y)
    sd=np.maximum(np.std(y,axis=0),1e-6)
    names={'old':NAMES,'response':RESPONSE_NAMES,
           'combined':NAMES+RESPONSE_NAMES}[group]
    return {'model':model,'method':group+'__logistic',
            'source_profile':'brand1','old_feature_names':list(NAMES),
            'normal_response':None if group=='old' else
            {'scaler':scale,'ridge':ridge,'normal_target_sd':sd,
             'response_feature_names':RESPONSE_NAMES},
            'input_feature_names':names,'threshold':.47,
            'decision':'strict_gt',
            'scope':'source_profile_development_only_not_external_ev_validated'}

def old():return {name:float(i/324) for i,name in enumerate(NAMES)}

def test_exact_v10_extractor_design_parity():
    a=snippets()
    d,y=v10_design_from_snippets(a)
    temp=(a[:,:,5]+a[:,:,6])/2
    x=np.array([[item[:,1].mean(),item[:,2].mean(),item[:,1].std(),
                item[-1,2]-item[0,2],item[0,0],tmp[0]]
                for item,tmp in zip(a,temp)])
    yy=np.array([[item[-1,0]-item[0,0],tmp[-1]-tmp[0],
                  (item[:,3]-item[:,4]).mean(),
                  (item[:,5]-item[:,6]).mean()]
                 for item,tmp in zip(a,temp)])
    target=np.column_stack([x,x[:,0]*x[:,1],x[:,0]**2,x[:,1]**2])
    np.testing.assert_allclose(d,target,rtol=1e-12,atol=1e-12)
    np.testing.assert_allclose(y,yy,rtol=1e-12,atol=1e-12)

@pytest.mark.parametrize('n',[1,2,5,9,10,30])
def test_exact_response_pooling_matches_direct_reference(n):
    a=snippets(n=n)
    bundle=synthetic_bundle()
    transform=bundle['normal_response']
    d,y=v10_design_from_snippets(a)
    err=np.abs(y-transform['ridge'].predict(transform['scaler'].transform(d))) / transform['normal_target_sd']
    reference=[]
    for j in range(4):
        col=err[:,j]
        reference.extend([np.median(col),np.quantile(col,.9),
                          np.sort(col)[-max(1,math.ceil(.1*len(col))):].mean()])
    np.testing.assert_allclose(response_for_vehicle(transform,a),reference,rtol=1e-12,atol=1e-12)

@pytest.mark.parametrize('group',["old","response","combined"])
def test_research_scoring_deterministic_never_claims_physical_fault(group):
    bundle=synthetic_bundle(group)
    kwargs={'old_features':None if group=='response' else old(),
            'snippets':None if group=='old' else snippets()}
    result=score_research_candidate(bundle,**kwargs)
    assert result==score_research_candidate(bundle,**kwargs)
    assert result['status']=='SOURCE_PROFILE_RESEARCH_SCORE_ONLY_NOT_EV_VALIDATION'
    assert result['score_label_is_physical_fault_probability'] is False
    assert result['original_feature_provenance_independently_verified'] is False
    assert result['independent_ev_fault_validation_passed'] is False
    assert result['review_flag']==(result['raw_anomaly_score'] > bundle['threshold'])

@pytest.mark.parametrize('error', ['time','shape','inverted_volts','inverted_temp','nan','inf','empty'])
def test_raw_snippet_fail_closed(error):
    a=snippets()
    if error=='time':a[0,5,7]=a[0,4,7]
    elif error=='shape':a=a[:,:,:7]
    elif error=='inverted_volts':a[0,0,3]=a[0,0,4]-1
    elif error=='inverted_temp':a[0,0,5]=a[0,0,6]-1
    elif error=='nan':a[0,1,1]=np.nan
    elif error=='inf':a[0,0,2]=np.inf
    elif error=='empty':a=a[:0]
    with pytest.raises(SourceInputError):check_raw_snippets(a)

@pytest.mark.parametrize('error',['missing','extra','nan','inf','str','bool','missing_names'])
def test_precomputed_feature_schema_fail_closed(error):
    values=old();names=NAMES
    if error=='missing':del values[NAMES[0]]
    elif error=='extra':values['car']=1
    elif error=='nan':values[NAMES[1]]=float('nan')
    elif error=='inf':values[NAMES[2]]=float('inf')
    elif error=='str':values[NAMES[3]]='1.2'
    elif error=='bool':values[NAMES[4]]=True
    else:names=NAMES[:323]
    with pytest.raises(SourceInputError):check_old_features(values,names)

@pytest.mark.parametrize('error',['wrong_order','wrong_scope','bad_threshold','wrong_response_order','wrong_class_order','wrong_group_inputs'])
def test_model_bundle_semantics_fail_closed(error):
    b=synthetic_bundle()
    kwargs={'old_features':old(),'snippets':snippets()}
    if error=='wrong_order':b['input_feature_names']=NAMES[::-1]+RESPONSE_NAMES
    elif error=='wrong_scope':b['scope']='independent_external_pass'
    elif error=='bad_threshold':b['threshold']=float('inf')
    elif error=='wrong_response_order':b['input_feature_names']=NAMES+RESPONSE_NAMES[::-1]
    elif error=='wrong_class_order':b['model'].classes_=np.array([1,0])
    elif error=='wrong_group_inputs':kwargs['snippets']=None
    with pytest.raises((SourceInputError,TypeError,ValueError)):
        score_research_candidate(b,**kwargs)

@pytest.mark.parametrize('group',["old","response","combined"])
def test_trusted_local_joblib_roundtrip_preserves_research_scores(tmp_path,group):
    import joblib
    bundle=synthetic_bundle(group)
    inputs={'old_features':None if group=='response' else old(),
            'snippets':None if group=='old' else snippets(n=14)}
    before=score_research_candidate(bundle,**inputs)
    file=tmp_path/'locally_created_synthetic_bundle.joblib'
    joblib.dump(bundle,file)
    # WARNING: only deserialize this locally created trusted test artifact.
    loaded=joblib.load(file)
    after=score_research_candidate(loaded,**inputs)
    assert before==after
    assert before['independent_ev_fault_validation_passed'] is False
