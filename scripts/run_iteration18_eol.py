"""Research proxy: predict first laboratory SOH capacity threshold crossing."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from healthcar.soh_threshold_events import run_threshold_study

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--capacity',type=Path,default=ROOT/'data/processed/nasa_capacity.csv')
    parser.add_argument('--forecasts',type=Path,default=ROOT/'results/iteration15/REAL_NASA_UNSEEN_CELL/heldout_cell_predictions.csv')
    parser.add_argument('--output',type=Path,default=ROOT/'results/iteration18/NASA_EARLY_WARNING')
    a=parser.parse_args()
    r=run_threshold_study(a.capacity,a.forecasts,a.output)
    display=r['metrics'][r['metrics'].policy.isin(['validation_selected','mean_drift','persistence'])]
    print(display[['threshold_pct','horizon','policy','eligible_forecasts','positive_origins','tp','fp_early_or_outside_horizon','fn','precision','recall']].round(3).to_string(index=False))
    print('Only LAB capacity threshold-crossing warnings. NOT verified EV failures.')
