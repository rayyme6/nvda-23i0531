"""Strict OHLCV ingestion; no imputation or price adjustment."""
import csv
import hashlib
import json
import math
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

FIELDS = ('date', 'open', 'high', 'low', 'close', 'volume')

class DataError(ValueError):
    pass


def validate_bars(bars):
    """Validate chronological API records and return normalized copies."""
    if not bars:
        raise DataError('empty snapshot')
    result, previous = [], None
    for i, bar in enumerate(bars):
        try:
            if not isinstance(bar, dict) or set(bar) != set(FIELDS):
                raise ValueError('incorrect schema')
            day = bar['date']
            if not isinstance(day, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
                raise ValueError('invalid ISO date')
            date.fromisoformat(day)
            if previous is not None and day <= previous:
                raise ValueError('duplicate or nonchronological date')
            out = {'date': day}
            for key in FIELDS[1:5]:
                v = bar[key]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
                    raise ValueError(f'invalid {key}')
                out[key] = float(v)
            v = bar['volume']
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise ValueError('invalid volume')
            out['volume'] = v
            if not out['low'] <= min(out['open'], out['close']) <= max(out['open'], out['close']) <= out['high']:
                raise ValueError('invalid OHLC range')
            result.append(out)
            previous = day
        except (ValueError, TypeError, OverflowError) as exc:
            raise DataError(f'row {i + 1}: {exc}') from exc
    return result


def load_csv(path):
    """Accept six-column NVDA CSV or seven-column multi-ticker source."""
    with open(path, encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        if len(header) != len(set(header)) or set(header) not in (set(FIELDS), set(FIELDS) | {'Name'}):
            raise DataError('incorrect CSV header')
        bars = []
        for row in reader:
            if 'Name' in header and row['Name'] != 'NVDA':
                continue
            try:
                if None in row or any(row[k] is None for k in FIELDS):
                    raise ValueError('missing or extra CSV value')
                vol = Decimal(row['volume'])
                if not vol.is_finite() or vol != vol.to_integral_value() or vol < 0:
                    raise ValueError('invalid volume')
                bars.append({'date': row['date'], **{k: float(row[k]) for k in FIELDS[1:5]}, 'volume': int(vol)})
            except (ValueError, TypeError, InvalidOperation, OverflowError) as exc:
                raise DataError(f'CSV line {reader.line_num}: {exc}') from exc
    return validate_bars(bars)


def write_csv(path, bars):
    rows = validate_bars(bars)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def snapshot_sha256(bars):
    """Hash raw received bars, before normalization; stable duplicate ordering."""
    ordered = sorted(bars, key=lambda x: x['date'])
    payload = json.dumps(ordered, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()
