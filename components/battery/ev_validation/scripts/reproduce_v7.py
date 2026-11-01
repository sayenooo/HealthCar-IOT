"""Reproduce the disclosed v7 development in a new, non-existing directory."""
from pathlib import Path
import shutil,subprocess,sys

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/reproduce_v7.py NEW_DIRECTORY')
    root=Path(__file__).resolve().parents[1];dest=Path(sys.argv[1]).resolve()
    if dest.exists() or dest.is_relative_to(root):raise SystemExit('Use a new directory outside this package')
    run='20261027_profile_v7_nested'
    def ignore(directory,names):
        out=[n for n in names if n=='__pycache__']
        if Path(directory)==root/'reports/experiments':out += [n for n in names if n==run]
        if Path(directory)==root/'reports':out += [n for n in names if n=='verification_v7']
        return out
    shutil.copytree(root,dest,ignore=ignore)
    subprocess.run([sys.executable,'scripts/develop_profiles_v7.py'],cwd=dest,check=True)
    subprocess.run([sys.executable,'scripts/verify_v7.py'],cwd=dest,check=True)
    import pandas as pd,numpy as np
    a=pd.read_csv(root/'reports/experiments'/run/'outer_predictions.csv')
    b=pd.read_csv(dest/'reports/experiments'/run/'outer_predictions.csv')
    keys=['source','fold','car'];a=a.sort_values(keys).reset_index(drop=True);b=b.sort_values(keys).reset_index(drop=True)
    if not a[keys+['method','label','predicted_anomaly']].equals(b[keys+['method','label','predicted_anomaly']]):raise AssertionError('Vehicle assignments/model decisions differ')
    if not np.allclose(a[['raw_score','score','threshold']],b[['raw_score','score','threshold']],rtol=0,atol=1e-12):raise AssertionError('Scores differ')
    print('All347v7development predictions reproduced; no fresh validation claim.')

if __name__=='__main__':main()
