#!/usr/bin/env python3
# تحضير الدرس على نموذج المعهد المعتمد: يولّد ملف Word بتصميم ثابت من ملف JSON.
#
#   python3 fill_plan.py --data تحضير.json --out "<مجلد الدرس>/تحضير الدرس.docx"
#   python3 fill_plan.py --fields        ← يطبع الحقول وأسماء المربعات كما هي حرفياً
#   python3 fill_plan.py --blank --out نموذج.docx   ← نموذج فارغ للعرض
#
# التصميم (لا يُغيَّر): صفحة A4 أفقية، من اليمين إلى اليسار، كل شيء في جداول (لا مربعات نص عائمة،
# فهي سبب تراكب النصوص). أقسام نموذج المعهد كما هي:
#   ١. الترويسة: الوحدة · عنوان الدرس · التمهيد، وبجانبها جدول الأيام (اليوم، التأريخ، الحصة، الصف).
#   ٢. الجدول الرئيس: مقدمة الدرس | م | الأهداف | رقم المخرج | أساليب وطرق التدريس (ثم أنشطة الطالب)
#      | الوسائل التعليمية | أدوات التقويم التكويني المستمر (ثم أسئلة التقويم).
#   ٣. صف أخير: العناصر الرئيسية للدرس | قدرات ومهارات حل المشكلات | الواجب المنزلي.
#   ٤. التوقيعات: المعلّم، المشرف، مدير المعهد.
# خط واحد (Arial)، ثلاثة أحجام فقط (عنوان ١٤، عناوين الخانات ١٠، المتن ٩٫٥)، ولونان (كحلي للعناوين، أسود للمتن).
#
# شكل JSON (كل الحقول اختيارية؛ القوائم تصير سطوراً):
# {
#  "عنوان الدرس": "…", "الوحدة": "…", "التمهيد": "…",
#  "الأهداف": [{"نص": "…", "مخرج": "1-1"}, …],                      ← ٤ على الأكثر
#  "أنشطة الطالب": ["…"], "أسئلة التقويم": ["…"], "الواجب المنزلي": ["…"], "العناصر الرئيسية": ["…"],
#  "المعلم": "أ. …", "المشرف": "أ. …", "المدير": "أ. …",
#  "الأيام": {"التأريخ": ["8/9", …], "الحصة": ["3", …], "الصف": ["11/أ", …]},  ← بترتيب الأحد…الخميس
#  "اختيارات": {"مقدمة الدرس": [...], "أساليب التدريس": [...], "الوسائل": [...], "التقويم": [...],
#               "المهارات": [...], "أخرى": {"مقدمة الدرس": "…", "الوسائل": "…"}}
# }
import argparse, json, os, sys
import docx
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

CHOICES = {
    'مقدمة الدرس': ['تقويم قبلي', 'قصة علمية', 'مدخل تاريخي', 'اختبار قبلي', 'حل المشكلات'],
    'أساليب التدريس': ['العرض', 'الحوار والمناقشة', 'الاستكشاف', 'الاستقصاء', 'حل المشكلات', 'التعلم التعاوني'],
    'الوسائل': ['الكتاب المدرسي', 'اللوح السبوري', 'ملصقات', 'مجسمات', 'فلم تعليمي', 'أجهزة عرض', 'حاسب آلي',
                'كتب علمية', 'أدوات وعينات', 'تجربة علمية'],
    'التقويم': ['الأعمال الكتابية والمهارية', 'الواجبات المنزلية', 'ملاحظة الأنشطة الصفية', 'ملاحظة الأنشطة غير الصفية',
                'الاختبارات القصيرة', 'الحوار الشفوي', 'المشاريع', 'السلوك والانضباط'],
    'المهارات': ['المبادرة والتخطيط', 'التنفيذ وتدوين الملاحظات', 'التحليل والتفسير', 'الاتصال وعمل الفريق'],
}
ALIASES = {'أختبار قبلي': 'اختبار قبلي', 'الأعمال الكتابة والمهارية': 'الأعمال الكتابية والمهارية',
           'ملاحظة الأنشطة الغير صفية': 'ملاحظة الأنشطة غير الصفية'}
