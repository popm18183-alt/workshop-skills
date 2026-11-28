#!/usr/bin/env python3
# تعبئة نموذج تحضير الدرس المعتمد في المعهد (templates/نموذج-التحضير.docx) من ملف JSON.
#
#   python3 fill_plan.py --data تحضير.json --out "<مجلد الدرس>/تحضير الدرس.docx"
#   python3 fill_plan.py --fields        ← يطبع الحقول وخيارات المربعات المتاحة
#
# النموذج صفحة أفقية واحدة: جدول الأيام، والعنوان والوحدة والتمهيد، والجدول الرئيس، والتوقيعات.
# العنوان والوحدة والتمهيد في مربعات نص ثابتة الحجم: العنوان ٢٥ حرفاً تقريباً، والوحدة كلمة (مثل «الأولى»)، والتمهيد سطر قصير.
# الحقول نصوص {{…}}، والمربعات «( )» تُعلَّم «(✓)» بأسماء الخيارات كما هي في النموذج حرفياً.
# شكل JSON (كل الحقول اختيارية؛ القوائم تصير سطوراً):
# {
#  "عنوان الدرس": "…", "الوحدة": "…", "التمهيد": "…",
#  "الأهداف": [{"نص": "…", "مخرج": "1-1"}, …],            ← أربعة على الأكثر في خاناتها، والزائد يُضاف إلى الرابعة
#  "أنشطة الطالب": ["…"], "أسئلة التقويم": ["…"], "الواجب المنزلي": ["…"], "العناصر الرئيسية": ["…"],
#  "المعلم": "أ. …", "المشرف": "أ. …", "المدير": "أ. …",
#  "الأيام": {"التأريخ": ["8/9", …], "الحصة": ["3", …], "الصف": ["11/أ", …]},   ← بترتيب الأحد…الخميس
#  "اختيارات": {"مقدمة الدرس": ["تقويم قبلي"], "أساليب التدريس": ["العرض", "الحوار والمناقشة"],
#               "الوسائل": ["الكتاب المدرسي"], "التقويم": ["الحوار الشفوي"], "المهارات": ["التحليل والتفسير"],
#               "أخرى": {"مقدمة الدرس": "…", "الوسائل": "…"}}
# }
import argparse, copy, json, os, re, sys
import docx
from docx.oxml.ns import qn

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, '..', 'templates', 'نموذج-التحضير.docx')
GROUPS = {  # اسم المجموعة ← أول خيار في خانتها (به تُعرف الخانة)
    'مقدمة الدرس': 'تقويم قبلي', 'أساليب التدريس': 'العرض', 'الوسائل': 'الكتاب المدرسي',
    'التقويم': 'الأعمال الكتابة والمهارية', 'المهارات': 'المبادرة والتخطيط'}
TICK = '✓'


def ptext(p):
    return ''.join(t.text or '' for t in p.iter(qn('w:t')))


def set_par(p, text):
    rpr = None
    for r in p.findall(qn('w:r')):
        if r.find(qn('w:rPr')) is not None:
            rpr = copy.deepcopy(r.find(qn('w:rPr'))); break
    for ch in list(p):
        if ch.tag != qn('w:pPr'):
            p.remove(ch)
    r = p.makeelement(qn('w:r'), {})
    if rpr is not None:
        r.append(rpr)
    t = r.makeelement(qn('w:t'), {}); t.text = text
    t.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    r.append(t); p.append(r)


def put(p, value):
    """يضع القيمة مكان الفقرة؛ القائمة تصير فقرات متتالية بالتنسيق نفسه."""
    lines = value if isinstance(value, list) else [value]
    lines = [str(x) for x in lines] or ['']
    set_par(p, lines[0])
    prev = p
    for line in lines[1:]:
        q = copy.deepcopy(p); set_par(q, line); prev.addnext(q); prev = q


def cells(doc):
    for t in doc.element.body.iter(qn('w:tc')):
        yield t


def all_pars(doc):
    return list(doc.element.body.iter(qn('w:p')))


