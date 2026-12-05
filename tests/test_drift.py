import numpy as np
from src.drift import psi, profile, psi_from_profile, drift_check, reference_profile, WATCH
from src.data import load_csv
from src.features import feature_frame


def test_psi_identical_and_shift():
    x=np.tile(np.arange(100,dtype=float),3)
    assert psi(x,x)<1e-10
    assert psi(x,x+1000)>.25


def test_constant_reference_both_directions():
    x=np.ones(300)
    assert psi(x,np.ones(30)*2)>.25
    assert psi(x,np.zeros(30))>.25


def test_frozen_reference_and_insufficient_support():
    bars=load_csv('data/nvda.csv')
    ref=reference_profile(feature_frame(bars[:900]).dropna())
    manifest={'model_version':'nvda-fixture','trained_through':bars[899]['date'],'drift_reference':ref}
    a=drift_check(bars,manifest,[])
    changed=[dict(b) for b in bars]
    for b in changed[:700]:
        b['volume']*=100
    b=drift_check(changed,manifest,[])
    assert a['psi']==b['psi'] and a['reference_source']=='fitted_model'
    assert not drift_check(bars[:910],manifest,[])['psi']
