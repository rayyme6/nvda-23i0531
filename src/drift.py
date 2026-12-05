"""Fixed causal distribution/performance monitoring; no future labels."""
import numpy as np
from src.features import feature_frame

POLICY = {'reference_min':120,'recent_window':30,'psi_bins':5,'psi_threshold':0.25,
          'min_shifted_features':2,'performance_window':20,'brier_excess':0.05}
WATCH = ['ret1','volatility20','range_pct','volume_relative']

def psi(reference,recent):
    edges=np.unique(np.quantile(reference,np.linspace(0,1,POLICY['psi_bins']+1)))
    if len(edges)<3:
        # A constant reference can still shift; split at its observed value.
        edges=np.array([-np.inf,float(np.median(reference)),np.inf])
    else:
        edges[0],edges[-1]=-np.inf,np.inf
    a=np.histogram(reference,bins=edges)[0].astype(float)+0.5
    b=np.histogram(recent,bins=edges)[0].astype(float)+0.5
    a/=a.sum(); b/=b.sum()
    return float(np.sum((b-a)*np.log(b/a)))

def drift_check(bars,manifest,outcomes):
    frame=feature_frame(bars).dropna()
    n=POLICY['recent_window']
    recent=frame.iloc[-n:]
    cutoff=manifest['trained_through'] if manifest else ''
    ref=frame[(frame.index<=cutoff)&(frame.index<recent.index[0])] if len(recent) else frame.iloc[:0]
    stats={}
    if len(ref)>=POLICY['reference_min'] and len(recent)==n:
        stats={k:psi(ref[k].to_numpy(),recent[k].to_numpy()) for k in WATCH}
    matured=sorted((o for o in outcomes if o.get('model_version')==(manifest or {}).get('model_version')),
                   key=lambda o:o['target_date'])[-POLICY['performance_window']:]
    excess=None
    if len(matured)==POLICY['performance_window']:
        excess=float(np.mean([o['brier']-o['baseline_brier'] for o in matured]))
    shifted=sum(v>=POLICY['psi_threshold'] for v in stats.values())
    signals=[]
    if shifted>=POLICY['min_shifted_features']: signals.append('distribution')
    if excess is not None and excess>=POLICY['brier_excess']: signals.append('performance')
    return {'detected':bool(signals),'signals':signals,'psi':stats,'shifted_features':shifted,
            'reference_n':len(ref),'recent_n':len(recent),'matured_n':len(matured),
            'brier_excess':excess,'criteria':dict(POLICY)}
