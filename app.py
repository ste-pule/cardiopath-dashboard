import hmac
import os
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from html import escape
import streamlit as st
from medevio import (Medevio, APIError, STEPS, STATUSES, ENTRY_TYPES, request_id, record_fields,
                     patient_name, load_state, load_entry, build_snapshot, completion)
from workflow import load_details, add_details, attention, summarize, timeline, legend, metric_cards, LABELS, ACTIONS, MESSAGE
from pdf_summary import summary_pdf
from ecg_appendix import page_count, append_source_report
import hashlib

st.set_page_config(page_title='CardioPath Dashboard', page_icon='🫀', layout='wide')
st.markdown('''<style>
.block-container{max-width:1050px;padding-top:2rem;color:#35394b;} h1,h2,h3{letter-spacing:-.025em;}
[data-testid="stMetric"]{border:1px solid #dfe3ec;border-radius:10px;padding:14px;}
[data-testid="stMetricValue"]{color:#424eac;}
[data-testid="stVerticalBlockBorderWrapper"]{border-color:#dfe3ec;border-radius:9px;}
.stButton button[kind="primary"],.stFormSubmitButton button[kind="primary"]{background:#424eac;color:#fff;border-color:#424eac;}
.stButton button[kind="primary"]:hover{background:#343f93;color:white;border-color:#343f93;}
.cp-patient{font-size:17px;font-weight:650;color:#35394b;margin:0 0 3px;}
.cp-diagnosis{font-size:12px;color:#73788b;margin-bottom:8px;}
.cp-next{font-size:14px;font-weight:550;margin-bottom:6px;}
.cp-track{max-width:690px;margin:8px 0 12px;}.cp-mini{max-width:200px;margin:4px 0;}
.cp-appointments{margin:8px 0 10px;font-size:13px;color:#53586c;display:grid;gap:4px}.cp-appointment{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}.cp-appointment-date{font-weight:550;font-variant-numeric:tabular-nums}.cp-appointment.late{color:#AF6262}.cp-track svg,.cp-mini svg{display:block;width:100%;height:auto;}
.cp-legend{display:flex;gap:15px;flex-wrap:wrap;font-size:12px;color:#73788b;margin:10px 0 18px;}.cp-legend span{display:inline-flex;align-items:center;gap:5px}.cp-legend i{width:10px;height:10px;border-radius:50%;display:inline-block}
.cp-kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin:6px 0 18px}.cp-kpi{border:1px solid #dfe3ec;border-radius:10px;padding:14px;background:white}.cp-kpi>div{display:flex;align-items:center;justify-content:space-between;gap:6px;color:#53586c;font-size:13px}.cp-kpi svg{width:22px;height:22px;color:var(--accent);flex-shrink:0}.cp-kpi strong{display:block;color:var(--accent);font-size:30px;font-weight:600;margin-top:8px}.cp-patient{font-size:17px}.cp-diagnosis{font-size:13px}.stRadio label[data-baseweb="radio"]:has(input:checked)>div:first-child{background-color:#424eac;border-color:#424eac}.stCheckbox label[data-baseweb="checkbox"]:has(input:checked)>div:first-child{background-color:#424eac;border-color:#424eac}
@media(max-width:700px){.cp-kpis{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}}
</style>''', unsafe_allow_html=True)

def setting(key, default=''):
    try: return str(st.secrets.get(key, os.environ.get(key, default)))
    except (FileNotFoundError, KeyError): return os.environ.get(key, default)

def today(): return datetime.now(ZoneInfo('Europe/Prague')).date()
def stamp(): return datetime.now(ZoneInfo('Europe/Prague')).strftime('%d. %m. %Y %H:%M')
def optional_date(label, saved, key):
    """Use a nullable calendar; keep old non-ISO values editable if necessary."""
    raw = (saved or '').strip()
    try:
        initial = datetime.strptime(raw, '%Y-%m-%d').date() if raw else None
    except ValueError:
        st.caption('Dříve uložený termín má nestandardní formát. Opravte jej nebo pole vymažte.')
        value = st.text_input(label + ' (RRRR-MM-DD)', raw, key=key+'-legacy').strip()
        try:
            return datetime.strptime(value, '%Y-%m-%d').date().isoformat() if value else ''
        except ValueError:
            return value
    selected = st.date_input(label, value=initial, key=key+'-calendar', format='DD.MM.YYYY',
                             min_value=min(date(1900, 1, 1), initial or today()),
                             max_value=max(date(2100, 12, 31), initial or today()),
                             help='Volitelný termín. Pole můžete nechat prázdné nebo vymazat.')
    return selected.isoformat() if selected else ''

