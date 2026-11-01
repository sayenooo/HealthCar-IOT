"""Follow up literal min/max crossings; distinguish roundoff from physical violations."""
from pathlib import Path
from collections import defaultdict
import tarfile,json,sys
import numpy as np
import pandas as pd
from restricted_source_reader import load

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/error_analysis_20261029'

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/check_temperature_roundoff.py RAW_ARCHIVE_DIRECTORY')
    archive=Path(sys.argv[1])/'battery_brand2.tar.gz';rows=defaultdict(lambda:dict(total_rows=0,negative_exact=0,below_minus1e9=0,below_minus_point1=0,min_spread=float('inf')))
    with tarfile.open(archive,'r|gz') as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith('.pkl') or member.name.endswith('column.pkl'):continue
            a,meta=load(tar.extractfile(member).read());c=int(meta['car']);d=a[:,5]-a[:,6];r=rows[c]
            r['total_rows']+=len(d);r['negative_exact']+=int(sum(d<0));r['below_minus1e9']+=int(sum(d < -1e-9));r['below_minus_point1']+=int(sum(d < -.1));r['min_spread']=min(r['min_spread'],float(min(d)))
    table=pd.DataFrame([dict(source='brand2',car=c,**r) for c,r in sorted(rows.items())]);table.to_csv(OUT/'brand2_temperature_roundoff.csv',index=False)
    result=dict(source='brand2',total_rows=int(table.total_rows.sum()),negative_exact=int(table.negative_exact.sum()),below_minus1e9=int(table.below_minus1e9.sum()),below_minus_point1=int(table.below_minus_point1.sum()),minimum_spread=float(table.min_spread.min()),affected_vehicle_ids=table.loc[table.below_minus_point1>0,'car'].astype(int).tolist(),roundoff_only=bool(table.below_minus1e9.sum()==0),interpretation='Differences beyond1e-9 require source-quality review; this output reports numerical severity, not a sensor-failure diagnosis. The follow-up was triggered by descriptive QC, not model selection.')
    (OUT/'temperature_roundoff_summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)

if __name__=='__main__':main()
