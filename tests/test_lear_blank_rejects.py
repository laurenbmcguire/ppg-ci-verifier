from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch

from openpyxl import load_workbook
from source_first_fixture import MAP, capture
from hosting import source_first as sf, source_first_workbook as wb


def sealed(c):
    return sf.seal({k: v for k, v in c.items() if k not in ('snapshot_hash', 'envelope_hash')})


def fixture():
    c = capture()
    c['scope'].update(list_id=sf._LEAR_LIST, job='2206')
    m = deepcopy(MAP)
    m['fields'].update(sf._LEAR_FIELDS)
    c['columns'].update({v: dict(name=v) for v in sf._LEAR_FIELDS.values()})
    c['columns']['QuantityNOK'].update(number={}, required=False)
    c['records'] = []
    for i, blank in enumerate(({}, {'QuantityNOK': None}, {'QuantityNOK': ''}, {'QuantityNOK': '  '}), 1):
        seed = capture()['records'][0]
        c['records'].append(dict(seed, id=str(i), raw={'Date': seed['day'], 'Shift': '2',
            'Part': '0001', 'Identifier': f'000{i}', 'QuantityInspected': 8,
            'QuantityOK': 8, 'Condition': 'OK', **blank}))
    return sealed(c), m


class LearBlankRejects(unittest.TestCase):
    def setUp(self):
        # The fixture is synthetic; production's private site fingerprint is
        # never replaced or published as part of this test.
        self.site = patch.object(sf, '_LEAR_SITE_DIGEST', sf.digest(capture()['scope']['site_id']))
        self.site.start(); self.addCleanup(self.site.stop)

    def test_preserves_raw_and_writes_final_held_quantities(self):
        c, m = fixture()
        before = deepcopy(c)
        rows, findings = sf.reviewed_rows(c, m, [])
        self.assertFalse([x for x in findings if x['blocking']])
        self.assertEqual(c, before)
        self.assertEqual([r['values']['rejected']['type'] for r in rows], ['absent', 'null', 'text', 'text'])
        self.assertEqual([r['resolved']['rejected'] for r in rows], [0] * 4)
        header = wb.header({}, c)
        contract = wb.contract()
        binding = sf.binding(c, m, [], header, contract['clean_sha256'], sf.digest(contract), wb.generator_hash())
        raw, v = wb.build(rows, header, c, binding, {})
        book = load_workbook(BytesIO(raw), data_only=True)
        self.assertEqual([book['Summary'][a].value for a in ('G24', 'I24', 'K24')], [32, 32, 0])
        self.assertIn('PPG rule', book['Summary']['J67'].value)
        self.assertEqual(v['rejected_quantity_derived_zero_count'], 4)
        self.assertFalse(v['current_sharepoint_claim'])

    def test_nonconforming_blank_stays_unknown(self):
        for update in ({'QuantityOK': 7}, {'QuantityOK': None}, {'Condition': 'NOK'}, {'Defects': 'Scratch'},
                       {'QuantityReworked': 1}, {'QuantityInspected': 0, 'QuantityOK': 0}):
            with self.subTest(update=update):
                c, m = fixture()
                c['records'][0]['raw'].update(update)
                rows, findings = sf.reviewed_rows(sealed(c), m, [])
                self.assertIsNone(rows[0]['resolved']['rejected'])
                self.assertTrue(any(x['field']=='rejected' and x['blocking'] for x in findings))

    def test_exact_scope_schema_and_mapping_are_required(self):
        for variant in ('different site', 'different list', 'required', 'schema unknown', 'unmapped', 'wrong field'):
            with self.subTest(variant=variant):
                c, m = fixture()
                if variant == 'different site': c['scope']['site_id'] = 'other'
                if variant == 'different list': c['scope']['list_id'] = 'other'
                if variant == 'required': c['columns']['QuantityNOK']['required'] = True
                if variant == 'schema unknown': del c['columns']['QuantityNOK']['number']
                if variant == 'unmapped': m['fields']['rejected'] = None
                if variant == 'wrong field': m['fields']['rejected'] = 'Rejected'
                rows, findings = sf.reviewed_rows(sealed(c), m, [])
                self.assertIsNone(rows[0]['resolved']['rejected'])
                self.assertTrue(any(x['field']=='rejected' and x['blocking'] for x in findings))

    def test_partial_or_empty_capture_cannot_claim_zero(self):
        c, m = fixture()
        c['coverage']['items_terminal'] = False
        with self.assertRaises(sf.ReviewError):
            sf.reviewed_rows(c, m, [])
        c['coverage']['items_terminal'] = True
        c['records'] = []
        rows, findings = sf.reviewed_rows(sealed(c), m, [])
        self.assertEqual(rows, [])
        self.assertTrue(any(x['code']=='empty_scope' and x['blocking'] for x in findings))

    def test_explicit_reject_marked_ok_blocks_even_if_arithmetic_balances(self):
        c, m = fixture()
        c['records'][0]['raw'].update(QuantityNOK=1, QuantityOK=7)
        rows, findings = sf.reviewed_rows(sealed(c), m, [])
        self.assertEqual(rows[0]['resolved']['rejected'], 1)
        self.assertTrue(any(x['code']=='condition_reject_conflict' and x['blocking'] for x in findings))
