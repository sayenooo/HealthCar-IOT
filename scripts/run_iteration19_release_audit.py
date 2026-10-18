"""Step 125-130: reproduce frozen evidence audit; never fit on test outcomes."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.research_release import save_audit, authorize_research_claim


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,default=None)
    a=parser.parse_args()
    out=a.output or a.root/'results/iteration19/FINAL_RESEARCH_AUDIT'
    r=save_audit(a.root,out)
    print('Evidence checked: '+str(len(r['file_sha256']))+' frozen files')
    print(json.dumps(r['data_evidence'],indent=2,ensure_ascii=False))
    print('Release gates: '+json.dumps(r['release_gates'],indent=2))
    print('Laboratory examples: '+json.dumps(authorize_research_claim('NASA_CAPACITY_AGING','lab_threshold_research'),indent=2))
    print('Do not claim validated EV failure probabilities or repair decisions.')

if __name__=='__main__':main()
