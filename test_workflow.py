import unittest
from datetime import date
from medevio import *
from workflow import *
class WorkflowTests(unittest.TestCase):
    def test_details(self):
        state=dict.fromkeys(STEPS,'Nezahájeno');details={s:{'date':'','note':''} for s in STEPS};details[STEPS[0]]={'date':'2027-01-01','note':'a & b'}
        self.assertEqual(load_details(add_details(build_snapshot(state,'','','','now'),details)),details)
    def test_overdue(self):
        self.assertEqual(attention(dict.fromkeys(STEPS,'Nezahájeno'),'2026-12-08','',date(2026,12,10))[1],'overdue')
    def test_track(self):
        self.assertEqual(timeline(dict.fromkeys(STEPS,'Dokončeno')).count('<circle '),6)
    def test_screenshot_url(self):
        self.assertEqual(request_id('https://my.medevio.dev/test/klinika/pacienti?pozadavek=12345678-1234-1234-1234-123456789012'),'12345678-1234-1234-1234-123456789012')
