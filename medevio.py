"""Small server-side adapter for the documented Medevio API."""
import re
from urllib.parse import quote, urlsplit
from html import escape
from bs4 import BeautifulSoup
import requests

BASE = 'https://api.medevio.dev/external/v1/clinics'
STEPS = ('Vstupní podnět', 'EKG / Holter', 'Krevní testy', 'Echokardiografie', 'Kontrolní konzultace', 'Plán další péče')
ENTRY_TYPES = ('Vstupní konzultace', 'Kardi AI – PDF report')
STATUSES = ('Nezahájeno', 'Naplánováno', 'Dokončeno', 'Není indikováno')
MARKER = 'CardioPath – kontrolní seznam (v1)'
END = 'CardioPath – konec záznamu'

class APIError(Exception):
    pass

def request_id(value):
    value = value.strip()
    if not value:
        raise ValueError('Zadejte ID požadavku nebo odkaz na jeho detail.')
    # Prefer a UUID in a request-specific path or the final UUID in a copied URL.
    if value.startswith(('https://', 'http://')):
        path = urlsplit(value).path
        match = re.search(r'(?:patientRequests|patient-requests|requests)/([a-zA-Z0-9_-]+)', path, re.I)
        if match:
            return match.group(1)
        matches = re.findall(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', value, re.I)
        if matches:
            return matches[-1]
        raise ValueError('V odkazu se nepodařilo najít ID. Zadejte samotné ID požadavku.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', value):
        raise ValueError('Neplatný formát ID.')
    return value

class Medevio:
    def __init__(self, slug, key):
        self.base = BASE + '/' + quote(slug.strip(), safe='')
        self.headers = {'Authorization': 'Bearer ' + key, 'Accept': 'application/json'}

    def call(self, method, path, body=None):
        try:
            response = requests.request(method, self.base + path, headers=self.headers,
                                        json=body, timeout=15, allow_redirects=False)
        except requests.RequestException:
            raise APIError('Medevio není dostupné. Zkuste to znovu.') from None
        if not response.ok or response.is_redirect:
            hints = {400:'Zkontrolujte formát údajů.', 401:'Zkontrolujte API klíč.',
                     403:'Zkontrolujte oprávnění klíče a kliniku.', 404:'Zkontrolujte slug kliniky a ID požadavku.',
                     429:'Příliš mnoho volání, zkuste později.'}
            raise APIError(f'Medevio HTTP {response.status_code}. {hints.get(response.status_code, "Zkontrolujte API.")}')
        if not response.content:
            return None
        try:
            result = response.json()
        except ValueError:
            raise APIError('API nevrátilo JSON.') from None
        return result.get('data', result) if isinstance(result, dict) else result

    def get_request(self, rid):
        data = self.call('GET', '/patientRequests/' + quote(rid, safe=''))
        if not isinstance(data, dict):
            raise APIError('Neočekávaný formát detailu požadavku.')
        return data

    def attach_pdf(self, rid, content, description):
        if not content.startswith(b'%PDF-') or len(content)>10*1024*1024:
            raise APIError('Vyberte platný PDF soubor do 10 MB.')
        path='/patientRequests/'+quote(rid,safe='')+'/attachments'
        link=self.call('POST',path+'/upload-link',{'contentType':'application/pdf'})
        if not isinstance(link,dict) or not isinstance(link.get('url'),str) or not link.get('fileHash'):
            raise APIError('API nevrátilo platný odkaz pro nahrání přílohy.')
        parsed=urlsplit(link['url'])
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
            raise APIError('Neplatný HTTPS odkaz pro nahrání přílohy.')
        try:
            # Presigned storage URL: never forward the Medevio Authorization header.
            res=requests.put(link['url'],data=content,headers={'Content-Type':'application/pdf'},timeout=30,allow_redirects=False)
        except requests.RequestException:
            raise APIError('Nahrání PDF se nezdařilo.') from None
        if not res.ok or res.is_redirect:
            raise APIError('Úložiště odmítlo PDF (HTTP '+str(res.status_code)+').')
        return self.call('POST',path,{'fileHash':link['fileHash'],'contentType':'application/pdf','description':description[:250],'visibleToPatient':False})

    def save_record(self, rid, old, updated, visible):
        # A PUT replaces the whole record: protect against a stale edit.
        current = self.get_request(rid)
        text, current_visible = record_fields(current)
        if text != old or current_visible != visible:
            raise APIError('Záznam se mezitím změnil. Načtěte požadavek znovu.')
        self.call('PUT', '/patientRequests/' + quote(rid, safe='') + '/clinic-medical-record',
                  {'text': updated, 'visibleToPatient': visible})


def record_fields(data):
    text = data.get('clinicMedicalRecord')
    visible = data.get('clinicMedicalRecordVisibleToPatient')
    if text is not None and not isinstance(text, str):
        raise APIError('Nepodporovaný formát zdravotního záznamu. Zápis je zablokován.')
    if not isinstance(visible, bool):
        raise APIError('API nevrátilo viditelnost zdravotního záznamu. Zápis je zablokován.')
    return text or '', visible


def patient_name(data):
    p = data.get('patient') or data.get('patientRecord') or {}
    if isinstance(p, dict):
        p = p.get('patient') or p
        if isinstance(p, dict):
            first = p.get('firstName') or p.get('name') or ''
            last = p.get('lastName') or p.get('surname') or ''
            return ' '.join(str(x) for x in (first, last) if x).strip() or str(p.get('fullName') or 'Pacient z Medevio')
    return 'Pacient z Medevio'


def load_state(record):
    text = BeautifulSoup(record or '', 'html.parser').get_text('\n', strip=True)
    state = {step: STATUSES[0] for step in STEPS}
    next_step, due, note = '', '', ''
    if MARKER not in text:
        return state, next_step, due, note
    section = text.rsplit(MARKER, 1)[-1].split(END, 1)[0]
    for step in STEPS:
        match = re.search(re.escape(step) + r':[ \t]*([^\n]+)', section)
        if not match and step == STEPS[0]:
            match = re.search(r'Vstupní konzultace:[ \t]*([^\n]+)', section)
        if match and match.group(1).strip() in STATUSES:
            state[step] = match.group(1).strip()
    for label in ('Další krok', 'Termín kontroly', 'Poznámka týmu'):
        match = re.search(r'^(?:Termín následné kontroly|Termín kontroly):[ \t]*([^\n]+)', section, re.M) if label == 'Termín kontroly' else re.search(re.escape(label) + r':[ \t]*([^\n]+)', section)
        value = match.group(1).strip() if match else ''
        if value == '—': value = ''
        if label == 'Další krok': next_step = value
        elif label == 'Termín kontroly': due = value
        else: note = value
    return state, next_step, due, note


def load_entry(record):
    text = BeautifulSoup(record or '', 'html.parser').get_text('\n', strip=True)
    if MARKER not in text:
        return ENTRY_TYPES[0], ''
    section = text.rsplit(MARKER, 1)[-1].split(END, 1)[0]
    kind = re.search(r'^Typ vstupu:[ \t]*([^\n]+)', section, re.M)
    report = re.search(r'^Název PDF \(pouze evidence\):[ \t]*([^\n]+)', section, re.M)
    entry = kind.group(1).strip() if kind else ENTRY_TYPES[0]
    name = report.group(1).strip() if report else ''
    return (entry if entry in ENTRY_TYPES else ENTRY_TYPES[0], name if name != '—' else '')

def build_snapshot(state, next_step, due, note, timestamp, entry_type=ENTRY_TYPES[0], report_name=''):
    def line(label, val):
        return '<p>' + escape(label) + ': ' + escape(str(val or '—').replace('\n', ' ')) + '</p>'
    return ('<p><strong>' + MARKER + '</strong></p>' + line('Aktualizováno', timestamp)
            + line('Typ vstupu', entry_type)
            + line('Název PDF (pouze evidence)', report_name)
            + ''.join(line(step, state[step]) for step in STEPS)
            + line('Další krok', next_step) + line('Termín následné kontroly', due)
            + line('Poznámka týmu', note) + '<p>' + END + '</p>')


def completion(state):
    applicable = [s for s in state.values() if s != 'Není indikováno']
    done = sum(s == 'Dokončeno' for s in applicable)
    return done, len(applicable)