DAYS = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس']
FONT = 'Arial'
NAVY = RGBColor(0x16, 0x32, 0x5C)
INK = RGBColor(0x1B, 0x23, 0x35)
HEAD_FILL, SOFT_FILL, LINE = 'DDD9C4', 'F2F0E6', '7F7F7F'
S_TITLE, S_HEAD, S_BODY = 14, 10, 9.5


# ترتيب العناصر كما يشترطه Word (عنصر في غير موضعه قد يُهمَل بصمت)
ORDER = {
    'w:tblPr': ['w:tblStyle', 'w:tblpPr', 'w:tblOverlap', 'w:bidiVisual', 'w:tblStyleRowBandSize', 'w:tblStyleColBandSize',
                'w:tblW', 'w:jc', 'w:tblCellSpacing', 'w:tblInd', 'w:tblBorders', 'w:shd', 'w:tblLayout', 'w:tblCellMar', 'w:tblLook'],
    'w:tcPr': ['w:cnfStyle', 'w:tcW', 'w:gridSpan', 'w:hMerge', 'w:vMerge', 'w:tcBorders', 'w:shd', 'w:noWrap', 'w:tcMar',
               'w:textDirection', 'w:tcFitText', 'w:vAlign', 'w:hideMark'],
    'w:pPr': ['w:pStyle', 'w:keepNext', 'w:keepLines', 'w:pageBreakBefore', 'w:framePr', 'w:widowControl', 'w:numPr',
              'w:suppressLineNumbers', 'w:pBdr', 'w:shd', 'w:tabs', 'w:suppressAutoHyphens', 'w:kinsoku', 'w:wordWrap',
              'w:overflowPunct', 'w:topLinePunct', 'w:autoSpaceDE', 'w:autoSpaceDN', 'w:bidi', 'w:adjustRightInd',
              'w:snapToGrid', 'w:spacing', 'w:ind', 'w:contextualSpacing', 'w:mirrorIndents', 'w:suppressOverlap', 'w:jc',
              'w:textDirection', 'w:textAlignment', 'w:textboxTightWrap', 'w:outlineLvl', 'w:divId', 'w:cnfStyle', 'w:rPr',
              'w:sectPr', 'w:pPrChange'],
    'w:rPr': ['w:rStyle', 'w:rFonts', 'w:b', 'w:bCs', 'w:i', 'w:iCs', 'w:caps', 'w:smallCaps', 'w:strike', 'w:dstrike',
              'w:outline', 'w:shadow', 'w:emboss', 'w:imprint', 'w:noProof', 'w:snapToGrid', 'w:vanish', 'w:webHidden',
              'w:color', 'w:spacing', 'w:w', 'w:kern', 'w:position', 'w:sz', 'w:szCs', 'w:highlight', 'w:u', 'w:effect',
              'w:bdr', 'w:shd', 'w:fitText', 'w:vertAlign', 'w:rtl', 'w:cs', 'w:em', 'w:lang', 'w:eastAsianLayout',
              'w:specVanish', 'w:oMath'],
}


def put_el(parent, el):
    """يضع العنصر في موضعه الصحيح داخل parent، ويستبدل عنصراً من نوعه إن وُجد."""
    order = ORDER[parent.tag.replace('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}', 'w:')]
    tag = el.tag.replace('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}', 'w:')
    old = parent.find(qn(tag))
    if old is not None:
        parent.remove(old)
    pos = order.index(tag)
    for i, ch in enumerate(parent):
        ctag = ch.tag.replace('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}', 'w:')
        if ctag in order and order.index(ctag) > pos:
            parent.insert(i, el); return el
    parent.append(el); return el


# ── أدوات صغيرة ──
def rtl_par(p, align=WD_ALIGN_PARAGRAPH.RIGHT, after=0):
    p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(after); pf.line_spacing = 1.05
    put_el(p._p.get_or_add_pPr(), OxmlElement('w:bidi'))
    return p


def add_run(p, text, size=S_BODY, bold=False, color=INK):
    r = p.add_run(text)
    r.font.name = FONT; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color
    rpr = r._r.get_or_add_rPr()
    fonts = OxmlElement('w:rFonts')
    for k in ('w:ascii', 'w:hAnsi', 'w:cs'):
        fonts.set(qn(k), FONT)
    put_el(rpr, fonts)
    szcs = OxmlElement('w:szCs'); szcs.set(qn('w:val'), str(int(size * 2))); put_el(rpr, szcs)
    if bold:
        put_el(rpr, OxmlElement('w:bCs'))
    put_el(rpr, OxmlElement('w:rtl'))
    return r


