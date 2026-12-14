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

    def test_other_time_zone_is_named_and_still_refused(self):
        contract, why = self.reason(answer=(200, PACIFIC))
        self.assertIsNone(contract)
        self.assertIn('Pacific Time', why)

    def test_capture_contract_records_the_reason(self):
        with mock.patch('hosting.photo_embed.certificate_ready', return_value=False):
            self.assertIsNone(contracts.capture_contract(SITE, LIST, DATE))
        self.assertIn('certificate', contracts.last_gap.get())


if __name__ == '__main__':
    unittest.main()
