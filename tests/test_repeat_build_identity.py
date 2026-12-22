"""Repeated daily builds do not duplicate an unchanged provisional workbook."""
import io
import time
import unittest
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch
from openpyxl import load_workbook
from hosting import builder, shifts


class RepeatBuildIdentity(unittest.TestCase):
    def test_new_build_explicitly_requests_fresh_source(self):
        with patch('hosting.sharepoint.configured', return_value=True), patch('hosting.sharepoint._list_items', return_value=None) as read:
            with self.assertRaises(builder.BuildError):
                builder.day_rows('SYNTHETIC-1', '2026-12-21', shifts.DEFAULT, site_id='site', list_id='list')
        read.assert_called_once_with('SYNTHETIC-1', None, site_id='site', list_id='list', refresh=True)

    def test_unchanged_bytes_after_clock_tick_and_late_row_changes_bytes(self):
        job, day = 'SYNTHETIC-1', '2026-12-21'
        row = dict(shift='2', shift_name='Shift 2', date=day, part='Part A', identifier='SYN-1',
                   inspected=8, certified=8, rejected=0, condition='OK', defect='',
                   area='', inspected_for='', comment='')
        def build(rows):
            return builder.build_xlsx(job, day, rows, shifts.DEFAULT, {'customer':'Synthetic'})
        first = build([row]); time.sleep(2.1); again = build([row])
        self.assertEqual(sha256(first).hexdigest(), sha256(again).hexdigest())
        self.assertEqual(first, again)
        late = deepcopy(row); late['identifier'] = 'SYN-2'
        changed = build([row,late])
        self.assertNotEqual(sha256(first).hexdigest(), sha256(changed).hexdigest())
        book = load_workbook(io.BytesIO(changed), data_only=True)
        self.assertIn('2nd Shift',book.sheetnames)
        self.assertEqual(book['2nd Shift']['G16'].value,8)
        self.assertEqual(book['2nd Shift']['G17'].value,8)