def message_date(value):
    try:
        day = date.fromisoformat(value)
        return f'{day.day}. {day.month}. {day.year}'
    except ValueError:
        return '[termín]'
def make_row(rid, data):
    record, visible = record_fields(data)
    return dict(rid=rid, name=patient_name(data), record=record, visible=visible)
def demo_rows():
    rows={}
    patterns=[(2,2,2,0,0,0),(2,2,2,2,1,0),(2,1,0,0,0,0),(2,2,2,2,2,2),
              (1,0,0,0,0,0),(2,2,1,0,0,0),(2,2,2,1,0,0),(2,2,2,2,1,0),(0,0,0,0,0,0),(2,2,2,2,2,2)]
    for i,(name,pattern) in enumerate(zip(['Adam','Eva','Petr','Anna','Martin','Lucie','Pavel','Tereza','Tomáš','Jana'],patterns)):
        rid=f'DEMO-{i+1:02d}'; s=dict(zip(STEPS,[STATUSES[n] for n in pattern])); due=(today()+timedelta(days=-2 if i==1 else 8)).isoformat() if i in (1,7) else ''
        record=build_snapshot(s,'',due,'','Ukázková data')
        rows[rid]=dict(rid=rid,name=name+' Demo',record=record,visible=False)
    return rows

def refresh(client, ids):
    rows={}; errors=[]
    for rid in ids:
        try: rows[rid]=make_row(rid, client.get_request(rid))
        except APIError as e: errors.append(f'{rid}: {e}')
    st.session_state.live_rows=rows; st.session_state.load_errors=errors
    st.session_state.revision=st.session_state.get('revision',0)+1

st.title('CardioPath Dashboard')
st.caption('Koordinace kardiologické péče, sledování kompletnosti vyšetření a plánování dalších kroků pacienta.')
slug,key,password=(setting(k) for k in ('MEDEVIO_CLINIC_SLUG','MEDEVIO_API_KEY','APP_PASSWORD'))
mode=st.radio('Zdroj dat',['Medevio API','Ukázková data'],index=0,horizontal=True)
live=mode=='Medevio API'
if st.session_state.get('last_mode')!=mode:
    st.session_state.pop('selected',None);st.session_state.last_mode=mode
if live:
    if not (slug and key and password):
        st.warning('Nastavte MEDEVIO_CLINIC_SLUG, MEDEVIO_API_KEY a APP_PASSWORD v serverových Secrets.'); st.stop()
    if not st.session_state.get('authorized'):
        with st.form('access'):
            pw=st.text_input('Přístupové heslo',type='password')
            if st.form_submit_button('Přihlásit',type='primary'):
                if hmac.compare_digest(pw.encode(),password.encode()): st.session_state.authorized=True;st.rerun()
                else: st.error('Nesprávné heslo.')
        st.stop()
    client=Medevio(slug,key)
    with st.sidebar:
        st.caption('Testovací klinika · pouze fiktivní data')
        if st.button('Odhlásit se'): st.session_state.clear();st.rerun()
        with st.form('requests'):
            raw=st.text_area('ID požadavků / odkazy (každý na samostatný řádek)',value=st.session_state.get('raw_ids',setting('MEDEVIO_REQUEST_IDS',setting('MEDEVIO_REQUEST_ID'))))
            submitted=st.form_submit_button('Načíst z Medevio',type='primary')
        if submitted:
            try:
                ids=list(dict.fromkeys(request_id(x) for x in raw.splitlines() if x.strip()))
                if not ids or len(ids)>20: raise ValueError('Zadejte 1 až 20 požadavků.')
                st.session_state.raw_ids=raw;st.session_state.ids=ids
                with st.spinner('Načítám požadavky…'): refresh(client,ids)
                st.session_state.pop('selected',None)
            except ValueError as e: st.error(str(e))
        for e in st.session_state.get('load_errors',[]): st.error(e)
    if 'live_rows' not in st.session_state:
        default=setting('MEDEVIO_REQUEST_IDS',setting('MEDEVIO_REQUEST_ID'))
        if default.strip():
            try:
                ids=list(dict.fromkeys(request_id(x) for x in default.splitlines() if x.strip()))[:20]
                st.session_state.ids=ids;st.session_state.raw_ids=default
                with st.spinner('Načítám požadavky…'): refresh(client,ids)
            except ValueError as e: st.error(str(e))
        else: st.info('V levém panelu zadejte ID testovacích požadavků a načtěte je.');st.stop()
    rows=st.session_state.get('live_rows',{})
    if not rows:
        st.error('Žádný požadavek se nepodařilo načíst. Zkontrolujte hlášení v levém panelu.');st.stop()
    st.caption('Medevio API · načtené požadavky · pouze fiktivní data')
