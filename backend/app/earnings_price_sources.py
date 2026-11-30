"""Collect reproducible NSE end-of-day inputs for the fixed quarterly-reaction pilot."""

import argparse
import csv
import fcntl
import hashlib
import io
import json
import math
import os
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import ZipFile

from .loader import parse_timestamp
from .earnings_release_sources import filing_slots

BASE = Path(__file__).resolve().parents[2] / 'private-data'
DEFAULT = BASE / 'earnings-reaction'
START, END = date(2024, 3, 22), date(2026, 4, 30)
COHORT = ('HDFCBANK', 'INFY', 'TCS')
INDEX = 'NIFTY 50'
API = 'https://www.nseindia.com/api/'
ARCHIVE = 'https://nsearchives.nseindia.com/content/'
HEADERS = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.nseindia.com/'}

# Within START..END. Annual exchange holidays + election closures. Muhurat trading
# dates belong in SPECIAL (they do have a trading session).
HOLIDAYS = {
    'CMTR59722': '2024-03-25 2024-03-29 2024-04-11 2024-04-17 2024-05-01 2024-06-17 '
                 '2024-07-17 2024-08-15 2024-10-02 2024-11-15 2024-12-25',
    'CMTR61518': '2024-05-20', 'CMTR64960': '2024-11-20',
    'CMTR65587': '2025-02-26 2025-03-14 2025-03-31 2025-04-10 2025-04-14 2025-04-18 '
                 '2025-05-01 2025-08-15 2025-08-27 2025-10-02 2025-10-22 2025-11-05 2025-12-25',
    'CMTR71775': '2026-01-26 2026-03-03 2026-03-26 2026-03-31 2026-04-03 2026-04-14',
    'CMTR72260': '2026-01-15',
}
SPECIAL = {
    '2024-05-18': ('MSD61893', '09:15', '12:30'),  # split session
    '2024-11-01': ('CMTR64628', '18:00', '19:00'),
    '2025-02-01': ('CMTR65729', '09:15', '15:30'),
    '2025-10-21': ('CMTR70319', '13:45', '14:45'),
    '2026-02-01': ('CMTR72349', '09:15', '15:30'),
}
ANNUAL = {2024: 'CMTR59722', 2025: 'CMTR65587', 2026: 'CMTR71775'}


def atomic_write(path, body):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    tmp.replace(path)


class Cache:
    def __init__(self, root, offline=False):
        self.root = root
        self.raw = root / 'price-sources'
        self.raw.mkdir(mode=0o700, exist_ok=True)
        self.raw.chmod(0o700)
        self.offline = offline
        self.sources = {}
        self.downloads = 0

    def get(self, name, url, magic, reuse=False):
        path = self.raw / name
        metadata = self.raw / (name + '.meta.json')
        if metadata.exists():
            ref = json.loads(metadata.read_bytes())
            body = path.read_bytes()
            if ref['url'] != url or ref['sha256'] != hashlib.sha256(body).hexdigest():
                raise ValueError(f'Invalid cache identity or digest: {name}')
        else:
            local = self.previous_evidence(name, url) if reuse else None
            if local:
                body, instant = local
            else:
                if self.offline:
                    raise ValueError(f'Missing offline source {name}')
                with urlopen(Request(url, headers=HEADERS), timeout=40) as response:
                    body = response.read()
                self.downloads += 1
                instant = datetime.now(timezone.utc)
            if not body.lstrip().startswith(magic):
                raise ValueError(f'Unexpected response type: {name}')
            ref = {'source_id': name, 'url': url, 'path': str(path.relative_to(self.root)),
                   'sha256': hashlib.sha256(body).hexdigest(), 'fetched_at': instant.isoformat(),
                   'receipt_kind': 'prior cache file timestamp' if local else 'observed HTTP receipt'}
            atomic_write(path, body)
            atomic_write(metadata, json.dumps(ref, indent=2).encode())
        self.sources[name] = ref
        return body

    @staticmethod
    def previous_evidence(name, url):
        for path in sorted(BASE.glob('shortlist-*/membership-source/' + name)):
            manifest = path.parents[1] / 'membership_provenance.json'
            if not manifest.is_file():
                continue
            context = json.loads(manifest.read_bytes())
            refs = [*context.get('circulars', {}).values(), *context.get('derivative_archives', [])]
            ref = next((item for item in refs if item['url'] == url), None)
            if ref:
                body = path.read_bytes()
                if hashlib.sha256(body).hexdigest() != ref['sha256']:
                    raise ValueError(f'Changed evidence in prior local capture: {path}')
                return body, datetime.fromisoformat(ref['file_time_utc'])
        return None


