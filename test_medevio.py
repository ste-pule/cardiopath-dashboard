import unittest
from unittest.mock import patch
from medevio import *

class Tests(unittest.TestCase):
    def test_roundtrip(self):
        s = dict(zip(STEPS, [STATUSES[i % 4] for i in range(len(STEPS))]))
        old = '<p>Original <strong>note</strong></p>'
        new = old + build_snapshot(s, 'Echo < & >', '15.1.', 'test', 'now')
        self.assertTrue(new.startswith(old))
        self.assertEqual(load_state(new), (s, 'Echo < & >', '15.1.', 'test'))
        self.assertEqual(completion(s), (1, 5))
    def test_entry_report(self):
        s = dict.fromkeys(STEPS, STATUSES[0])
        r = build_snapshot(s, '', '', '', 'now', ENTRY_TYPES[1], 'demo & test.pdf')
        self.assertEqual(load_entry(r), (ENTRY_TYPES[1], 'demo & test.pdf'))
        self.assertEqual(load_state(r), (s, '', '', ''))
    def test_legacy(self):
        record = '<p>'+MARKER+'</p><p>Vstupní konzultace: Dokončeno</p><p>EKG / Holter: Dokončeno</p><p>'+END+'</p>'
        s, *_ = load_state(record)
        self.assertEqual(s[STEPS[0]], 'Dokončeno')
        self.assertEqual(s['Krevní testy'], 'Nezahájeno')
        self.assertEqual(load_entry(record), (ENTRY_TYPES[0], ''))
    def test_latest(self):
        s = {x: STATUSES[0] for x in STEPS}
        a = build_snapshot(s, 'first', '', '', 'now')
        s[STEPS[0]] = 'Dokončeno'
        self.assertEqual(load_state(a + build_snapshot(s, 'second', '', '', 'now')),(s,'second','',''))
    def test_id(self):
        self.assertEqual(request_id('https://my.medevio.dev/requests/abc-123'), 'abc-123')
        with self.assertRaises(ValueError): request_id('../test')
    def test_visibility(self):
        with self.assertRaises(APIError): record_fields({'clinicMedicalRecord':'text'})
    def test_write_guard(self):
        api=Medevio('test','secret')
        with patch.object(api,'get_request',return_value={'clinicMedicalRecord':'changed','clinicMedicalRecordVisibleToPatient':False}):
            with patch.object(api,'call') as call:
                with self.assertRaises(APIError): api.save_record('abc','old','new',False)
                call.assert_not_called()
    def test_write_payload(self):
        api=Medevio('test','secret')
        with patch.object(api,'get_request',return_value={'clinicMedicalRecord':'old','clinicMedicalRecordVisibleToPatient':True}):
            with patch.object(api,'call') as call:
                api.save_record('abc','old','oldnew',True)
                call.assert_called_once_with('PUT','/patientRequests/abc/clinic-medical-record',{'text':'oldnew','visibleToPatient':True})
if __name__ == '__main__': unittest.main()