else:
    if 'demo_rows' not in st.session_state: st.session_state.demo_rows=demo_rows()
    rows=st.session_state.demo_rows
    st.caption('Ukázkový režim · 10 fiktivních pacientů · žádné volání API')
if st.session_state.pop('saved_message',False): st.success('Změny uloženy a znovu načteny z Medevio.' if live else 'Změny uloženy v ukázkové relaci.')
selected=st.session_state.get('selected')
if selected not in rows:
    st.subheader('Přehled pacientů')
    summaries={rid:summarize(r['record'],today()) for rid,r in rows.items()}
    st.markdown(metric_cards([len(rows),sum(x['category']=='complete' for x in summaries.values()),sum(x['category']=='waiting' for x in summaries.values()),sum(x['category']=='overdue' for x in summaries.values())]),unsafe_allow_html=True)
    q=st.text_input('Vyhledat pacienta',placeholder='Jméno pacienta')
    filt=st.radio('Zobrazit',['Všechny','Čekají na vyšetření','Po termínu','Kompletní'],horizontal=True)
    map_filter={'Čekají na vyšetření':'waiting','Po termínu':'overdue','Kompletní':'complete'}
    for rid,row in sorted(rows.items(),key=lambda kv: (0 if summaries[kv[0]]['category']=='overdue' else 1 if summaries[kv[0]]['category']=='waiting' else 2,kv[1]['name'])):
        x=summaries[rid]
        if q.casefold() not in row['name'].casefold() or (filt!='Všechny' and x['category']!=map_filter[filt]):continue
        with st.container(border=True):
            l,r=st.columns([5,2],vertical_alignment='center')
            with l:
                appointment_html = ''
                if x['appointments']:
                    parts=[]
                    for appointment in x['appointments']:
                        late=appointment['overdue']
                        parts.append(f'<div class="cp-appointment{" late" if late else ""}"><span>{escape(appointment["label"])}</span><span class="cp-appointment-date">{escape(appointment["date"])}{" · Po termínu" if late else ""}</span></div>')
                    appointment_html='<div class="cp-appointments">'+''.join(parts)+'</div>'
                st.markdown(f'<div class="cp-patient">{escape(row["name"])}</div><div class="cp-diagnosis">Komorové extrasystoly (PVC)</div><div class="cp-next" style="color:{x["color"]}">{escape(x["attention"])}</div>{appointment_html}{timeline(x["state"],mini=True)}<div class="cp-diagnosis">{x["done"]}/{x["total"]} kroků</div>',unsafe_allow_html=True)
            with r:
                st.caption(x['label'])
                if st.button('Detail pacienta →',key='open-'+rid,type='primary'): st.session_state.selected=rid;st.rerun()
    st.markdown(legend(),unsafe_allow_html=True)
    st.stop()

row=rows[selected]; record=row['record']; state,next_step,due,note=load_state(record);entry,report=load_entry(record);details=load_details(record)
rev=f'{mode}-{selected}-{st.session_state.get("revision",0)}'
if st.button('← Přehled pacientů'):
    st.session_state.pop('selected',None);st.rerun()