def daily_rows(data, symbol, start, end, source):
    result = {}
    for row in data:
        if symbol == INDEX:
            if row['EOD_INDEX_NAME'].upper() != INDEX:
                raise ValueError('Unexpected benchmark identity')
            day = datetime.strptime(row['EOD_TIMESTAMP'], '%d-%b-%Y').date()
            fields = ('EOD_OPEN_INDEX_VAL', 'EOD_HIGH_INDEX_VAL', 'EOD_LOW_INDEX_VAL', 'EOD_CLOSE_INDEX_VAL')
        else:
            if (row['CH_SYMBOL'], row['CH_SERIES']) != (symbol, 'EQ'):
                raise ValueError('Unexpected stock or series')
            day = date.fromisoformat(row['CH_TIMESTAMP'])
            fields = ('CH_OPENING_PRICE', 'CH_TRADE_HIGH_PRICE', 'CH_TRADE_LOW_PRICE', 'CH_CLOSING_PRICE')
        opening, high, low, close = (float(row[key]) for key in fields)
        if day in result or not start <= day <= end:
            raise ValueError(f'Unexpected or duplicate date for {symbol} {day}')
        if (not all(math.isfinite(value) for value in (low, opening, close, high))
                or not 0 < low <= min(opening, close) <= max(opening, close) <= high):
            raise ValueError(f'Invalid OHLC for {symbol} {day}')
        result[day] = {'symbol': symbol, 'session': str(day), 'open': opening, 'high': high, 'low': low,
                       'close': close, 'source_id': source, 'close_available_at': f'{day}T23:59:59+05:30'}
    return result


def get_prices(cache):
    prices = {s: {} for s in (*COHORT, INDEX)}
    start = START
    while start <= END:
        # NSE truncates wide range responses. Keep each interval below 70 calendar days.
        end = min(END, start + timedelta(days=55))
        for symbol in prices:
            index = symbol == INDEX
            endpoint = 'historicalOR/indicesHistory' if index else 'historicalOR/cm/equity'
            query = {'indexType': INDEX} if index else {'symbol': symbol, 'series': '["EQ"]'}
            query.update({'from': start.strftime('%d-%m-%Y'), 'to': end.strftime('%d-%m-%Y')})
            name = f'{symbol.replace(" ", "_")}_{start}_{end}.json'
            data = json.loads(cache.get(name, API + endpoint + '?' + urlencode(query), b'{'))['data']
            prices[symbol].update(daily_rows(data, symbol, start, end, name))
        start = end + timedelta(days=1)
    return prices


def get_calendar(cache, prices):
    for ref in sorted(set(HOLIDAYS) | {value[0] for value in SPECIAL.values()}):
        cache.get(ref + '.pdf', ARCHIVE + 'circulars/' + ref + '.pdf', b'%PDF', reuse=True)
    holidays = {day for values in HOLIDAYS.values() for day in values.split()}
    sessions = []
    for offset in range((END - START).days + 1):
        day = START + timedelta(days=offset)
        stamp = str(day)
        special = SPECIAL.get(stamp)
        expected = special or (day.weekday() < 5 and stamp not in holidays)
        observed = day in prices[INDEX]
        if not expected:
            if any(day in series for series in prices.values()):
                raise ValueError(f'Unexpected market day {day}; check calendar circulars')
            continue
        ref, opening, closing = special or (ANNUAL[day.year], '09:15', '15:30')
        sessions.append({'date': stamp, 'kind': ('special' if special else 'regular') if observed else 'missing',
                         'open_at': f'{stamp}T{opening}:00+05:30', 'close_at': f'{stamp}T{closing}:00+05:30',
                         'source_id': ref + '.pdf'})
    return sessions


def get_actions(cache):
    actions, coverage = [], []
    for symbol in COHORT:
        query = {'index': 'equities', 'symbol': symbol, 'from_date': START.strftime('%d-%m-%Y'),
                 'to_date': END.strftime('%d-%m-%Y')}
        name = f'actions_{symbol}_{START}_{END}.json'
        data = json.loads(cache.get(name, API + 'corporates-corporateActions?' + urlencode(query), b'['))
        for row in data:
            day = datetime.strptime(row['exDate'], '%d-%b-%Y').date()
            if row['symbol'] != symbol or not START <= day <= END:
                raise ValueError('Unexpected corporate-action identity or date')
            if row['series'] == 'EQ':
                actions.append({'symbol': symbol, 'ex_date': str(day), 'subject': row['subject'],
                                'source_id': name})
        coverage.append({'symbol': symbol, 'from': str(START), 'to': str(END), 'source_id': name})
    return actions, coverage


def options_archive(day):
    if day < date(2024, 7, 8):
        month = day.strftime('%b').upper()
        name = f'fo{day:%d}{month}{day.year}bhav.csv.zip'
        return name, ARCHIVE + f'historical/DERIVATIVES/{day.year}/{month}/' + name
    name = f'BhavCopy_NSE_FO_0_0_0_{day:%Y%m%d}_F_0000.csv.zip'
    return name, ARCHIVE + 'fo/' + name