def main():
    ap = argparse.ArgumentParser(description='تعبئة نموذج تحضير الدرس')
    ap.add_argument('--data'); ap.add_argument('--out'); ap.add_argument('--template', default=TEMPLATE)
    ap.add_argument('--fields', action='store_true')
    a = ap.parse_args()
    doc = docx.Document(a.template)
    if a.fields:
        s = doc.element.xml
        print('الحقول:', ' '.join(sorted(set(re.findall(r'\{\{[^}]+\}\}', s)))))
        for g, first in GROUPS.items():
            for tc in cells(doc):
                ps = [ptext(p) for p in tc.findall(qn('w:p'))]
                if ps and ps[0].startswith(first):
                    print(f'{g}:', '، '.join(x.split('(')[0].strip() for x in ps if '(' in x))
                    break
        return
    if not (a.data and a.out):
        ap.error('أعطِ --data و --out (أو --fields)')
    data = json.load(open(a.data, encoding='utf-8'))
    problems = []

    # الأهداف
    goals = data.get('الأهداف', [])
    vals = {}
    for k in range(1, 5):
        g = goals[k - 1] if len(goals) >= k else None
        vals[f'م{k}'] = str(k) if g else ''
        vals[f'هدف {k}'] = (g or {}).get('نص', '') if g else ''
        vals[f'مخرج {k}'] = (g or {}).get('مخرج', '') if g else ''
    if len(goals) > 4:
        vals['هدف 4'] = [vals['هدف 4']] + [f"{i}. {x.get('نص', '')}" for i, x in enumerate(goals[4:], start=5)]
        vals['مخرج 4'] = [vals['مخرج 4']] + [x.get('مخرج', '') for x in goals[4:]]
    for key in ('عنوان الدرس', 'الوحدة', 'التمهيد', 'أنشطة الطالب', 'أسئلة التقويم', 'الواجب المنزلي',
                'العناصر الرئيسية', 'المعلم', 'المشرف', 'المدير'):
        vals[key] = data.get(key, '' if key not in ('المعلم', 'المشرف', 'المدير') else '……………')

    for p in all_pars(doc):
        if p.find('.//' + qn('w:txbxContent')) is not None:
            continue                             # فقرة تحمل مربع نص: تُعبّأ فقراته الداخلية لا هي
        txt = ptext(p)
        m = re.search(r'\{\{([^}]+)\}\}', txt)
        if not m:
            continue
        if txt.strip() == m.group(0):           # الفقرة كلها حقل واحد
            put(p, vals.get(m.group(1), ''))
        else:                                    # حقل داخل جملة (الوحدة، التمهيد، التوقيعات)
            def rep(mm):
                v = vals.get(mm.group(1), '')
                return '، '.join(v) if isinstance(v, list) else str(v)
            set_par(p, re.sub(r'\{\{([^}]+)\}\}', rep, txt))

    # جدول الأيام
    days = data.get('الأيام') or {}
    if days:
        tbl = doc.element.body.find(qn('w:tbl'))
        for tr in tbl.findall(qn('w:tr'))[1:]:
            tcs = tr.findall(qn('w:tc'))
            label = ptext(tcs[0]).strip()
            for i, v in enumerate(days.get(label, [])[:5]):
                put(tcs[i + 1].findall(qn('w:p'))[0], str(v))

    # المربعات
    picks = data.get('اختيارات', {})
    other = picks.get('أخرى', {})
    for g, first in GROUPS.items():
        want = picks.get(g, [])
        tc = next((t for t in cells(doc) if ptext(t.findall(qn('w:p'))[0]).startswith(first)), None)
        if tc is None:
            problems.append(f'لم أجد خانة {g}'); continue
        found = set()
        for p in tc.findall(qn('w:p')):
            txt = ptext(p)
            name = txt.split('(')[0].strip()
            if '( )' in txt and name in want:
                set_par(p, txt.replace('( )', f'({TICK})')); found.add(name)
            elif txt.strip().startswith('أخرى') and other.get(g):
                set_par(p, f'أخرى: {other[g]}')
        for w in set(want) - found:
            problems.append(f'«{w}» ليس خياراً في {g} (انظر --fields)')

    left = re.findall(r'\{\{[^}]+\}\}', doc.element.xml)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    doc.save(a.out)
    print(f'حُفظ: {a.out}')
    if left:
        print('حقول بقيت فارغة:', ' '.join(sorted(set(left))))
    if problems:
        print('تنبيهات:\n  ' + '\n  '.join(problems))


if __name__ == '__main__':
    main()
