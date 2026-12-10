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
    lines=''.join(f'<p>{escape(s)} – termín: {clean(details[s]["date"])}</p>' if details[s]['date'] else '' for s in STEPS)
    lines+=''.join(f'<p>{escape(s)} – poznámka: {clean(details[s]["note"])}</p>' if details[s]['note'] else '' for s in STEPS)
    return snapshot.replace('<p>'+END+'</p>',lines+'<p>'+END+'</p>')
def load_details(record):
    text=BeautifulSoup(record or '', 'html.parser').get_text('\n',strip=True)
    part=text.rsplit(MARKER,1)[-1].split(END,1)[0] if MARKER in text else ''
    out={}
    for i,s in enumerate(STEPS):
        out[s]={}
        for k,label in [('date','termín'),('note','poznámka')]:
            m=re.search(rf'^(?:{re.escape(s)} – {label}|CP{i} {label}):[ \t]*([^\n]+)',part,re.M);v=m.group(1).strip() if m else ''
            out[s][k]=v if v!='—' else ''
    return out

def overdue_steps(state, due, details, today):
    """Check unfinished stages and the independent long-term follow-up date."""
    missed = []
    for i, step in enumerate(STEPS):
        if state[step] in ('Dokončeno', 'Není indikováno'):
            continue
        raw = (details.get(step, {}).get('date', '') or '').strip()
        try:
            planned = date.fromisoformat(raw)
        except ValueError:
            continue
        if planned < today:
            missed.append((planned, i))
    try:
        followup = date.fromisoformat((due or "").strip())
        if followup < today:
            missed.append((followup, len(STEPS)))
    except ValueError:
        pass
    return sorted(missed)

def attention(state, due, next_step, today, details=None):
    missed = overdue_steps(state, due, details or {}, today)
    if missed:
        day, i = missed[0]
        label = LABELS[i] if i < len(LABELS) else "Následná kontrola"
        extra = f' (+{len(missed)-1} další)' if len(missed) > 1 else ''
        return f'{label} po termínu – {day.day}. {day.month}. {day.year}{extra}', 'overdue', '#AF6262'
    done,total=completion(state)
    # Use standardized workflow labels, never free-text clinical plans, in the dashboard.
    if done==total:return 'Plán další péče stanoven','complete','#548572'
    for s,label in zip(STEPS,LABELS):
        if state[s] in ('Naplánováno','Nezahájeno'):
            return 'Čeká na dokončení: '+label,'waiting','#97713B'
    return 'Zkontrolovat další postup','waiting','#97713B'
def pending_appointments(state, due, details, today):
    """List saved dates for unfinished stages and independent follow-up."""
    entries=[]
    for i, step in enumerate(STEPS):
        if state[step] in ('Dokončeno','Není indikováno'):
            continue
        raw=(details.get(step,{}).get('date','') or '').strip()
        if raw or state[step]=='Naplánováno':
            entries.append((LABELS[i],raw,i))
    if (due or '').strip():
        entries.append(('Následná kontrola',due.strip(),len(STEPS)))
    out=[]
    for label, raw, index in entries:
        try: day=date.fromisoformat(raw)
        except ValueError: day=None
        display=f'{day.day}. {day.month}. {day.year}' if day else ('Neplatný termín' if raw else 'Termín zatím neurčen')
        out.append(dict(label=label, date=display, overdue=bool(day and day<today), sort_date=day or date.max, index=index))
    return sorted(out,key=lambda item:(item['sort_date'],item['index']))

def summarize(record,today):
    state,nxt,due,note=load_state(record)
    details=load_details(record)
    text,cat,color=attention(state,due,nxt,today,details);done,total=completion(state)
    return dict(state=state,attention=text,category=cat,color=color,done=done,total=total,appointments=pending_appointments(state,due,details,today),label={'waiting':'Čeká na vyšetření','overdue':'Po termínu','complete':'Kompletní'}[cat])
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


def legend():
    return '<div class="cp-legend">'+''.join(f'<span><i style="background:{COLORS[s]}"></i>{escape(s)}</span>' for s in ('Dokončeno','Naplánováno','Nezahájeno','Není indikováno'))+'</div>'

def metric_cards(values):
    labels=('Pacienti v péči','Kompletní péče','Čekají na vyšetření','Pacienti po termínu')
    colors=('#35394B','#548572','#97713B','#AF6262')
    paths=('<circle cx="9" cy="8" r="3"/><path d="M3 19v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6m2 3a5 5 0 0 1 3 5"/>','<rect x="5" y="4" width="14" height="17" rx="2"/><path d="m9 12 2 2 4-5"/>','<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M7 3v4m10-4v4m-5 5v4l3 1"/>','<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M7 3v4m10-4v4m-8 7 6 5m0-5-6 5"/>')
    return '<div class="cp-kpis">'+''.join(f'<div class="cp-kpi" style="--accent:{c}"><div>{label}<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{icon}</svg></div><strong>{int(value)}</strong></div>' for label,c,icon,value in zip(labels,colors,paths,values))+'</div>'