st.subheader(row['name']);st.caption('Komorové extrasystoly (PVC)')
overview=st.container(); updated={}; new_details={}; new_entry=entry;new_report=report
source_pdf=None
source_identity=(mode, selected)
for i,step in enumerate(STEPS):
    with st.expander(f'{i+1}. {LABELS[i]} · {state[step]}',expanded=i==0):
        if i==0:
            new_entry=st.radio('Zdroj vstupních podkladů',ENTRY_TYPES,index=ENTRY_TYPES.index(entry),key=rev+'entry',horizontal=True)
            if new_entry==ENTRY_TYPES[1]:
                uploaded=st.file_uploader('Nahrát Kardi AI PDF report',type=['pdf'],key=rev+'pdf')
                st.caption('Pouze fiktivní PDF do 10 MB. Přílohu lze uložit samostatným tlačítkem; uložení checklistu eviduje název.')
                if uploaded is not None:
                    uploaded_bytes=uploaded.getvalue()
                    try:
                        page_count(uploaded_bytes)
                    except ValueError as exc:
                        st.error(str(exc))
                        if st.session_state.get('ecg_source',(None,))[0]==source_identity:
                            st.session_state.pop('ecg_source',None)
                    else:
                        new_report=uploaded.name.replace('\n',' ').replace('\r',' ')[:200]
                        st.session_state.ecg_source=(source_identity,new_report,uploaded_bytes)
                        if live:
                            fingerprint=selected+':'+hashlib.sha256(uploaded_bytes).hexdigest()
                            attached=st.session_state.setdefault('attached_pdfs',[])
                            if fingerprint in attached: st.success('Příloha již byla uložena do Medevio v této relaci.')
                            else:
                                confirm=st.checkbox('Potvrzuji uložení fiktivní PDF přílohy do interního požadavku.',key=rev+'attach-confirm')
                                if st.button('Uložit PDF jako přílohu do Medevio',disabled=not confirm,key=rev+'attach'):
                                    try:
                                        client.attach_pdf(selected,uploaded_bytes,'CardioPath – Kardi AI: '+new_report)
                                        attached.append(fingerprint);st.success('Medevio přijalo PDF přílohu. Ověřte ji v sekci Přílohy.')
                                    except APIError as e:st.error(str(e));st.info('Před opakováním zkontrolujte přílohy přímo v Medevio.')
                if new_report:st.caption('Kardi AI – evidovaný soubor: '+new_report)
                if st.checkbox('Odebrat evidenci PDF',key=rev+'remove'):
                    new_report=''
                    if st.session_state.get('ecg_source', (None,))[0] == source_identity:
                        st.session_state.pop('ecg_source',None)
                cached=st.session_state.get('ecg_source')
                if new_report and cached and cached[0]==source_identity and cached[1]==new_report:
                    source_pdf=cached[2]
                    st.success('Celý původní Kardi AI report bude připojen na konec souhrnu péče.')
                    st.download_button('Stáhnout původní report',source_pdf,file_name=new_report,mime='application/pdf',key=rev+'source-preview')
                elif new_report:
                    st.caption('Soubor je evidován, ale není načten. Pro připojení k souhrnu jej znovu nahrajte. Příloha se automaticky nestahuje z Medevio.')
            else:
                new_report=''
                if st.session_state.get('ecg_source',(None,))[0]==source_identity:
                    st.session_state.pop('ecg_source',None)
        d0=details.get(step,{})
        updated[step]=st.selectbox('Stav',STATUSES,index=STATUSES.index(state[step]),key=f'{rev}s{i}')
        dt=optional_date('Termín (volitelně)',d0.get('date',''),key=f'{rev}d{i}')
        n=st.text_input('Poznámka pro tým',value=d0.get('note',''),key=f'{rev}n{i}',max_chars=300)
        new_details[step]={'date':dt.strip(),'note':n.strip()}
        if i<5 and not (i==0 and new_entry==ENTRY_TYPES[1]):
            st.caption(ACTIONS[i]+' · termín se eviduje, rezervace se nevytváří automaticky.')
            st.text_area('Návrh zprávy pacientovi (zkopírujte do Medevio)',value=MESSAGE[i].format(date=message_date(dt)),key=f'{rev}msg{i}-{dt}',height=92)
        if live:
            st.link_button('Otevřít požadavek v Medevio',f'https://my.medevio.dev/{slug}/klinika/pacienti?pozadavek={selected}')
