"""Run cross-asset NASA lab SOH forecast evaluation (Iteration 15)."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.cross_cell_soh import evaluate_unseen_cells

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--data',type=Path,default=ROOT/'data/processed/nasa_capacity.csv')
    parser.add_argument('--out',type=Path,default=ROOT/'results/iteration15/REAL_NASA_UNSEEN_CELL')
    args=parser.parse_args()
    result=evaluate_unseen_cells(args.data,args.out)
    print(result['summary'].round(3).to_string(index=False))
    print('All results are LAB cells, NOT diagnosed EV failures.')
