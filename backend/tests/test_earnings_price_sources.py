"""Synthetic parser fixtures. No fixture value is a market observation."""

import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from backend.app import earnings_price_sources as sources


class PriceSourceTests(unittest.TestCase):
    def test_option_pair_must_share_live_expiry(self):
        buf = io.BytesIO()
        with ZipFile(buf, 'w') as archive:
            archive.writestr('synthetic.csv', (
                'SYMBOL,INSTRUMENT,TIMESTAMP,EXPIRY_DT,OPTION_TYP\n'
                'TEST,OPTSTK,10-APR-2024,10-APR-2024,CE\n'
                'TEST,OPTSTK,10-APR-2024,10-APR-2024,PE\n'
                'TEST,OPTSTK,10-APR-2024,25-APR-2024,CE\n'
                'TEST,OPTSTK,10-APR-2024,30-MAY-2024,PE\n'
            ))
        self.assertIsNone(sources.expiry_witness(buf.getvalue(), date(2024, 4, 10), date(2024, 4, 12), 'TEST'))

    def test_missing_filing_has_unknown_membership_without_fetch(self):
        cache = Mock()
        row = {'symbol': 'TCS', 'period_end': '2025-03-31', 'released_at': None}
        [witness] = sources.get_eligibility(cache, [row], [])
        self.assertIsNone(witness['source_id'])
        self.assertEqual(witness['status'], 'unknown')
        self.assertFalse(witness['eligible'])
        cache.get.assert_not_called()

    def test_filing_date_in_exchange_timezone_controls_holiday_witness(self):
        # Synthetic filing released Friday morning IST, still Thursday in UTC.
        row = {'symbol': 'TCS', 'period_end': '2025-12-31', 'released_at': '2026-01-15T21:30:00+00:00'}
        sessions = [{'date': '2026-01-13'}, {'date': '2026-01-14'}, {'date': '2026-01-16'}]
        with patch.object(sources, 'expiry_witness', return_value=date(2026, 1, 27)):
            [witness] = sources.get_eligibility(Mock(), [row], sessions)
        self.assertEqual((witness['event_date'], witness['witness_session']), ('2026-01-16', '2026-01-14'))

    def test_closed_day_and_missing_session_are_distinct(self):
        # Synthetic incomplete index response omits every scheduled day.
        calendar = sources.get_calendar(Mock(), {sources.INDEX: {}})
        by_day = {row['date']: row for row in calendar}
        self.assertNotIn('2026-01-15', by_day)
        self.assertEqual(by_day['2026-01-16']['kind'], 'missing')
        self.assertEqual(by_day['2024-11-01']['open_at'], '2024-11-01T18:00:00+05:30')

    def test_range_rows_require_identity_date_unique_and_finite_ohlc(self):
        row = dict(EOD_INDEX_NAME=sources.INDEX, EOD_TIMESTAMP='16-APR-2025',
                   EOD_OPEN_INDEX_VAL=101, EOD_HIGH_INDEX_VAL=102, EOD_LOW_INDEX_VAL=100, EOD_CLOSE_INDEX_VAL=101)
        day = date(2025, 4, 16)
        for records in ([row, row], [dict(row, EOD_CLOSE_INDEX_VAL='NaN')], [dict(row, EOD_INDEX_NAME='NIFTY BANK')],
                        [dict(row, EOD_TIMESTAMP='17-APR-2025')]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                sources.daily_rows(records, sources.INDEX, day, day, 'synthetic')

    def test_corrupt_cache_cannot_silently_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = sources.Cache(Path(directory), offline=True)
            url = 'https://example.test/synthetic'
            (cache.raw / 'test.json').write_text('[]')
            (cache.raw / 'test.json.meta.json').write_text(json.dumps({'url': url, 'sha256': 'changed'}))
            with self.assertRaisesRegex(ValueError, 'digest'):
                cache.get('test.json', url, b'[')