st.markdown('#### Další plán péče')
new_next=st.text_input('Další krok stanovený lékařem',next_step,key=rev+'next',max_chars=250)
new_due=optional_date('Termín následné kontroly (volitelně)',due,key=rev+'due')
st.caption('Samostatný termín dlouhodobého sledování po aktuálním vyšetření. Po absolvování jej aktualizujte nebo vymažte.')
new_note=st.text_area('Souhrnná poznámka',note,key=rev+'note',max_chars=500)
new_note=' '.join(new_note.splitlines()).strip()
with overview:
    done,total=completion(updated); text,category,color=attention(updated,new_due,new_next,today(),new_details)
    a,b,c=st.columns(3);a.caption('Vyžaduje pozornost');a.markdown(f'<span style="color:{color};font-weight:600">{escape(text)}</span>',unsafe_allow_html=True);b.caption('Kontrolní vyšetření (krok 5)');b.write(message_date(new_details[STEPS[4]]['date']) if new_details[STEPS[4]]['date'] else '—');c.caption('Následná kontrola');c.write(message_date(new_due) if new_due else '—')
    st.markdown(f'#### Kompletace péče · {done}/{total}');st.markdown(timeline(updated),unsafe_allow_html=True)
    st.markdown(legend(),unsafe_allow_html=True)
valid=True
for value in [new_due]+[x['date'] for x in new_details.values()]:
    if value.strip():
        try:date.fromisoformat(value.strip())
        except ValueError:valid=False
if not valid:st.error('Termíny zadejte ve formátu RRRR-MM-DD.')
st.caption('Organizační šablona, nikoliv léčebné doporučení. Vhodnost vyšetření a další postup určuje lékař.')
consent=True
if live and row['visible']:
    st.warning('Záznam je viditelný pacientovi; zápis tuto viditelnost zachová.')
    consent=st.checkbox('Potvrzuji, že údaje mohou být viditelné pacientovi.',key=rev+'consent')
if st.button('Uložit do Medevio' if live else 'Uložit ukázku',type='primary',disabled=not (valid and consent)):
    snapshot=add_details(build_snapshot(updated,new_next,new_due,new_note,stamp(),new_entry,new_report),new_details)
    combined=record+snapshot
    try:
        if live:
            client.save_record(selected,record,combined,row['visible'])
            fresh=make_row(selected,client.get_request(selected));rows[selected]=fresh
            if load_state(fresh['record'])!=(updated,new_next.strip(),new_due.strip(),new_note.strip()) or load_details(fresh['record'])!=new_details or load_entry(fresh['record'])!=(new_entry,new_report):
                st.warning('Zápis API přijalo, ale zpětné ověření se neshoduje. Zkontrolujte Medevio před opakováním.');st.stop()
        else:rows[selected]={**row,'record':combined}
        st.session_state.revision=st.session_state.get('revision',0)+1;st.session_state.saved_message=True;st.rerun()
    except APIError as e:st.error(str(e));st.info('Po chybě zápisu načtěte záznam znovu, než zápis zopakujete.')

if valid:
    try:
        pdf=summary_pdf(row['name'],updated,new_details,new_next,new_due,new_note,new_entry,new_report,stamp())
        if source_pdf:
            try:
                pdf=append_source_report(pdf,source_pdf)
                st.download_button('Stáhnout CardioPath Report včetně Kardi AI (PDF)',pdf,file_name='CardioPath-Report-Kardi-AI.pdf',mime='application/pdf',key=rev+'summary-combined')
            except ValueError as exc:
                st.warning('Kardi AI report se nepodařilo připojit: '+str(exc))
                st.download_button('Stáhnout pouze souhrn péče (PDF)',pdf,file_name='CardioPath-Report.pdf',mime='application/pdf',key=rev+'summary-fallback')
        else:
            if new_report: st.caption('Export neobsahuje původní Kardi AI PDF. Nahrajte jej pro úplný souhrn.')
            st.download_button('Stáhnout souhrn péče (PDF)',pdf,file_name='CardioPath-Report.pdf',mime='application/pdf',key=rev+'summary')
        st.caption('PDF vychází z aktuálních hodnot formuláře, i pokud ještě nejsou uloženy.')
    except (OSError,ValueError):
        st.error('PDF nelze vytvořit. Zkontrolujte instalaci fontů DejaVu Sans.')
