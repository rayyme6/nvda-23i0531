"""Fixed, training-reference distribution and matured-performance drift."""
import numpy as np
from src.features import feature_frame

POLICY = {'reference_min':120,'recent_window':30,'psi_bins':5,'psi_threshold':0.25,
          'min_shifted_features':2,'performance_window':20,'brier_excess':0.05}
WATCH = ['ret1','volatility20','range_pct','volume_relative']


def profile(reference):
    a=np.asarray(reference,dtype=float)
    cuts=np.unique(np.quantile(a,np.linspace(0,1,POLICY['psi_bins']+1)))
    if len(cuts)==1:
        x=float(cuts[0]); eps=max(abs(x)*1e-8,1e-12)
        cuts=[x-eps,x+eps]
    else:
        cuts=cuts[1:-1].tolist()
        if not cuts:
            cuts=[float(np.median(a))]
    counts=np.histogram(a,bins=[-np.inf,*cuts,np.inf])[0]
    return {'cuts':list(cuts),'counts':counts.tolist(),'n':len(a)}


def reference_profile(frame):
    return {k:profile(frame[k].to_numpy()) for k in WATCH}


def psi_from_profile(ref,recent):
    a=np.asarray(ref['counts'],dtype=float)+.5
    b=np.histogram(recent,bins=[-np.inf,*ref['cuts'],np.inf])[0].astype(float)+.5
    a/=a.sum(); b/=b.sum()
    return float(np.sum((b-a)*np.log(b/a)))


def psi(reference,recent):
    return psi_from_profile(profile(reference),recent)


def drift_check(bars,manifest,outcomes):
    frame=feature_frame(bars).dropna()
    n=POLICY['recent_window']
    recent=frame.iloc[-n:]
    cutoff=manifest['trained_through'] if manifest else ''
    ref=frame[(frame.index<=cutoff)&(frame.index<recent.index[0])] if len(recent) else frame.iloc[:0]
    stored=(manifest or {}).get('drift_reference')
    if stored:
        profiles=stored
        ref_n=min(p['n'] for p in profiles.values())
        # A recent window overlapping the fitted reference is not a new distribution test.
        independent=len(recent)==n and recent.index[0]>cutoff
    else:
        profiles=reference_profile(ref) if len(ref)>=POLICY['reference_min'] else {}
        ref_n=len(ref)
        independent=True
    stats={}
    if ref_n>=POLICY['reference_min'] and len(recent)==n and independent:
        stats={k:psi_from_profile(profiles[k],recent[k].to_numpy()) for k in WATCH}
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
            'reference_n':ref_n,'recent_n':len(recent),'matured_n':len(matured),
            'reference_source':'fitted_model' if stored else 'historical_cutoff_fallback',
            'distribution_status':'MEASURED' if stats else 'INSUFFICIENT_INDEPENDENT_SUPPORT',
            'brier_excess':excess,'criteria':dict(POLICY)}
