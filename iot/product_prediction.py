"""Experimental online regression, evaluated on chronological telemetry.

Shadow mode only: never drives advisory decisions or claims fault diagnosis.
A direct multi-step ridge regression predicts the change from the latest reading
using the current level and recent change. Compared to last-value persistence.
"""
import math
from statistics import median, mean

MIN_TRAIN=12
MIN_TEST=8
HORIZON=30

def fit(samples, x):
    # Standardize two features using only the training rows.
    centers=[mean(row[j] for row in samples) for j in (0,1)]
    scales=[max(math.sqrt(mean((row[j]-centers[j])**2 for row in samples)),1e-9) for j in (0,1)]
    ybar=mean(row[2] for row in samples)
    a=b=c=d=e=0.
    for u,v,y in samples:
        u=(u-centers[0])/scales[0];v=(v-centers[1])/scales[1]
        a+=u*u;b+=u*v;c+=v*v;d+=u*(y-ybar);e+=v*(y-ybar)
    # Fixed ridge penalty; no hyperparameter tuning on the evaluation window.
    a+=1.;c+=1.;det=a*c-b*b
    w1=(c*d-b*e)/det;w2=(a*e-b*d)/det
    return x[0]+ybar+w1*(x[0]-centers[0])/scales[0]+w2*(x[1]-centers[1])/scales[1]

def evaluate(points, lo, hi, *, stale=False, mode="bench"):
    def result(status, **extra):
        return dict(status=status, horizon_seconds=HORIZON, method="direct ridge regression", scope="experimental shadow model; not fault diagnosis", **extra)
    if mode not in ("bench","gateway"): return result("unsupported_source")
    if stale: return result("stale")
    points=list(points)[-120:]
    if len(points)<4: return result("collecting", sample_count=len(points))
    gaps=[b[0]-a[0] for a,b in zip(points,points[1:])]
    if any(not math.isfinite(g) or g<=0 for g in gaps): return result("irregular_sampling")
    # Determine recent cadence, then use only the contiguous recent segment.
    dt=median(gaps[-8:])
    if not 0.5<=dt<=15: return result("unsupported_cadence")
    start=len(points)-1
    while start>0 and abs(gaps[start-1]-dt)<=dt*.15: start-=1
    points=points[start:]
    step=round(HORIZON/dt)
    if step<2 or abs(step*dt-HORIZON)>1.5: return result("unsupported_cadence")
    values=[p[1] for p in points]
    if any(not math.isfinite(v) or not lo<=v<=hi for v in values): return result("invalid_history")
    if len(values)<MIN_TRAIN+MIN_TEST+2*step+1:
        return result("collecting",sample_count=len(values),required_samples=MIN_TRAIN+MIN_TEST+2*step+1)
    def feature(i): return (values[i],values[i]-values[i-1])
    def training(i):
        # Target of every training example is at or before forecast origin i.
        return [(*feature(j),values[j+step]-values[j]) for j in range(1,i-step+1)]
    errors=[];baseline=[]
    for i in range(len(values)-step-MIN_TEST,len(values)-step):
        rows=training(i)
        if len(rows)<MIN_TRAIN: return result("collecting",sample_count=len(values))
        if abs(points[i+step][0]-points[i][0]-HORIZON)>1.5: return result("irregular_sampling")
        predicted=fit(rows,feature(i))
        if not math.isfinite(predicted) or not lo<=predicted<=hi: return result("out_of_bounds")
        errors.append(abs(predicted-values[i+step]));baseline.append(abs(values[i]-values[i+step]))
    mae=mean(errors);base=mean(baseline)
    evidence=dict(sample_count=len(values),evaluation_count=len(errors),mae=mae,baseline_mae=base)
    if base<=1e-9 or mae>=.9*base: return result("baseline_not_beaten",**evidence)
    predicted=fit(training(len(values)-1),feature(len(values)-1))
    if not math.isfinite(predicted) or not lo<=predicted<=hi: return result("out_of_bounds",**evidence)
    return result("experimental_forecast",value=predicted,**evidence)
