"""Evaluate delayed-feedback SOH forecast adaptation from Iteration 15 outputs."""
from pathlib import Path
import sys,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.online_soh_adaptation import evaluate_replay

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,default=ROOT/'results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv')
    parser.add_argument('--out',type=Path,default=ROOT/'results/iteration16/REAL_NASA_ONLINE_ADAPTATION')
    args=parser.parse_args()
    r=evaluate_replay(args.input,args.out)
    print(r['summary'].round(3).to_string(index=False))
    print('Research-only lab SOH, delayed labels, NO EV failure probabilities.')
