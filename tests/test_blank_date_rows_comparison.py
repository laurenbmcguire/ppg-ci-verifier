"""The SharePoint comparison shows the list as it is: a row with a blank Date is counted, not a reason to refuse every day."""
from unittest.mock import patch

import pytest

from hosting import sharepoint
from tests.test_source_day_unknown import COL, LIST, SITE, reviewed_time, sp_item  # noqa: F401  (reviewed_time: autouse fixture)


def data(*rows):
    capture = {'site_id': SITE, 'list_id': LIST, 'columns': list(COL.values())}
    return ('arbitrary-name', {'id': LIST, '_capture': capture}, {'Date': 'Date'}, list(rows))


def blank(item_id):
    row = sp_item(item_id, date='2026-11-07T06:00:00Z')
    row['fields']['Date'] = None
    return row


def run(rows, call):
    with patch.object(sharepoint, 'configured', return_value=True), patch.object(sharepoint, '_list_items', return_value=data(*rows)):
        return call()


def test_a_blank_date_row_no_longer_refuses_the_day():
    rows = [sp_item(1, date='2026-11-07T06:00:00Z'), blank(2), blank(3)]
    meta = run(rows, lambda: sharepoint.list_day('synthetic', '2026-11-07'))[2]
    assert meta['rows'] == 1                                    # the blank rows are in no day's comparison
    assert meta['undated'] == {'count': 2, 'items': ['2', '3']}


def test_a_day_with_no_blank_rows_reports_none():
    meta = run([sp_item(1, date='2026-11-07T06:00:00Z')], lambda: sharepoint.list_day('synthetic', '2026-11-07'))[2]
    assert meta['undated'] == {'count': 0, 'items': []}


def test_a_blank_date_row_is_never_given_a_day():
    rows = [sp_item(1, date='2026-11-07T06:00:00Z'), blank(2)]
    assert run(rows, lambda: sharepoint.list_day('synthetic', '2026-11-08')) is None       # nothing on the 8th, blank row included
    history = run(rows, lambda: sharepoint.list_history('synthetic', '2026-11-09'))
    assert [day for day, _, _ in history] == ['2026-11-07']


def test_a_date_that_is_present_but_cannot_be_confirmed_still_refuses():
    odd = sp_item(2, date='2026-11-07T06:00:00Z')
    odd['fields']['Date'] = '2026-11-07T13:45:00Z'               # not midnight in the site's zone
    rows = [sp_item(1, date='2026-11-07T06:00:00Z'), odd]
    with pytest.raises(sharepoint.SharePointError):
        run(rows, lambda: sharepoint.list_day('synthetic', '2026-11-07'))
    with pytest.raises(sharepoint.SharePointError):
        run(rows, lambda: sharepoint.list_history('synthetic', '2026-11-09'))
