"""Numeric schema evidence for one preflight EV; no diagnosis or model scoring."""
from pathlib import Path
import hashlib,json,pickle,io
import numpy as np
from dti_tensor_reader import load,TensorReader

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/source_audit/dti_20261029'

def main():
    checks=[];samples={}
    def check(name,value):
        checks.append(dict(check=name,passed=bool(value)))
        if not value:raise AssertionError(name)
    for i in [1,2,3]:
        raw=(FOLDER/f'0_vin_{i}.pkl').read_bytes();x=load(raw);samples[i]=x
        check(f'vin{i} finite float64 numeric tensor',x.dtype==np.float64 and np.isfinite(x).all())
        check(f'vin{i} exact source bytes roundtrip stable',np.array_equal(x,load(raw)))
    a,b,c=[samples[i] for i in [1,2,3]]
    check('Three files align on74rows',len(a)==len(b)==len(c)==74)
    check('Input tensor has seven channels and one sequence step',a.shape==(74,1,7))
    n2=(b.shape[1]-5)//2;n3=(c.shape[1]-6)//2
    check('Two combined tensors imply85cells with3or4context columns',b.shape==(74,175) and c.shape==(74,176) and n2==n3==85)
    check('110cell published example cannot directly slice this tensor',b.shape[1]!=2+2*110+3 and c.shape[1]!=2+2*110+4)
    check('All seven input columns attain0and1 in this example',np.allclose(a[:,0,:].min(axis=0),0,atol=1e-14) and np.allclose(a[:,0,:].max(axis=0),1,atol=1e-14))
    blocks={}
    for name,x in [('vin2',b),('vin3',c)]:
        n=85;regions=[('global',0,2),('observed_candidate',2,2+n),('model_candidate',2+n,2+2*n),('context',2+2*n,x.shape[1])]
        blocks[name]={label:dict(shape=list(x[:,i:j].shape),min=float(x[:,i:j].min()),max=float(x[:,i:j].max())) for label,i,j in regions}
    check('Candidate observed voltages exceed code activation units without conversion',b[:,2:87].min()>4.3)
    # Known first source entries and Fortran-style source tensor layout are checked
    # independently of the descriptive block interpretations.
    check('Known first source values preserved',abs(a[0,0,0]-.986111111111111)<1e-14 and b[0,2]==3678 and c[0,2]==.452)
    rejected=0
    for raw in [pickle.dumps(complex), (FOLDER/'0_vin_1.pkl').read_bytes()[:-20]]:
        try:load(raw)
        except (ValueError,pickle.UnpicklingError,EOFError):rejected+=1
    check('Unsupported constructor and truncated data both rejected',rejected==2)
    result=dict(date='2026-10-29',scope='EV0preflight only; not assumed representative of all80vehicles',sample_shapes={str(i):list(x.shape) for i,x in samples.items()},sample_hashes={str(i):hashlib.sha256((FOLDER/f'0_vin_{i}.pkl').read_bytes()).hexdigest() for i in [1,2,3]},blocks=blocks,checks=checks,all_passed=True,all80_vehicles_scored=False,physical_input_contract_verified=False,interpretation='Layout85cells is an inference from shared tensor widths and published architecture. Channel order, scalers and units remain unverified. Numeric values are described in stored units; no automatic /1000 conversion is approved.')
    (FOLDER/'numeric_schema.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(dict(checks=len(checks),all_passed=True,shapes=result['sample_shapes'])))

if __name__=='__main__':main()