def expiry_witness(body, previous, event, symbol):
    sides = defaultdict(set)
    with ZipFile(io.BytesIO(body)) as archive:
        [filename] = archive.namelist()
        with archive.open(filename) as file:
            for row in csv.DictReader(io.TextIOWrapper(file, encoding='utf-8-sig')):
                if 'INSTRUMENT' in row:
                    if row['SYMBOL'] != symbol or row['INSTRUMENT'] != 'OPTSTK':
                        continue
                    session, expiry = (datetime.strptime(row[k], '%d-%b-%Y').date() for k in ('TIMESTAMP', 'EXPIRY_DT'))
                    side = row['OPTION_TYP']
                else:
                    if row['TckrSymb'] != symbol or row['Sgmt'] != 'FO' or row['FinInstrmTp'] != 'STO':
                        continue
                    session, expiry = (date.fromisoformat(row[k]) for k in ('TradDt', 'FininstrmActlXpryDt'))
                    side = row['OptnTp']
                if session != previous or side not in {'CE', 'PE'}:
                    raise ValueError('Invalid stock-option row')
                if expiry >= event:
                    sides[expiry].add(side)
    return min((d for d, present in sides.items() if present == {'CE', 'PE'}), default=None)


def get_eligibility(cache, events, sessions):
    trading_days = [date.fromisoformat(row['date']) for row in sessions]
    result = []
    for row in events:
        symbol = row['symbol']
        if symbol not in COHORT:
            raise ValueError(f'Unexpected cohort symbol {symbol}')
        day = None
        if row.get('released_at'):
            day = parse_timestamp(row['released_at']).date()
        elif row.get('event_date'):
            day = date.fromisoformat(row['event_date'])
        if day is None:
            result.append({'symbol': symbol, 'period_end': row['period_end'], 'event_date': None,
                           'witness_session': None, 'available_at': None, 'expiry': None,
                           'eligible': False, 'status': 'unknown', 'reason': 'missing_release_time',
                           'source_id': None})
            continue
        previous = max(d for d in trading_days if d < day)
        name, url = options_archive(previous)
        body = cache.get(name, url, b'PK', reuse=True)
        expiry = expiry_witness(body, previous, day, symbol)
        result.append({'symbol': symbol, 'period_end': row['period_end'], 'event_date': str(day),
                       'witness_session': str(previous), 'available_at': f'{previous}T23:59:59+05:30',
                       'expiry': str(expiry) if expiry else None, 'eligible': bool(expiry),
                       'status': 'confirmed' if expiry else 'unknown', 'source_id': name})
    return result


def prepare(root, events, offline=False):
    if not events:
        raise ValueError('A quarterly release roster is required before publishing market inputs.')
    keys = [(row['symbol'], row['period_end']) for row in events]
    if len(keys) != len(set(keys)):
        raise ValueError('Duplicate company and reporting period in filing roster.')
    events = sorted(events, key=lambda row: (row['symbol'], row['period_end']))
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    if root.resolve() == DEFAULT.resolve():
        root.chmod(0o700)
    # Serialize the source/receipt pair and final manifest across concurrent collectors.
    with (root / '.price-collector.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _prepare_locked(root, events, offline)


def _prepare_locked(root, events, offline):
    cache = Cache(root, offline)
    prices = get_prices(cache)
    sessions = get_calendar(cache, prices)
    actions, coverage = get_actions(cache)
    eligibility = get_eligibility(cache, events, sessions)
    records = [v for series in prices.values() for _, v in sorted(series.items())]
    output = {
        'version': 'nse-earnings-pilot-prices-1', 'start': str(START), 'end': str(END),
        'publication_assumption': 'Final daily prices and final F&O bhavcopy modeled available at 23:59:59 IST '
                                  'on their trade date. Actual historical local receipt times are unavailable.',
        'calendar_scope': 'Scheduled NSE cash sessions reconciled to NIFTY 50. Missing benchmark sessions stay '
                          'in the sequence. May 18 2024 had two trading intervals.',
        'prices': records, 'sessions': sessions, 'actions': actions, 'action_coverage': coverage,
        'eligibility': eligibility, 'sources': list(cache.sources.values()),
    }
    atomic_write(root / 'prices.json', (json.dumps(output, indent=2) + '\n').encode())
    return {'http_requests': cache.downloads, 'prices': {symbol: len(v) for symbol, v in prices.items()},
            'scheduled_sessions': len(sessions), 'missing_benchmark': [s['date'] for s in sessions if s['kind'] == 'missing'],
            'actions': len(actions), 'eligibility': len(eligibility), 'confirmed': sum(r['eligible'] for r in eligibility)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT)
    parser.add_argument('--events', type=Path, help='Filing manifest (defaults to releases.json under --output)')
    parser.add_argument('--offline', action='store_true', help='Permit only local source evidence')
    args = parser.parse_args()
    path = args.events or args.output / 'releases.json'
    if not path.is_file():
        parser.error(f'Missing release roster {path}; run the filing collector first.')
    payload = json.loads(path.read_bytes())
    events = filing_slots(payload) if isinstance(payload, dict) else payload
    print(json.dumps(prepare(args.output, events, args.offline), indent=2))


if __name__ == '__main__':
    main()
