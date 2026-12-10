"""Append original source PDF pages without cropping or resizing their ECG content."""
from io import BytesIO
from pypdf import PdfReader, PdfWriter

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100


def read_source(data):
    if not data or len(data) > MAX_BYTES or not data.startswith(b'%PDF-'):
        raise ValueError('Vyberte PDF soubor do 10 MB.')
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError('PDF chráněné heslem není podporováno.')
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise ValueError('PDF musí obsahovat 1 až 100 stran.')
        return reader
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('PDF nelze načíst.') from exc


def page_count(data):
    return len(read_source(data).pages)


def append_ecg_pages(summary, source, pages):
    reader = read_source(source)
    pages = sorted(set(pages))
    if not pages or any(not isinstance(n, int) or not 1 <= n <= len(reader.pages) for n in pages):
        raise ValueError('Vyberte platné strany EKG.')
    try:
        writer = PdfWriter()
        for page in PdfReader(BytesIO(summary)).pages:
            writer.add_page(page)
        for number in pages:
            # Keep original page size, vector paths and text; omit interactive actions and annotations.
            writer.add_page(reader.pages[number - 1], excluded_keys=['/AA', '/Annots'])
        writer.add_metadata({'/Title': 'CardioPath Report – Kardi AI'})
        result = BytesIO()
        writer.write(result)
        return result.getvalue()
    except Exception as exc:
        raise ValueError('Vybrané stránky nelze připojit k souhrnu.') from exc


def append_source_report(summary, source):
    """Append all original pages in order, preserving page geometry."""
    return append_ecg_pages(summary, source, range(1, page_count(source)+1))
