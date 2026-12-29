import unittest
from datetime import datetime,timezone,timedelta
from hosting.check_catalog import for_report, catalog
from hosting.spreadsheets import CHECKER_VERSION
class ReportChecklist(unittest.TestCase):
    def test_no_evidence_never_passes(self):
        r=for_report({}, {}, {})
        self.assertEqual(len(r),8)
        self.assertEqual(r[0]['status'],'Incomplete or outdated')
        self.assertEqual(r[3]['status'],'Not verified')
        self.assertEqual(r[6]['status'],'Not established by this checklist')
        self.assertEqual(r[-1]['status'],'Delivery paused')
    def test_current_aggregate_and_stale_source(self):
        item=dict(checker_version=CHECKER_VERSION,internal_check_status='findings',check_hash='x',checked_at='2026-12-28T00:00:00Z')
        data=dict(issues=[dict(source='Checks')],dismissed=[dict(source='Checks')],sharepoint=dict(status='match',source_verified=True),ai=dict(status='stale'))
        r=for_report(item,data,dict(expires_at=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()))
        self.assertEqual(r[0]['status'],'Findings recorded')
        self.assertIn('2 recorded findings',r[0]['evidence'])
        self.assertEqual(r[3]['status'],'Not verified')
        self.assertIn('Not current',r[5]['status'])
    def test_complete_source_not_release(self):
        data=dict(sharepoint=dict(status='match',source_verified=True),ai=dict(status='done'))
        r=for_report({}, data, dict(expires_at=(datetime.now(timezone.utc)+timedelta(seconds=90)).isoformat()))
        self.assertEqual(r[3]['status'],'Exact source match recorded')
        self.assertEqual(r[5]['status'],'AI review recorded')
        self.assertEqual(r[-1]['status'],'Delivery paused')
    def test_catalog_does_not_mutate_shared_catalog(self):
        for_report({}, {}, {})
        self.assertNotIn('status',catalog()[0])
if __name__=='__main__':unittest.main()