def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), fill)
    put_el(tcpr, sh)


def borders(table, color=LINE, size=6):
    tblpr = table._tbl.tblPr
    b = OxmlElement('w:tblBorders')
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        e = OxmlElement(f'w:{side}')
        e.set(qn('w:val'), 'single'); e.set(qn('w:sz'), str(size)); e.set(qn('w:color'), color)
        b.append(e)
    put_el(tblpr, b)


def rtl_table(table, widths_cm):
    tblpr = table._tbl.tblPr
    put_el(tblpr, OxmlElement('w:bidiVisual'))
    lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); put_el(tblpr, lay)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for row in table.rows:
        for i, c in enumerate(row.cells):
            c.width = Cm(widths_cm[i])
    grid = table._tbl.tblGrid
    for i, gc in enumerate(grid.findall(qn('w:gridCol'))):
        gc.set(qn('w:w'), str(int(widths_cm[i] * 567)))
    borders(table)


def cell_borders(table, color=LINE, size=6):
    """حدود على كل خانة: بعض البرامج لا ترسم حدود الجدول حول الخانات المدموجة."""
    for tc in table._tbl.iter(qn('w:tc')):
        tcpr = tc.get_or_add_tcPr()
        b = OxmlElement('w:tcBorders')
        for side in ('top', 'left', 'bottom', 'right'):
            e = OxmlElement(f'w:{side}')
            e.set(qn('w:val'), 'single'); e.set(qn('w:sz'), str(size)); e.set(qn('w:color'), color)
            b.append(e)
        put_el(tcpr, b)


def cell_margins(table, top=50, side=80):
    tblpr = table._tbl.tblPr
    m = OxmlElement('w:tblCellMar')
    for k, v in (('top', top), ('left', side), ('bottom', top), ('right', side)):
        e = OxmlElement(f'w:{k}'); e.set(qn('w:w'), str(v)); e.set(qn('w:type'), 'dxa'); m.append(e)
    put_el(tblpr, m)


def write(cell, lines, size=S_BODY, bold=False, color=INK, align=WD_ALIGN_PARAGRAPH.RIGHT, fill=None, label=None):
    """يكتب سطوراً في الخانة؛ label عنوان صغير غامق في أولها."""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    first = cell.paragraphs[0]
    items = ([('L', label)] if label else []) + [('T', x) for x in (lines if isinstance(lines, list) else [lines])]
    for k, (kind, text) in enumerate(items):
        p = first if k == 0 else cell.add_paragraph()
        rtl_par(p, align, after=1)
        if kind == 'L':
            add_run(p, text, S_HEAD, True, NAVY)
        else:
            add_run(p, str(text), size, bold, color)
    if fill:
        shade(cell, fill)


def checklist(cell, group, picked, other, label=None):
    picked = {ALIASES.get(x, x) for x in picked}
    lines = [f"{name} ({'✓' if name in picked else ' '})" for name in CHOICES[group]]
    lines.append(f"أخرى: {other}" if other else 'أخرى:')
    write(cell, lines, label=label)


def vmerge(table, col, r0, r1):
    if r1 > r0:
        table.cell(r0, col).merge(table.cell(r1, col))


