"""Reproduce v8/v9 development in a new directory, retaining historical evidence."""
from pathlib import Path
import shutil,subprocess,sys,json
import pandas as pd
import numpy as np

RUNS=['20261029_profile_v8_regularized','20261029_profile_v9_operating_point']

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/reproduce_oct29.py NEW_DIRECTORY')
    root=Path(__file__).resolve().parents[1];dest=Path(sys.argv[1]).resolve()
    if dest.exists() or dest.is_relative_to(root):raise SystemExit('Use a new directory outside this package')
    def ignore(directory,names):
        out=[n for n in names if n=='__pycache__']
        if Path(directory)==root/'reports/experiments':out += [n for n in names if n in RUNS]
        if Path(directory)==root/'reports':out += [n for n in names if n=='verification_oct29']
        return out
    shutil.copytree(root,dest,ignore=ignore)
    for script in ['develop_profiles_v8.py','develop_profiles_v9.py','verify_oct29.py','check_dti_schema.py']:
        subprocess.run([sys.executable,'scripts/'+script],cwd=dest,check=True)
    results=[]
    for run in RUNS:
        relative=Path('reports/experiments')/run/'outer_predictions.csv'
        a=pd.read_csv(root/relative);b=pd.read_csv(dest/relative);keys=['source','fold','car']
        a=a.sort_values(keys).reset_index(drop=True);b=b.sort_values(keys).reset_index(drop=True)
        identity=a[keys+['method','label','predicted_anomaly']].equals(b[keys+['method','label','predicted_anomaly']])
        scores=np.allclose(a[['raw_score','score','threshold']],b[['raw_score','score','threshold']],rtol=0,atol=1e-12)
        if not identity or not scores:raise AssertionError('Reproduction differs '+run)
        results.append(dict(run=run,vehicles=len(a),same_models_roles_decisions=True,all_scores_match_atol=1e-12))
    result=dict(all_passed=True,results=results,independent_validation=False)
    out=dest/'reports/verification_oct29/reproduction_check.json';out.write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
