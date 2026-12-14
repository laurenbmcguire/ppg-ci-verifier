"""The date gate says which piece of evidence is missing. It never relaxes the gate."""
import unittest
from unittest import mock

from hosting import source_date_contracts as contracts

SITE = contracts.SITE
LIST = contracts.LIST
DATE = {'Date': {'id': '11111111-2222-3333-4444-555555555555', 'name': 'Date', 'dateTime': {'format': 'dateOnly'}}}
PACIFIC = {'Id': 13, 'Description': '(UTC-08:00) Pacific Time (US and Canada)', 'Information': {'Bias': 480, 'StandardBias': 0, 'DaylightBias': -60}}


class Reasons(unittest.TestCase):
    def reason(self, columns=DATE, cert=True, site_url=contracts.SITE_URL, answer=(200, contracts.EXPECTED_TIMEZONE)):
        with mock.patch('hosting.photo_embed.certificate_ready', return_value=cert), \
             mock.patch.object(contracts, '_site_url', return_value=site_url), \
             mock.patch('hosting.photo_embed._get', return_value=answer):
            return contracts.capture_contract_with_reason(SITE, LIST, columns)

    def test_confirmed_source_has_no_reason(self):
        contract, why = self.reason()
        self.assertIsNone(why)
        self.assertEqual(contract['zone'], 'America/Chicago')

    def test_missing_date_column(self):
        self.assertEqual(self.reason(columns={}), (None, 'the list has no column whose internal name is Date'))

    def test_date_and_time_column(self):
        cols = {'Date': dict(DATE['Date'], dateTime={'format': 'dateTime'})}
        self.assertIn('not set to Date Only (SharePoint reports dateTime)', self.reason(columns=cols)[1])

    def test_no_certificate(self):
        self.assertIn('certificate is not set up', self.reason(cert=False)[1])

    def test_refused_read(self):
        self.assertIn('HTTP 403', self.reason(answer=(403, 'denied'))[1])

    def test_pacific_site_is_read_in_its_own_zone(self):
        from hosting.reconcile import item_day
        contract, why = self.reason(answer=(200, PACIFIC))
        self.assertIsNone(why)
        self.assertEqual(contract['zone'], 'America/Los_Angeles')
        self.assertTrue(contracts.contract_matches(contract, SITE, LIST, DATE))
        # midnight Pacific on Dec 11 is 08:00 UTC; in summer (PDT) midnight is 07:00 UTC
        self.assertEqual(item_day({'Date': '2026-12-11T08:00:00Z'}, DATE, site_id=SITE, list_id=LIST, date_contract=contract), ('2026-12-11', 'business_date'))
        self.assertEqual(item_day({'Date': '2026-07-10T07:00:00Z'}, DATE, site_id=SITE, list_id=LIST, date_contract=contract), ('2026-07-10', 'business_date'))
        # a Central midnight on a Pacific site is not midnight there: still unconfirmed
        self.assertEqual(item_day({'Date': '2026-12-11T06:00:00Z'}, DATE, site_id=SITE, list_id=LIST, date_contract=contract)[0], None)

    def test_central_site_still_reads_central(self):
        from hosting.reconcile import item_day
        contract, _ = self.reason()
        self.assertEqual(item_day({'Date': '2026-12-11T06:00:00Z'}, DATE, site_id=SITE, list_id=LIST, date_contract=contract), ('2026-12-11', 'business_date'))
        self.assertEqual(item_day({'Date': '2026-12-11T08:00:00Z'}, DATE, site_id=SITE, list_id=LIST, date_contract=contract)[0], None)

    def test_a_contract_cannot_name_a_zone_its_evidence_does_not_stand_for(self):
        contract, _ = self.reason(answer=(200, PACIFIC))
        self.assertFalse(contracts.receipt_contract_current(dict(contract, zone='America/Chicago')))
        self.assertFalse(contracts.receipt_contract_current(dict(contract, zone='Asia/Tokyo')))

    def test_other_time_zone_is_named_and_still_refused(self):
        eastern = {'Id': 10, 'Description': '(UTC-05:00) Eastern Time (US and Canada)', 'Information': {'Bias': 300, 'StandardBias': 0, 'DaylightBias': -60}}
        contract, why = self.reason(answer=(200, eastern))
        self.assertIsNone(contract)
        self.assertIn('Eastern Time', why)

    def test_pacific_name_with_other_numbers_is_refused(self):
        odd = dict(PACIFIC, Information={'Bias': 420, 'StandardBias': 0, 'DaylightBias': -60})
        self.assertIsNone(self.reason(answer=(200, odd))[0])

    def test_capture_contract_records_the_reason(self):
        with mock.patch('hosting.photo_embed.certificate_ready', return_value=False):
            self.assertIsNone(contracts.capture_contract(SITE, LIST, DATE))
        self.assertIn('certificate', contracts.last_gap.get())


if __name__ == '__main__':
    unittest.main()
