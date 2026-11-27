#!/usr/bin/env python3
# يبني <جذر المستودع>/lessons/README.md و lessons/catalog.json من مجلدات الدروس الجاهزة (lessons/<المفتاح>/index.json)
# ومن catalog.json في المهارة (اسم المادة والصف والفصل).
#
#   python3 lessons_catalog.py --root <جذر مستودع workshop-skills>
import argparse, os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import save_json, to_ar

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True)
    a = ap.parse_args()
    cat = {b['key']: b for b in json.load(open(os.path.join(S, 'catalog.json'), encoding='utf-8'))['books']}
    base = os.path.join(a.root, 'lessons')
    rows = []
    for key in sorted(os.listdir(base)):
        p = os.path.join(base, key, 'index.json')
        if not os.path.isfile(p):
            continue
        idx = json.load(open(p, encoding='utf-8'))
        c = cat.get(key, {})
        ls = idx.get('lessons', [])
        rows.append({'key': key, 'subject': c.get('subject') or idx.get('subject'), 'grade': c.get('grade', idx.get('grade')),
                     'semester': c.get('semester', idx.get('semester')), 'title': idx.get('title'),
                     'folder': f'lessons/{key}', 'lessons': len(ls),
                     'activity': any(l.get('activity_printed_pages') for l in ls),
                     'guide': any(l.get('guide_pages') or l.get('book_answers_guide_pages') for l in ls)})
    rows.sort(key=lambda r: (r['grade'] or 0, r['key']))
    save_json({'_about': 'الدروس الجاهزة: لكل مفتاح مجلد فيه ملف PDF لكل درس (صفحات كتاب الطالب ثم كتاب النشاط ثم دليل المعلم).',
               'sets': rows}, os.path.join(base, 'catalog.json'))
    yn = lambda v: 'نعم' if v else '—'
    sem = lambda s: to_ar(s) if s else 'السنة كاملة'
    md = ['# الدروس الجاهزة', '',
          'لكل مادة وصف وفصل مجلد `lessons/<المفتاح>/` فيه مجلد لكل درس وبداخله `صفحات-الدرس.pdf`، ومعه `index.json` و`README.md`.',
          'اختر المفتاح بالمادة والصف والفصل من المقابلة. النسخة الآلية من هذا الجدول: `lessons/catalog.json`.', '',
          '| المفتاح | المادة | الصف | الفصل | الدروس | كتاب النشاط | دليل المعلم |', '|---|---|---|---|---|---|---|']
    md += [f"| `{r['key']}` | {r['subject']} | {to_ar(r['grade'])} | {sem(r['semester'])} | {to_ar(r['lessons'])} | {yn(r['activity'])} | {yn(r['guide'])} |"
           for r in rows]
    open(os.path.join(base, 'README.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    print(f'{len(rows)} مجموعة ← {base}/README.md و catalog.json')


if __name__ == '__main__':
    main()
