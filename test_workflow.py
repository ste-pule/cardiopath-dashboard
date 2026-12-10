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

    def test_all_steps_overdue(self):
        today=date(2026,12,10)
        for step in STEPS:
            with self.subTest(step=step):
                state=dict.fromkeys(STEPS,'Nezahájeno');state[step]='Naplánováno'
                details={s:{'date':'','note':''} for s in STEPS};details[step]['date']='2026-12-01'
                record=add_details(build_snapshot(state,'','','','now'),details)
                self.assertEqual(summarize(record,today)['category'],'overdue')
    def test_completed_and_not_indicated_ignored(self):
        today=date(2026,12,10)
        for status in ('Dokončeno','Není indikováno'):
            state=dict.fromkeys(STEPS,'Nezahájeno');state[STEPS[1]]=status
            self.assertEqual(attention(state,'','',today,{STEPS[1]:{'date':'2026-12-01'}})[1],'waiting')
    def test_control_date_takes_precedence(self):
        state=dict.fromkeys(STEPS,'Nezahájeno');today=date(2026,12,10)
        self.assertEqual(attention(state,'2027-01-15','',today,{STEPS[4]:{'date':'2026-12-01'}})[1],'overdue')
    def test_today_not_overdue(self):
        state=dict.fromkeys(STEPS,'Nezahájeno');today=date(2026,12,10)
        self.assertEqual(attention(state,'','',today,{STEPS[2]:{'date':'2026-12-10'}})[1],'waiting')
    def test_multiple_oldest_first(self):
        state=dict.fromkeys(STEPS,'Naplánováno');today=date(2026,12,10)
        details={STEPS[1]:{'date':'2026-12-08'},STEPS[3]:{'date':'2026-12-01'}}
        text,category,_=attention(state,'','',today,details)
        self.assertEqual(category,'overdue');self.assertIn('Echokardiografie',text);self.assertIn('+1',text)
