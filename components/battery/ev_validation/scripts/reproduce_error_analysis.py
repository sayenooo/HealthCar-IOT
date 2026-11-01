"""Replay the raw-source analysis in a new copy; never overwrite accepted outputs."""
from pathlib import Path
import shutil,subprocess,sys,json
import pandas as pd
import numpy as np

def main():
    if len(sys.argv)!=3:raise SystemExit('Usage: python scripts/reproduce_error_analysis.py RAW_DIRECTORY NEW_COPY')
    root=Path(__file__).resolve().parents[1];raw=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]).resolve()
    if dest.exists() or dest.is_relative_to(root):raise SystemExit('Use a new copy outside this package')
    if not all((raw/f'battery_brand{i}.tar.gz').is_file() for i in [1,2,3]):raise SystemExit('Fetch all three verified source archives first')
    def ignore(directory,names):
        if Path(directory)==root/'reports/error_analysis_20261029':return [n for n in names if n!='vehicle_cohorts.csv']
        return [n for n in names if n=='__pycache__' or n.startswith('.')]
    shutil.copytree(root,dest,ignore=ignore)
    jobs=[['analyze_error_sources.py',str(raw)],['check_temperature_roundoff.py',str(raw)],['plot_error_analysis.py'],['verify_error_analysis.py']]
    for job in jobs:subprocess.run([sys.executable,'scripts/'+job[0],*job[1:]],cwd=dest,check=True)
    relative=Path('reports/error_analysis_20261029');a=pd.read_csv(root/relative/'all_vehicle_summaries.csv');b=pd.read_csv(dest/relative/'all_vehicle_summaries.csv');key=['source','car'];a=a.sort_values(key).reset_index(drop=True);b=b.sort_values(key).reset_index(drop=True)
    numeric=list(a.select_dtypes(include='number').columns);other=[c for c in a.columns if c not in numeric]
    if not a[other].equals(b[other]) or not np.allclose(a[numeric],b[numeric],rtol=0,atol=1e-10,equal_nan=True):raise AssertionError('Vehicle summaries differ')
    f1=pd.read_csv(root/relative/'vehicle_error_categories.csv').sort_values(key).reset_index(drop=True);f2=pd.read_csv(dest/relative/'vehicle_error_categories.csv').sort_values(key).reset_index(drop=True)
    if not f1.equals(f2):raise AssertionError('Descriptive error categories differ')
    result=dict(all_passed=True,vehicles=347,cases=19,all_vehicle_summaries_match_atol=1e-10,all_descriptive_categories_match=True,independent_predictive_validation=False)
    (dest/'reports/verification_error_analysis/reproduction_check.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

if __name__=='__main__':main()
