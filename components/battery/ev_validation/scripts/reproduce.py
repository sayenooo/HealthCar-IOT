"""Reproduce disclosed results in a NEW directory, never a new independent test."""
from pathlib import Path
import sys,shutil,subprocess,os,json
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/reproduce.py NEW_DIRECTORY')
    destination=Path(sys.argv[1]).resolve()
    if destination.exists():raise SystemExit('Destination exists; use a new directory to preserve historical outputs')
    destination.mkdir(parents=True)
    for name in ['data','protocols','scripts','reference']:
        shutil.copytree(ROOT/name,destination/name,ignore=shutil.ignore_patterns('__pycache__'))
    for name in ['manifest.json','requirements.txt']:shutil.copyfile(ROOT/name,destination/name)
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for script in ['develop_v4.py','calibrate_v5.py','evaluate_external.py','develop_profiles_v6.py','verify_results.py']:
        subprocess.run([sys.executable,str(destination/'scripts'/script)],env=env,check=True,stdout=subprocess.DEVNULL)
        print('Reproduced',script,flush=True)
    comparisons=[]
    paths=['20261022_ev_fault_v4_development/out_of_fold_predictions.csv','20261022_ev_fault_v5_calibration_development/out_of_fold_predictions.csv','20261022_brand3_external_transfer/test_predictions.csv','20261022_ev_fault_v6_profile_development/out_of_fold_predictions.csv']
    for name in paths:
        expected=pd.read_csv(ROOT/'reports/experiments'/name);actual=pd.read_csv(destination/'reports/experiments'/name)
        pd.testing.assert_frame_equal(expected,actual,rtol=1e-12,atol=1e-12)
        comparisons.append(dict(file=name,rows=len(actual),passed=True))
    result=dict(all_passed=True,comparisons=comparisons,scope='Numerical reproduction of already-disclosed results; not a new final test.')
    (destination/'reproduction_check.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)

if __name__=='__main__':main()
