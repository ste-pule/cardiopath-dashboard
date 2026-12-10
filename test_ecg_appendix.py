import unittest
from io import BytesIO
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from ecg_appendix import append_ecg_pages, append_source_report, page_count


def sample(labels):
    buf=BytesIO(); c=canvas.Canvas(buf,pagesize=(400,200))
    for i,label in enumerate(labels):
        c.drawString(20,100,label);c.line(20,80,350,80);c.showPage()
    c.save();return buf.getvalue()


class ECGTests(unittest.TestCase):
    def test_selected_original_pages(self):
        source=sample(['cover','ECG synthetic page 2','ECG synthetic page 3'])
        summary=sample(['summary'])
        self.assertEqual(page_count(source),3)
        result=PdfReader(BytesIO(append_ecg_pages(summary,source,[3,2,2])))
        self.assertEqual(len(result.pages),3)
        self.assertIn('summary',result.pages[0].extract_text())
        self.assertIn('ECG synthetic page 2',result.pages[1].extract_text())
        self.assertIn('ECG synthetic page 3',result.pages[2].extract_text())
        self.assertEqual(result.pages[1].mediabox,PdfReader(BytesIO(source)).pages[1].mediabox)
    def test_invalid_selection(self):
        source=sample(['test'])
        for pages in ([],[0],[2]):
            with self.assertRaises(ValueError):append_ecg_pages(source,source,pages)
    def test_invalid_pdf(self):
        with self.assertRaises(ValueError):page_count(b'%PDF-invalid')

    def test_entire_report_appended(self):
        source=sample(['cover','ECG synthetic page 2','ECG synthetic page 3'])
        summary=sample(['summary'])
        result=PdfReader(BytesIO(append_source_report(summary,source)))
        self.assertEqual(len(result.pages),4)
        for i,page in enumerate(PdfReader(BytesIO(source)).pages):
            self.assertEqual(result.pages[i+1].extract_text(),page.extract_text())
            self.assertEqual(result.pages[i+1].mediabox,page.mediabox)
            self.assertEqual(result.pages[i+1].get_contents().get_data(),page.get_contents().get_data())
