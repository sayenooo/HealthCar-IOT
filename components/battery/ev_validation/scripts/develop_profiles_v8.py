"""Finite regularized-feature hypothesis, DEVELOPMENT ONLY on exposed NC2023 EVs."""
import hashlib,json
import numpy as np
from sklearn.base import BaseEstimator,TransformerMixin
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import VarianceThreshold,SelectKBest,f_classif
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.ensemble import ExtraTreesClassifier,HistGradientBoostingClassifier
import develop_profiles_v7 as engine

class FeatureViews(BaseEstimator,TransformerMixin):
    def __init__(self,view='tail_and_spreads'):
        self.view=view
    def fit(self,X,y=None):
        self.names_=list(X.columns)
        self.spreads_=[c for c in self.names_ if 'cell_voltage_spread' in c or 'temperature_spread' in c]
        self.base_=[c[len('median__'):] for c in self.names_ if c.startswith('median__')]
        normal=X if y is None else X.loc[np.asarray(y)==0]
        # Denominators are learned exclusively from normal fit EVs, never calibration or outer.
        q=normal[['iqr__'+b for b in self.base_]].to_numpy()
        self.floor_=np.maximum(np.median(np.abs(q),axis=0)*.1,1e-6)
        return self
    def transform(self,X):
        if self.view=='raw_all':return X[self.names_].to_numpy()
        median=X[['median__'+b for b in self.base_]].to_numpy()
        tail=X[['q90__'+b for b in self.base_]].to_numpy()
        iqr=X[['iqr__'+b for b in self.base_]].to_numpy()
        ratio=np.clip((tail-median)/np.maximum(np.abs(iqr),self.floor_),-20,20)
        return np.column_stack([X[self.spreads_].to_numpy(),ratio])

def candidates():
    return ['reference_et_all','shrink_lda','tail_ridge_C01','tail_elastic_C01','anova16_rbf_C1','anova16_rbf_C10','anova32_hgb','anova32_extra']

def estimator(name):
    seed=engine.SEED
    if name=='reference_et_all':
        return ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',n_jobs=1,random_state=seed)
    if name=='shrink_lda':
        return make_pipeline(FeatureViews('raw_all'),VarianceThreshold(1e-14),StandardScaler(),LinearDiscriminantAnalysis(solver='lsqr',shrinkage='auto',priors=[.5,.5]))
    head=[FeatureViews(),VarianceThreshold(1e-14),StandardScaler()]
    if name=='tail_ridge_C01':
        return make_pipeline(*head,LogisticRegression(C=.1,class_weight='balanced',max_iter=5000,random_state=seed))
    if name=='tail_elastic_C01':
        return make_pipeline(*head,LogisticRegression(C=.1,l1_ratio=.5,solver='saga',class_weight='balanced',max_iter=10000,tol=1e-4,random_state=seed))
    if name.startswith('anova16_rbf'):
        return make_pipeline(*head,SelectKBest(f_classif,k=16),SVC(C=10 if name.endswith('C10') else 1,class_weight='balanced',gamma='scale'))
    if name=='anova32_hgb':
        return make_pipeline(*head,SelectKBest(f_classif,k=32),HistGradientBoostingClassifier(max_iter=150,max_leaf_nodes=7,min_samples_leaf=5,l2_regularization=10,learning_rate=.05,early_stopping=False,class_weight='balanced',random_state=seed))
    return make_pipeline(*head,SelectKBest(f_classif,k=32),ExtraTreesClassifier(n_estimators=300,min_samples_leaf=2,max_features=.5,class_weight='balanced',n_jobs=1,random_state=seed))

def main():
    root=engine.ROOT
    freeze=json.loads((root/'protocols/profile_v8_freeze.json').read_text())
    assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items())
    # Reuse the unchanged, verified nested split/calibration machinery. Seeds/outer IDs
    # are exactly v7 so all transformations change only within their assigned fit roles.
    engine.OUT=root/'reports/experiments/20261029_profile_v8_regularized'
    engine.candidates=candidates;engine.estimator=estimator;engine.columns=lambda name,names:names
    engine.main()
    path=engine.OUT/'summary.json';s=json.loads(path.read_text())
    s['protocol_sha256']=hashlib.sha256((root/'protocols/profile_v8.json').read_bytes()).hexdigest()
    s['experiment']='v8_regularized_features'
    s['candidate_count']=len(candidates())
    s['prior_disclosure']='All347NC2023EVs exposed before v8; DTI never scored. No full component PASS.'
    s['feature_hypothesis']='Normal-fit-scaled upper-tail/median/IQR features plus raw spreads; supervised feature selection fitted only inside each training role; stronger shrinkage.'
    assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in freeze['hashes'].items())
    path.write_text(json.dumps(s,indent=2))

if __name__=='__main__':main()
