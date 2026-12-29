"""Approved template audit ledger must be compared, never counted as production."""
import io
import unittest
from openpyxl import Workbook
from hosting.spreadsheets import inspect_spreadsheet

def book(qty=9, signature=True, omit=False, extra=False):
    w=Workbook()
    s=w.active; s.title='1st Shift'
    s.append(['Date','Shift','Part Number','Identifier','Quantity Inspected','Recorded Quantity OK','Raw Reject Quantity','Source item'])
    s.append([None,'1','fixture-part','fixture-label',9,9,None,'3'])
    x=w.create_sheet('_Calc');x.sheet_state='hidden'
    for k,v in [
        ('Template SHA256','a'*64),('Source scope','{}'),('Source receipt SHA256','b'*64),
        ('Capture time','2026-12-29T06:00:00Z'),('Status','HELD'),('Observed rows',1),
        ('Source issue','Work date unknown'),('Raw NOK null/absent rows',1)]:
        x.append([k,v])
    if not signature: x['A1']='Different workbook'
    x.append([])
    x.append(['Source ID','Version','Native date','Shift','Inspected','Recorded OK','Raw NOK','Raw NOK state','Part','Identifier','Condition','Comments','Photo ref count','Source link'])
    if not omit: x.append(['3','1.0',None,'1',qty,9,None,'absent','fixture-part','fixture-label','OK',None,0,'https://example.sharepoint.com/sites/Fixture/Lists/Fixture/3_.000'])
    if extra: x.append(['4','1.0',None,'1',2,2,None,'absent','fixture-part','other-label','OK',None,0,'https://example.sharepoint.com/sites/Fixture/Lists/Fixture/4_.000'])
    b=io.BytesIO();w.save(b);return b.getvalue()

class TemplateLedger(unittest.TestCase):
    def test_audit_count_once(self):
        r=inspect_spreadsheet('held.xlsx',book())
        self.assertEqual(r['record_count'],1)
        self.assertEqual(r['totals']['inspected']['total'],'9')
        self.assertIsNone(r['totals']['rejected']['total'])
        self.assertEqual(r['dataset_selection']['roles']['_Calc'],'source_export')
        self.assertIn('0 missing, 0 extra, 0 value differences',r['dataset_selection']['notes'][0])
        self.assertEqual(r['release_status'],'held')
        self.assertNotIn('duplicate_identifier',r['finding_counts'])
    def test_mismatch_still_flagged(self):
        r=inspect_spreadsheet('held.xlsx',book(qty=10))
        self.assertIn('source_sheet_value_mismatch',r['finding_counts'])
        self.assertEqual(r['record_count'],1)
    def test_extra_not_hidden(self):
        r=inspect_spreadsheet('held.xlsx',book(extra=True))
        self.assertIn('source_record_not_in_report',r['finding_counts'])
        self.assertEqual(r['record_count'],1)
    def test_unrecognized_hidden_sheet_not_silently_excluded(self):
        r=inspect_spreadsheet('held.xlsx',book(signature=False))
        self.assertNotEqual(r['dataset_selection']['roles']['_Calc'],'source_export')
        self.assertIn('hidden_sheet_with_data',r['finding_counts'])

if __name__=='__main__': unittest.main()
