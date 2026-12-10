import unittest
from unittest.mock import patch, Mock
from datetime import date
from medevio import Medevio, STEPS, STATUSES, build_snapshot, load_state
from workflow import load_details, add_details, summarize
from pdf_summary import summary_pdf

class UpgradeTests(unittest.TestCase):
    def test_old_details(self):
        old='<p>CardioPath – kontrolní seznam (v1)</p><p>CP0 termín: 2027-01-01</p><p>CP2 poznámka: Odběry</p><p>CardioPath – konec záznamu</p>'
        self.assertEqual(load_details(old)[STEPS[0]]['date'],'2027-01-01')
        self.assertEqual(load_details(old)[STEPS[2]]['note'],'Odběry')
    def test_new_details_and_control_due(self):
        state=dict.fromkeys(STEPS,STATUSES[0]);details={s:{'date':'','note':''} for s in STEPS};details[STEPS[4]]['date']='2026-12-08'
        record=add_details(build_snapshot(state,'','','','now'),details)
        self.assertNotIn('CP0',record);self.assertEqual(load_details(record),details)
        self.assertEqual(summarize(record,date(2026,12,10))['category'],'overdue')
    @patch('medevio.requests.put')
    def test_attachment_flow(self,put):
        client=Medevio('test','secret');client.call=Mock(side_effect=[{'url':'https://storage.example/upload','fileHash':'hash'},{'id':'attachment'}]);put.return_value=Mock(ok=True,is_redirect=False)
        self.assertEqual(client.attach_pdf('rid',b'%PDF-test','Test'),{'id':'attachment'})
        self.assertEqual(put.call_args.kwargs['headers'],{'Content-Type':'application/pdf'})
        self.assertEqual(client.call.call_args.args[2]['visibleToPatient'],False)
    def test_pdf(self):
        state=dict.fromkeys(STEPS,STATUSES[0]);details={s:{'date':'','note':''} for s in STEPS}
        self.assertTrue(summary_pdf('Fiktivní pacient',state,details,'','','','Vstupní konzultace','','now').startswith(b'%PDF-'))
