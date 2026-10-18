"""External CALCE test, frozen NASA model. Optional explicit --download for raw CSV.

Example: python scripts/run_iteration17_external_calce.py --download
Or: python scripts/run_iteration17_external_calce.py --calce-csv data/raw/CALCE_CS2_cycle_level_dataset.csv
"""
from pathlib import Path
import argparse,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.external_calce import CALCE_URL,evaluate_external


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--download',action='store_true',help='Download third-party derived CALCE CSV from GitHub')
    p.add_argument('--calce-csv',type=Path,default=ROOT/'data/raw/CALCE_CS2_cycle_level_dataset.csv')
    p.add_argument('--nasa-csv',type=Path,default=ROOT/'data/processed/nasa_capacity.csv')
    p.add_argument('--output',type=Path,default=ROOT/'results/iteration17/EXTERNAL_CALCE_CROSS_LAB')
    a=p.parse_args()
    if a.download:
        import urllib.request
        a.calce_csv.parent.mkdir(parents=True,exist_ok=True)
        urllib.request.urlretrieve(CALCE_URL,a.calce_csv)
        # Pin the original upstream Git blob to make a changed CSV visible.
        import hashlib
        from healthcar.external_calce import CALCE_SOURCE_SHA
        data=a.calce_csv.read_bytes()
        blob_sha=hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()
        if blob_sha!=CALCE_SOURCE_SHA:
            a.calce_csv.unlink(missing_ok=True)
            p.error("Upstream CALCE CSV changed: Git blob SHA mismatch; aborting unverified run")
        print('Downloaded and source SHA verified:',a.calce_csv)
    if not a.calce_csv.exists():
        p.error('CALCE file not available locally; pass --download (internet required) or --calce-csv path')
    r=evaluate_external(a.nasa_csv,a.calce_csv,a.output)
    print(r['pooled'].round(3).to_string(index=False))
    print('NOTE: CALCE LAB cell predictions, not EV faults. The intervals have no coverage guarantee.')

if __name__=='__main__':main()
