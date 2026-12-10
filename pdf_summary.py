"""Create a Czech-language care coordination summary, locally in memory."""
from datetime import date
from io import BytesIO
from html import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from medevio import STEPS, completion, ENTRY_TYPES


def display_date(value):
    if not value:
        return ''
    try:
        day = date.fromisoformat(value)
        return f'{day.day}. {day.month}. {day.year}'
    except (ValueError, TypeError):
        return str(value)


def completion_text(state):
    done, total = completion(state)
    excluded = sum(state[s] == 'Není indikováno' for s in STEPS)
    return f'Dokončeno: {done}  |  Zbývá: {total-done}  |  Není indikováno: {excluded}'


def summary_pdf(name, state, details, next_step, due, note, entry, report, stamp):
    pdfmetrics.registerFont(TTFont('CPRegular', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
    pdfmetrics.registerFont(TTFont('CPBold', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=42, leftMargin=42,
                            topMargin=42, bottomMargin=42, title='CardioPath Report')
    normal = ParagraphStyle('normal', fontName='CPRegular', fontSize=9.5, leading=14,
                            textColor=colors.HexColor('#35394B'), spaceAfter=5)
    bold = ParagraphStyle('bold', parent=normal, fontName='CPBold')
    heading = ParagraphStyle('heading', parent=bold, fontSize=22, leading=28,
                             textColor=colors.HexColor('#424EAC'), spaceAfter=8)
    patient = ParagraphStyle('patient', parent=bold, fontSize=16, leading=21, spaceAfter=6)
    small = ParagraphStyle('small', parent=normal, fontSize=8, leading=12,
                           textColor=colors.HexColor('#62687A'))
    cell = ParagraphStyle('cell', parent=normal, fontSize=9, leading=13, spaceAfter=0)
    cell_bold = ParagraphStyle('cell_bold', parent=cell, fontName='CPBold')
    def p(value, style=normal):
        return Paragraph(escape(str(value if value is not None else '')).replace('\n', '<br/>'), style)
    story = [p('CardioPath Report', heading), p('Souhrn koordinace péče · fiktivní testovací data', small),
             Spacer(1, 10), p(name, patient), p('Komorové extrasystoly (PVC)'),
             p('Vytvořeno: ' + stamp, small), Spacer(1, 5), p('Přehled kroků péče', bold),
             p(completion_text(state)), p('Vstupní podklad: ' + entry)]
    if entry == ENTRY_TYPES[1] or report:
        story.append(p('Kardi AI – evidovaný PDF soubor: ' + (report or 'Bez evidovaného souboru')))
    story.append(Spacer(1, 8))
    rows = [[p(x, cell_bold) for x in ('Krok', 'Stav', 'Termín', 'Poznámka')]]
    for s in STEPS:
        d = details.get(s, {})
        rows.append([p(s, cell), p(state[s], cell), p(display_date(d.get('date')), cell),
                     p(d.get('note', ''), cell)])
    table = Table(rows, colWidths=[116, 95, 78, 210], repeatRows=1, hAlign='LEFT', splitInRow=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#EEF0FA')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LINEBELOW', (0,0), (-1,-1), .45, colors.HexColor('#DDE2EB')),
        ('LINEAFTER', (2,0), (2,-1), .35, colors.HexColor('#E5E7EF')),
        ('TOPPADDING', (0,0), (-1,-1), 7), ('BOTTOMPADDING', (0,0), (-1,-1), 7),
    ]))
    story.extend([table, Spacer(1, 16), p('Další plán péče', bold)])
    for label, value in [('Další krok', next_step), ('Termín následné kontroly', display_date(due)), ('Poznámka týmu', note)]:
        if value:
            story.append(p(f'{label}: {value}'))
    if not any((next_step, due, note)):
        story.append(p('Zatím nezaznamenán.', small))
    story.extend([Spacer(1, 8), p('Organizační přehled, nikoliv lékařská zpráva nebo léčebné doporučení. Vhodnost vyšetření a další postup stanovuje lékař.', small)])
    doc.build(story)
    return buf.getvalue()
