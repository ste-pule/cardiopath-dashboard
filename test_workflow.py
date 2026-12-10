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

    def test_generic_complete_label(self):
        state=dict.fromkeys(STEPS,'Není indikováno');state[STEPS[0]]='Dokončeno'
        record=build_snapshot(state,'Kontrolní vyšetření za rok.','','','now')
        self.assertEqual(summarize(record,date(2026,12,10))['attention'],'Plán další péče stanoven')
        self.assertEqual(load_state(record)[1],'Kontrolní vyšetření za rok.')
    def test_generic_waiting_labels(self):
        for i,step in enumerate(STEPS):
            for status in ('Nezahájeno','Naplánováno'):
                with self.subTest(step=step,status=status):
                    state=dict.fromkeys(STEPS,'Dokončeno');state[step]=status
                    self.assertEqual(attention(state,'','Individuální plán',date(2026,12,10))[0], 'Čeká na dokončení: '+LABELS[i])
    def test_overdue_label_ignores_free_text(self):
        state=dict.fromkeys(STEPS,'Dokončeno');state[STEPS[4]]='Naplánováno'
        self.assertEqual(attention(state,'2026-12-01','Individuální plán',date(2026,12,10))[0], 'Následná kontrola po termínu – 1. 12. 2026')

    def test_followup_independent_of_completed_control(self):
        state=dict.fromkeys(STEPS,'Dokončeno'); today=date(2026,12,10)
        details={STEPS[4]:{'date':'2026-12-01'}}
        self.assertEqual(attention(state,'2026-12-08','',today,details)[0],'Následná kontrola po termínu – 8. 12. 2026')
        self.assertEqual(attention(state,'2027-01-01','',today,details)[1],'complete')
        self.assertEqual(attention(state,'','',today,details)[1],'complete')
    def test_followup_roundtrip_and_legacy(self):
        state=dict.fromkeys(STEPS,'Dokončeno')
        record=build_snapshot(state,'','2027-01-01','','now')
        self.assertIn('Termín následné kontroly',record)
        self.assertEqual(load_state(record)[2],'2027-01-01')
        self.assertEqual(load_state(record.replace('Termín následné kontroly','Termín kontroly'))[2],'2027-01-01')

    def test_pending_appointments(self):
        state=dict.fromkeys(STEPS,'Nezahájeno')
        state[STEPS[0]]='Dokončeno'; state[STEPS[1]]='Naplánováno'; state[STEPS[2]]='Naplánováno'; state[STEPS[3]]='Není indikováno'
        details={s:{'date':'','note':''} for s in STEPS}
        details[STEPS[0]]['date']='2026-12-01'; details[STEPS[1]]['date']='2026-12-08'; details[STEPS[3]]['date']='2026-12-02'; details[STEPS[4]]['date']='2027-01-15'
        rec=add_details(build_snapshot(state,'','2027-12-01','','now'),details)
        items=summarize(rec,date(2026,12,10))['appointments']
        self.assertEqual([x['label'] for x in items],['Holter / EKG','Kontrolní vyšetření','Následná kontrola','Krevní testy'])
        self.assertTrue(items[0]['overdue']); self.assertFalse(items[1]['overdue'])
        self.assertEqual(items[1]['date'],'15. 1. 2027'); self.assertEqual(items[-1]['date'],'Termín zatím neurčen')

    def test_pending_followup_after_complete(self):
        state=dict.fromkeys(STEPS,'Dokončeno')
        items=pending_appointments(state,'2027-01-01',{},date(2026,12,10))
        self.assertEqual(len(items),1); self.assertEqual(items[0]['label'],'Následná kontrola')
