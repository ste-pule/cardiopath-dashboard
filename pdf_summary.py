"""Create a Czech-language care coordination summary, locally in memory."""
from io import BytesIO
from html import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from medevio import STEPS, completion

def summary_pdf(name, state, details, next_step, due, note, entry, report, stamp):
    pdfmetrics.registerFont(TTFont('CPRegular','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
    pdfmetrics.registerFont(TTFont('CPBold','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
    buf=BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=42,leftMargin=42,topMargin=42,bottomMargin=42,title='CardioPath – souhrn péče')
    normal=ParagraphStyle('normal',fontName='CPRegular',fontSize=9.5,leading=14,textColor=colors.HexColor('#35394B'),spaceAfter=5)
    bold=ParagraphStyle('bold',parent=normal,fontName='CPBold')
    heading=ParagraphStyle('heading',parent=bold,fontSize=20,leading=26,textColor=colors.HexColor('#424EAC'),spaceAfter=8)
    small=ParagraphStyle('small',parent=normal,fontSize=8,leading=12,textColor=colors.HexColor('#62687A'))
    def p(value,style=normal): return Paragraph(escape(str(value or '—')).replace('\n','<br/>'),style)
    done,total=completion(state)
    story=[p('CardioPath Dashboard',heading),p('Souhrn koordinace péče · fiktivní testovací data',small),Spacer(1,10),p(name,bold),p('Komorové extrasystoly (PVC) – organizační šablona'),p('Vytvořeno: '+stamp,small),p(f'Kompletace péče: {done}/{total}'),p('Vstupní podklad: '+entry),p('Evidovaný report: '+(report or '—')),Spacer(1,8)]
    rows=[[p(x,bold) for x in ('Krok','Stav','Termín / poznámka')]]
    for s in STEPS:
        d=details[s]; rows.append([p(s),p(state[s]),p((d['date'] or '—')+ ('\n'+d['note'] if d['note'] else ''))])
    table=Table(rows,colWidths=[155,112,244],repeatRows=1,hAlign='LEFT'); table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#EEF0FA')),('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,-1),.45,colors.HexColor('#DDE2EB')),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]));story.extend([table,Spacer(1,16),p('Další plán péče',bold),p('Další krok: '+(next_step or '—')),p('Termín kontroly: '+(due or '—')),p('Poznámka týmu: '+(note or '—')),Spacer(1,8),p('Organizační přehled, nikoliv lékařská zpráva nebo léčebné doporučení. Vhodnost vyšetření a další postup stanovuje lékař.',small)])
    doc.build(story); return buf.getvalue()
