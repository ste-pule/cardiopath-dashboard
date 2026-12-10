from datetime import date
from html import escape
import re
from bs4 import BeautifulSoup
from medevio import STEPS, STATUSES, MARKER, END, load_state, completion
LABELS=('Vstupní podklad','Holter / EKG','Krevní testy','Echokardiografie','Kontrolní vyšetření','Plán péče')
ACTIONS=('Objednat vstupní vyšetření','Objednat Holter domů','Objednat krevní testy','Objednat echo','Objednat kontrolu')
MESSAGE=('Dobrý den, navrhujeme vstupní vyšetření dne {date}. Prosíme o potvrzení.','Dobrý den, kontaktujeme Vás ohledně domácího monitorování EKG. Navrhovaný termín: {date}.','Dobrý den, kontaktujeme Vás ohledně odběrů dle indikace lékaře. Navrhovaný termín: {date}.','Dobrý den, navrhujeme termín echokardiografie {date}. Prosíme o potvrzení.','Dobrý den, navrhujeme kontrolní konzultaci dne {date}. Prosíme o potvrzení.')
COLORS={'Dokončeno':'#679B87','Naplánováno':'#D8BA88','Nezahájeno':'#DDE2EB','Není indikováno':'#B7BEC9'}
def add_details(snapshot, details):
    def clean(x):return escape(str(x or '—').replace('\n',' ').replace('\r',' ').strip())
    lines=''.join(f'<p>CP{i} termín: {clean(details[s]["date"])}</p><p>CP{i} poznámka: {clean(details[s]["note"])}</p>' for i,s in enumerate(STEPS))
    return snapshot.replace('<p>'+END+'</p>',lines+'<p>'+END+'</p>')
def load_details(record):
    text=BeautifulSoup(record or '', 'html.parser').get_text('\n',strip=True)
    part=text.rsplit(MARKER,1)[-1].split(END,1)[0] if MARKER in text else ''
    out={}
    for i,s in enumerate(STEPS):
        out[s]={}
        for k,label in [('date','termín'),('note','poznámka')]:
            m=re.search(rf'^CP{i} {label}:\s*([^\n]+)',part,re.M);v=m.group(1).strip() if m else ''
            out[s][k]=v if v!='—' else ''
    return out

def attention(state,due,next_step,today):
    try:overdue=bool(due and date.fromisoformat(due)<today and state[STEPS[4]] not in ('Dokončeno','Není indikováno'))
    except ValueError:overdue=False
    if overdue:return 'Kontrola po termínu – '+due,'overdue','#AF6262'
    done,total=completion(state)
    if done==total:return next_step or 'Plán další péče stanoven','complete','#548572'
    if next_step:return next_step,'waiting','#97713B'
    for s,label in zip(STEPS,LABELS):
        if state[s]=='Naplánováno':return 'Čeká na dokončení: '+label,'waiting','#97713B'
        if state[s]=='Nezahájeno':return 'Chybí: '+label,'waiting','#97713B'
    return 'Zkontrolovat další postup','waiting','#97713B'
def summarize(record,today):
    state,nxt,due,note=load_state(record);text,cat,color=attention(state,due,nxt,today);done,total=completion(state)
    return dict(state=state,attention=text,category=cat,color=color,done=done,total=total,label={'waiting':'Čeká na vyšetření','overdue':'Po termínu','complete':'Kompletní'}[cat])
def timeline(state,mini=False):
    statuses=[state[s] for s in STEPS];r=7 if mini else 15;start=11 if mini else 30;step=24.6 if mini else 60;y=11 if mini else 23;w=145 if mini else 360;h=23 if mini else 74
    parts=[f'<div class="cp-{ "mini" if mini else "track" }"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(", ".join(s+": "+state[s] for s in STEPS),quote=True)}">']
    for i in range(1,6):
        color=COLORS['Dokončeno'] if statuses[i]==statuses[i-1]=='Dokončeno' else '#DDE2EB'
        parts.append(f'<line x1="{start+(i-1)*step+r}" x2="{start+i*step-r}" y1="{y}" y2="{y}" stroke="{color}" stroke-width="2"/>')
    for i,s in enumerate(statuses):
        x=start+i*step;parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{COLORS[s]}"><title>{escape(LABELS[i]+": "+s)}</title></circle>')
        if s=='Dokončeno':parts.append(f'<path d="M{x-r*.42} {y} l{r*.28} {r*.28} l{r*.56} {-r*.60}" fill="none" stroke="white" stroke-width="{1.5 if mini else 2}" stroke-linecap="round" stroke-linejoin="round"/>')
        elif s=='Naplánováno':parts.append(f'<path d="M{x} {y-r*.48} v{r*.48} l{r*.34} {r*.22}" fill="none" stroke="#765A34" stroke-width="1.5" stroke-linecap="round"/>')
        elif s=='Není indikováno':parts.append(f'<path d="M{x-r*.45} {y} h{r*.9}" stroke="#53586C" stroke-width="1.5"/>')
        elif not mini:parts.append(f'<text x="{x}" y="{y+4}" font-size="11" fill="#626A7C" text-anchor="middle">{i+1}</text>')
        if not mini:
            for j,label in enumerate([('Vstupní','podklad'),('Holter /','EKG'),('Krevní','testy'),('Echo',''),('Kontrola',''),('Plán péče','')][i]):
                parts.append(f'<text x="{x}" y="{54+j*12}" font-size="9.5" text-anchor="middle" fill="#454A5D">{label}</text>')
    return ''.join(parts)+'</svg></div>'
