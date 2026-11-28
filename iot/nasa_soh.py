"""Reconstruct original NASA held-out-cell models once, then infer from observed prefixes."""
import io
import json
import math
from iot.core import require
from healthcar.component_results import adapt_result,unavailable_result

HORIZONS=(1,5,10)
CELLS={"B0005","B0006","B0007","B0018"}
DOMAIN="heldout_laboratory_capacity_research"
SOURCE="NASA_SECONDARY_CAPACITY"

def prepare(package,hashes):
    import pandas as pd
    from healthcar.forecasting import make_samples
    from healthcar.cross_cell_soh import fit
    def read(path):
        return package.read(path,hashes[path])
    def csv(path):
        return pd.read_csv(io.BytesIO(read(path)))
    base="results/nasa_unseen_cells/"
    cells=csv("data/processed/nasa_capacity.csv")
    require(len(cells)==636 and set(cells.battery_id)==CELLS and not cells.duplicated(["battery_id","discharge_index"]).any() and (cells.capacity_ah>0).all(),"invalid pinned capacity cohort")
    cells=cells.sort_values(["battery_id","discharge_index"]).copy()
    cells["soh"]=cells.capacity_ah/cells.groupby("battery_id").capacity_ah.transform("first")
    metrics=csv(base+"heldout_cell_metrics.csv")
    calibration=csv(base+"cross_cell_calibration.csv")
    roles=json.loads(read(base+"protocol.json"))["outer_roles"]
    params={}
    for role in roles:
        cell,h=role["heldout_cell"],role["horizon"]
        fit_ids=set(role["fit_ids"])
        cal=role["calibration_cell"]
        require(cell in CELLS and h in HORIZONS and len(fit_ids)==2 and fit_ids|{cell,cal}==CELLS and cell!=cal and not fit_ids.intersection({cell,cal}),"invalid held-out roles")
        require(role["test_targets_used_in_fit_tune_calibration"] is False,"invalid held-out provenance")
        met=metrics[(metrics.heldout_cell==cell)&(metrics.horizon==h)]
        radius=calibration[(calibration.heldout_cell==cell)&(calibration.horizon==h)]
        require(len(met)==len(radius)==1 and (cell,h) not in params,"ambiguous NASA fold")
        met,rad=met.iloc[0],radius.iloc[0]
        name=met.selected_model
        q=float(rad.model_radius_pp)
        require(set(met.fit_cells.split(","))==fit_ids and met.calibration_cell==rad.calibration_cell==cal and math.isfinite(q) and q>=0,"NASA calibration binding mismatch")
        # Only the two original fit cells contribute training labels.
        training=make_samples(cells[cells.battery_id.isin(fit_ids)],h)
        require(set(training.battery_id)==fit_ids,"invalid training cohort")
        params[cell,h]=(name,fit(name,training),q)
    require(set(params)=={(c,h) for c in CELLS for h in HORIZONS},"incomplete NASA folds")
    return params

class NASARuntime:
    def __init__(self,cell,params):
        require(cell in CELLS,"unknown NASA cell")
        self.cell=cell
        self.asset="NASA_LAB_"+cell
        self.params=params
        self.history=[]
    def step(self,msg):
        from run_battery import online_features
        from healthcar.cross_cell_soh import predict
        import pandas as pd
        cycle=msg["source_clock"]
        cap=msg["measurements"]["capacity_ah"]
        require(msg["asset_id"]==self.asset and msg["stream_id"]=="nasa_"+self.cell,"NASA source mismatch")
        require(type(cycle) in (int,float) and math.isfinite(cycle) and cycle==len(self.history)+1,"NASA cycle gap or reversal")
        require(type(cap) in (float,int) and math.isfinite(cap) and cap>0,"invalid NASA capacity")
        history=self.history+[(int(cycle),cap)]
        features=online_features(history)
        results=[]
        for h in HORIZONS:
            if features is None:
                results.append(unavailable_result(task="lab_soh_forecast",asset_id=self.asset,source_id=SOURCE,evidence_domain=DOMAIN,horizon=h,reason="warmup",as_of=int(cycle)))
                continue
            name,model,q=self.params[self.cell,h]
            x=pd.DataFrame([{**features,"discharge_index":int(cycle),"horizon":h}])
            pred=float(100*predict(name,model,x)[0])
            now=float(100*features["soh_now"])
            require(math.isfinite(pred) and math.isfinite(now),"nonfinite NASA prediction")
            if now>80 and pred<=80:
                message="Projected crossing of illustrative 80% laboratory capacity reference; review the next measured capacity. This is not a replacement threshold."
            elif now<=80:
                message="Measured laboratory capacity is below the illustrative research reference; no vehicle repair decision is inferred."
            else:
                message="Laboratory capacity forecast available; continue measurements. No vehicle-specific conclusion."
            results.append(adapt_result(dict(asset_id=self.asset,source_id=SOURCE,asset_type="laboratory_cell",component="battery",task="lab_soh_forecast",time_basis="recorded_discharge_cycle",as_of=int(cycle),target="relative_capacity_soh",horizon=h,horizon_unit="recorded_cycles",observed=now,estimate=pred,unit="SOH_percent",interval={"lower":pred-q,"upper":pred+q,"interpretation":"source-calibrated empirical interval, no coverage guarantee"},data_quality="valid_secondary_capacity_measurement",model=name,model_version="battery_execution_v1",review=bool(now>80 and pred<=80),notification=False,recommendation=message,evidence_domain=DOMAIN,fault_probability=None)))
        self.history=history
        return results
