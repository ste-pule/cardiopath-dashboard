import hmac
import os
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from html import escape
import streamlit as st
from medevio import (Medevio, APIError, STEPS, STATUSES, ENTRY_TYPES, request_id, record_fields,
                     patient_name, load_state, load_entry, build_snapshot, completion)
from workflow import load_details, add_details, attention, summarize, timeline, LABELS, ACTIONS, MESSAGE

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
.cp-track svg,.cp-mini svg{display:block;width:100%;height:auto;}
.cp-legend{font-size:12px;color:#73788b;margin:10px 0 18px;}
</style>''', unsafe_allow_html=True)

def setting(key, default=''):
    try: return str(st.secrets.get(key, os.environ.get(key, default)))
    except (FileNotFoundError, KeyError): return os.environ.get(key, default)

def today(): return datetime.now(ZoneInfo('Europe/Prague')).date()
def stamp(): return datetime.now(ZoneInfo('Europe/Prague')).strftime('%d. %m. %Y %H:%M')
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
mode=st.radio('Zdroj dat',['Ukázková data','Medevio API'],horizontal=True)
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
    a,b,c,d=st.columns(4)
    a.metric('Pacienti v péči',len(rows));b.metric('Kompletní péče',sum(x['category']=='complete' for x in summaries.values()));c.metric('Čekají na vyšetření',sum(x['category']=='waiting' for x in summaries.values()));d.metric('Kontroly po termínu',sum(x['category']=='overdue' for x in summaries.values()))
    q=st.text_input('Vyhledat pacienta',placeholder='Jméno pacienta')
    filt=st.radio('Zobrazit',['Všechny','Čekají na vyšetření','Po termínu','Kompletní'],horizontal=True)
    map_filter={'Čekají na vyšetření':'waiting','Po termínu':'overdue','Kompletní':'complete'}
    for rid,row in sorted(rows.items(),key=lambda kv: (0 if summaries[kv[0]]['category']=='overdue' else 1 if summaries[kv[0]]['category']=='waiting' else 2,kv[1]['name'])):
        x=summaries[rid]
        if q.casefold() not in row['name'].casefold() or (filt!='Všechny' and x['category']!=map_filter[filt]):continue
        with st.container(border=True):
            l,r=st.columns([5,2],vertical_alignment='center')
            with l:
                st.markdown(f'<div class="cp-patient">{escape(row["name"])}</div><div class="cp-diagnosis">Komorové extrasystoly (PVC) · šablona</div><div class="cp-next" style="color:{x["color"]}">{escape(x["attention"])}</div>{timeline(x["state"],mini=True)}<div class="cp-diagnosis">{x["done"]}/{x["total"]} kroků</div>',unsafe_allow_html=True)
            with r:
                st.caption(x['label'])
                if st.button('Detail pacienta →',key='open-'+rid): st.session_state.selected=rid;st.rerun()
    st.caption('● Dokončeno · ◉ Naplánováno · ○ Nezahájeno · − Není indikováno')
    st.stop()

row=rows[selected]; record=row['record']; state,next_step,due,note=load_state(record);entry,report=load_entry(record);details=load_details(record)
rev=f'{mode}-{selected}-{st.session_state.get("revision",0)}'
if st.button('← Přehled pacientů'):
    st.session_state.pop('selected',None);st.rerun()
st.subheader(row['name']);st.caption('Komorové extrasystoly (PVC) · šablona péče')
overview=st.container(); updated={}; new_details={}; new_entry=entry;new_report=report
for i,step in enumerate(STEPS):
    with st.expander(f'{i+1}. {LABELS[i]} · {state[step]}',expanded=i==0):
        if i==0:
            new_entry=st.radio('Zdroj vstupních podkladů',ENTRY_TYPES,index=ENTRY_TYPES.index(entry),key=rev+'entry',horizontal=True)
            if new_entry==ENTRY_TYPES[1]:
                uploaded=st.file_uploader('Nahrát Kardi AI PDF report',type=['pdf'],key=rev+'pdf')
                st.caption('PDF zůstává v této relaci; do Medevio se uloží pouze název souboru.')
                if uploaded is not None:
                    if uploaded.size<=10*1024*1024 and uploaded.getvalue().startswith(b'%PDF-'):
                        new_report=uploaded.name.replace('\n',' ').replace('\r',' ')[:200]
                        st.download_button('Stáhnout načtený report',uploaded.getvalue(),new_report,mime='application/pdf',key=rev+'pdfdownload')
                    else:st.error('Vyberte platné PDF do 10 MB.')
                if new_report:st.caption('Evidovaný report: '+new_report)
                if st.checkbox('Odebrat evidenci PDF',key=rev+'remove'):new_report=''
            else:new_report=''
        d0=details.get(step,{})
        updated[step]=st.selectbox('Stav',STATUSES,index=STATUSES.index(state[step]),key=f'{rev}s{i}')
        dt=st.text_input('Termín (RRRR-MM-DD, volitelně)',value=d0.get('date',''),key=f'{rev}d{i}',placeholder='2027-01-15',max_chars=10)
        n=st.text_input('Poznámka pro tým',value=d0.get('note',''),key=f'{rev}n{i}',max_chars=300)
        new_details[step]={'date':dt.strip(),'note':n.strip()}
        if i<5 and not (i==0 and new_entry==ENTRY_TYPES[1]):
            st.caption(ACTIONS[i]+' · termín se eviduje, rezervace se nevytváří automaticky.')
            st.text_area('Návrh zprávy pacientovi (zkopírujte do Medevio)',value=MESSAGE[i].format(date=dt or '[termín]'),key=f'{rev}msg{i}',height=92)
        if live:
            st.link_button('Otevřít požadavek v Medevio',f'https://my.medevio.dev/{slug}/klinika/pacienti?pozadavek={selected}')
with overview:
    done,total=completion(updated); text,category,color=attention(updated,due,next_step,today())
    a,b=st.columns(2);a.caption('Vyžaduje pozornost');a.markdown(f'<span style="color:{color};font-weight:600">{escape(text)}</span>',unsafe_allow_html=True);b.caption('Plánovaná kontrola');b.write(due or '—')
    st.markdown(f'#### Kompletace péče · {done}/{total}');st.markdown(timeline(updated),unsafe_allow_html=True)
    st.caption('Zelená = dokončeno · okrová = naplánováno · šedá = nezahájeno · − = není indikováno')
st.markdown('#### Další plán péče')
new_next=st.text_input('Další krok stanovený lékařem',next_step,key=rev+'next',max_chars=250)
new_due=st.text_input('Termín další kontroly (RRRR-MM-DD)',due,key=rev+'due',max_chars=10)
new_note=st.text_area('Souhrnná poznámka',note,key=rev+'note',max_chars=500)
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
