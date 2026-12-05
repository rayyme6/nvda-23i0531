import csv
import hashlib
import json
import pytest
from src.data import DataError, load_csv, validate_bars, write_csv, snapshot_sha256

BASE = dict(date='2018-02-02', open=10, high=12, low=9, close=11, volume=100)

@pytest.mark.parametrize('patch', [
    {'date':'2018-02-30'}, {'date':'2018-2-2'}, {'date':None},
    {'open':0}, {'close':None}, {'high':float('inf')}, {'low':float('nan')},
    {'open':True}, {'close':'11'}, {'low':13}, {'high':10}, {'close':13},
    {'volume':-1}, {'volume':1.5}, {'volume':True}, {'volume':'100'}, {'extra':1},
])
def test_invalid(patch):
    with pytest.raises(DataError):
        validate_bars([{**BASE, **patch}])

@pytest.mark.parametrize('bars', [[], [BASE, BASE], [BASE, {**BASE,'date':'2018-02-01'}], [{k:v for k,v in BASE.items() if k!='close'}]])
def test_invalid_snapshot(bars):
    with pytest.raises(DataError):
        validate_bars(bars)


def test_weekend_gap_zero_volume():
    bars = validate_bars([BASE, {**BASE,'date':'2018-02-05','volume':0}])
    assert len(bars)==2 and bars[1]['volume']==0


def test_filter_and_roundtrip(tmp_path):
    path = tmp_path/'all.csv'
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=[*BASE,'Name']); w.writeheader()
        w.writerow({**BASE,'Name':'AAPL'}); w.writerow({**BASE,'Name':'NVDA'})
    rows = load_csv(path)
    assert rows == [BASE]
    out = tmp_path/'nvda.csv'; write_csv(out, rows)
    assert load_csv(out) == rows
    assert 'Name' not in out.read_text().splitlines()[0]

@pytest.mark.parametrize('volume', ['1.5','NaN','-1',''])
def test_csv_invalid_volume(tmp_path, volume):
    path=tmp_path/'bad.csv'; path.write_text(f'date,open,high,low,close,volume\n2018-02-02,10,12,9,11,{volume}\n')
    with pytest.raises(DataError): load_csv(path)


def test_canonical_hash_uses_original_numeric_types():
    bars=[BASE,{**BASE,'date':'2018-02-05'}]
    expected=hashlib.sha256(json.dumps(bars,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    assert snapshot_sha256(bars[::-1]) == expected