# ── البناء ──
def build(data, out):
    picks = data.get('اختيارات', {}); other = picks.get('أخرى', {})
    unknown = [f'«{x}» في {g}' for g in CHOICES for x in picks.get(g, []) if ALIASES.get(x, x) not in CHOICES[g]]
    goals = (data.get('الأهداف') or [])[:4]
    extra = (data.get('الأهداف') or [])[4:]

    d = docx.Document()
    sec = d.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
    for side in ('left_margin', 'right_margin'):
        setattr(sec, side, Cm(1.2))
    sec.top_margin, sec.bottom_margin = Cm(1.0), Cm(1.0)
    st = d.styles['Normal']; st.font.name = FONT; st.font.size = Pt(S_BODY)

    # ١. الترويسة: [الوحدة][العنوان][التمهيد] | جدول الأيام
    head = d.add_table(rows=1, cols=2)
    rtl_table(head, [15.8, 11.5])
    tb = head._tbl.tblPr.find(qn('w:tblBorders'))
    for e in tb:
        e.set(qn('w:val'), 'nil')
    left = head.cell(0, 0)
    left.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    p = rtl_par(left.paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER, after=2)
    add_run(p, data.get('عنوان الدرس', '') or '………………', S_TITLE, True, NAVY)
    inner = left.add_table(rows=2, cols=2)
    rtl_table(inner, [3.2, 12.0]); cell_margins(inner)
    write(inner.cell(0, 0), 'الوحدة', S_HEAD, True, NAVY, fill=HEAD_FILL)
    write(inner.cell(0, 1), data.get('الوحدة', ''))
    write(inner.cell(1, 0), 'التمهيد', S_HEAD, True, NAVY, fill=HEAD_FILL)
    write(inner.cell(1, 1), data.get('التمهيد', ''))
    days = data.get('الأيام') or {}
    dt = head.cell(0, 1).add_table(rows=4, cols=6)
    rtl_table(dt, [1.6] + [1.9] * 5); cell_margins(dt, 30, 40)
    head.cell(0, 1).paragraphs[0].paragraph_format.space_after = Pt(0)
    for r, lab in enumerate(['اليوم', 'التأريخ', 'الحصة', 'الصف']):
        write(dt.cell(r, 0), lab, S_HEAD, True, NAVY, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FILL)
        vals = DAYS if r == 0 else (days.get(lab, []) + [''] * 5)[:5]
        for c in range(5):
            write(dt.cell(r, c + 1), str(vals[c]), S_HEAD if r == 0 else S_BODY, r == 0,
                  NAVY if r == 0 else INK, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FILL if r == 0 else None)
    rtl_par(d.add_paragraph(), after=2)

    # ٢. الجدول الرئيس: صف العناوين، ثم صف «يتوقع…»، ثم صف لكل هدف، ثم صف العناصر والمهارات والواجب
    n = max(len(goals), 1)
    widths = [4.4, 0.8, 6.6, 1.6, 4.4, 4.2, 5.3]   # المجموع ٢٧٫٣
    rows = 2 + n + 1
    t = d.add_table(rows=rows, cols=7)
    rtl_table(t, widths); cell_margins(t)
    heads = ['مقدمة الدرس', 'م', 'الأهداف', 'رقم المخرج', 'أساليب وطرق التدريس', 'الوسائل التعليمية',
             'أدوات التقويم التكويني المستمر']
    for c, h in enumerate(heads):
        write(t.cell(0, c), h, S_HEAD, True, NAVY, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FILL)
    write(t.cell(1, 2), 'يتوقع من الطالب أن يكون قادراً على أن:', S_BODY, True, NAVY, fill=SOFT_FILL)
    for c in (1, 3):
        shade(t.cell(1, c), SOFT_FILL)
    for k in range(n):
        g = goals[k] if k < len(goals) else {}
        r = 2 + k
        write(t.cell(r, 1), str(k + 1) if g else '', align=WD_ALIGN_PARAGRAPH.CENTER)
        txt = [g.get('نص', '')] if g else ['']
        if k == n - 1 and extra:
            txt += [f"{i}. {x.get('نص', '')}" for i, x in enumerate(extra, start=5)]
        write(t.cell(r, 2), txt)
        write(t.cell(r, 3), g.get('مخرج', '') if g else '', align=WD_ALIGN_PARAGRAPH.CENTER)
    last = rows - 2
    for col in (0, 4, 5, 6):
        vmerge(t, col, 1, last)
    checklist(t.cell(1, 0), 'مقدمة الدرس', picks.get('مقدمة الدرس', []), other.get('مقدمة الدرس'))
    c4 = t.cell(1, 4)
    checklist(c4, 'أساليب التدريس', picks.get('أساليب التدريس', []), other.get('أساليب التدريس'))
    p = rtl_par(c4.add_paragraph(), after=1); add_run(p, 'أنشطة الطالب:', S_HEAD, True, NAVY)
    for x in data.get('أنشطة الطالب', []):
        add_run(rtl_par(c4.add_paragraph(), after=1), f'• {x}')
    checklist(t.cell(1, 5), 'الوسائل', picks.get('الوسائل', []), other.get('الوسائل'))
    c6 = t.cell(1, 6)
    checklist(c6, 'التقويم', picks.get('التقويم', []), other.get('التقويم'))
    p = rtl_par(c6.add_paragraph(), after=1); add_run(p, 'أسئلة التقويم:', S_HEAD, True, NAVY)
    for x in data.get('أسئلة التقويم', []):
        add_run(rtl_par(c6.add_paragraph(), after=1), f'• {x}')

    # الصف الأخير
    r = rows - 1
    write(t.cell(r, 0), [f'• {x}' for x in data.get('العناصر الرئيسية', [])], label='العناصر الرئيسية للدرس:')
    a = t.cell(r, 1).merge(t.cell(r, 3))
    a.paragraphs[0].text = ''
    for extra_p in a.paragraphs[1:]:
        extra_p._p.getparent().remove(extra_p._p)
    checklist(a, 'المهارات', picks.get('المهارات', []), other.get('المهارات'), label='قدرات ومهارات حل المشكلات:')
    a.paragraphs[-1]._p.getparent().remove(a.paragraphs[-1]._p)   # لا «أخرى» في المهارات
    h = t.cell(r, 4).merge(t.cell(r, 6))
    for extra_p in h.paragraphs[1:]:
        extra_p._p.getparent().remove(extra_p._p)
    write(h, [f'• {x}' for x in data.get('الواجب المنزلي', [])], label='الواجب المنزلي:')

    cell_borders(t); cell_borders(inner); cell_borders(dt)

    # ٤. التوقيعات
    sig = d.add_table(rows=1, cols=3)
    rtl_table(sig, [9.1, 9.1, 9.1])
    for e in sig._tbl.tblPr.find(qn('w:tblBorders')):
        e.set(qn('w:val'), 'nil')
    for i, (lab, key) in enumerate((('توقيع المعلّم', 'المعلم'), ('توقيع المشرف', 'المشرف'), ('توقيع مدير المعهد', 'المدير'))):
        p = rtl_par(sig.cell(0, i).paragraphs[0])
        p.paragraph_format.space_before = Pt(6)
        add_run(p, f'{lab}: ', S_HEAD, True, NAVY); add_run(p, data.get(key) or '……………………')

    z = d.settings.element.find(qn('w:zoom'))
    if z is not None and z.get(qn('w:percent')) is None:
        z.set(qn('w:percent'), '100')
    d.core_properties.title = data.get('عنوان الدرس', 'تحضير درس'); d.core_properties.author = ''
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    d.save(out)
    print(f'حُفظ: {out}')
    warn = []
    if unknown:
        warn.append('خيارات ليست في النموذج (انظر --fields): ' + '، '.join(unknown))
    if len(data.get('عنوان الدرس', '')) > 45:
        warn.append('العنوان طويل: اختصره إلى سطر واحد')
    if extra:
        warn.append('أكثر من ٤ أهداف: أُضيف الزائد إلى الخانة الرابعة')
    for w in warn:
        print('تنبيه:', w)


def main():
    ap = argparse.ArgumentParser(description='تحضير الدرس على نموذج المعهد')
    ap.add_argument('--data'); ap.add_argument('--out'); ap.add_argument('--fields', action='store_true')
    ap.add_argument('--blank', action='store_true')
    a = ap.parse_args()
    if a.fields:
        print('الحقول: عنوان الدرس، الوحدة، التمهيد، الأهداف [{نص، مخرج}]، أنشطة الطالب، أسئلة التقويم، الواجب المنزلي، '
              'العناصر الرئيسية، المعلم، المشرف، المدير، الأيام {التأريخ، الحصة، الصف}، اختيارات {…، أخرى}')
        for g, v in CHOICES.items():
            print(f'{g}: ' + '، '.join(v))
        return
    if not a.out:
        ap.error('أعطِ --out')
    data = {} if a.blank else json.load(open(a.data, encoding='utf-8'))
    build(data, a.out)


if __name__ == '__main__':
    main()
