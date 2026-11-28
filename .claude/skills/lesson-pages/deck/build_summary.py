#!/usr/bin/env python3
# ملخّص الدرس للطالب: ورقة A4 للطباعة (HTML، ثم PDF بأداة to_pdf.js) من ملف JSON.
#
#   python3 build_summary.py --data ملخص.json --pdf "<مجلد الدرس>/صفحات-الدرس.pdf" [--style "<مهارة المعلّم>/لمسات-الملخص.json"] --out "<مجلد الدرس>/الملخص.html"
#   node to_pdf.js "<مجلد الدرس>/الملخص.html" "<مجلد الدرس>/الملخص.pdf"      ← يطبع عدد الصفحات
#   python3 build_summary.py --types        ← أنواع الكتل
#   python3 build_summary.py --suggest      ← تحسينات جاهزة يختار منها المعلّم
#
# النسخة الأولى غنيّة جاهزة (ترويسة بلون المادة، عمودان، بطاقات ملوّنة بأيقونات، سطر الطالب، إجابات مقلوبة في الأسفل)،
# ولمسات المعلّم تُضاف فوقها. "theme": "plain" يعطي ورقة أبيض وأسود بسيطة.
# JSON: {"lang","subject","subject_name","grade","code","title","pages", "blocks":[…], "style":{…}}
# التنسيق داخل النصوص كما في العرض: **غامق** ==تظليل== س^{٢} H_{2}O [[بسط/مقام]] <<من اليسار>>
import argparse, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_deck import fmt, ACCENT, Deck, warn  # الأدوات المشتركة: التنسيق، وألوان المواد، وقصّ صور الكتاب

HERE = os.path.dirname(os.path.abspath(__file__))
TYPES = '''rule      {"title"?,"text"}                         قاعدة أو تعريف (بإطار جانبي)
points    {"title","items":[...≤6]}                  نقاط
example   {"title"?,"question","steps":[...≤4],"answer"}   مثال محلول
table     {"title","head":[...],"rows":[[...]…≤6]}   جدول
vocab     {"title"?,"items":[{"term","meaning","en"?}]}   المفردات
remember  {"title"?,"items":[...≤4]}                «تذكّر أن…»
mistake   {"wrong","right"}                          خطأ شائع والصواب
map       {"center","items":[...≤8]}                 خريطة مفاهيم: مفهوم في الوسط وحوله فروعه
figure    {"fig":{"page","box"},"caption"?}          صورة من صفحات الدرس
practice  {"title"?,"items":[{"q","a"}…≤5]}          أسئلة تدرّب ذاتي (إجاباتها في آخر الورقة إن طُلب)'''
SUGGEST = """تحسينات جاهزة للملخّص (يختار المعلّم منها، وتُحفظ لمساته لكل دروسه):
الشكل
  ١. عناوين بلون المادة .................................. "theme": "color"
  ٢. لون تختاره أنت ...................................... "accent": "#…"
  ٣. عمودان لتوفير المساحة (صفحة واحدة غالباً) ............ "columns": 2
  ٤. كل جزء في مربّع بإطار ................................ "boxed": true
  ٥. مناسب للطباعة بالأبيض والأسود ........................ "bw": true
  ٦. اسم المدرسة واسمك في الترويسة، وشعار المدرسة ......... "school", "teacher", "logo"
  ٧. سطر لاسم الطالب وصفّه وتاريخ اليوم .................. "student_line": true
  ٨. تكبير الخط قليلاً ..................................... "font_scale": 1.1
المحتوى
  ٩. خريطة مفاهيم للدرس (map)
 ١٠. جدول يجمع القواعد أو المقارنات (table)
 ١١. «تذكّر أن…» بأهم النقاط (remember)
 ١٢. أسئلة تدرّب ذاتي (practice)، وإجاباتها في آخر الورقة ... "answers": true
 ١٣. مثال محلول من الكتاب (example)
 ١٤. خطأ شائع والصواب (mistake)
 ١٥. صورة من الكتاب (figure)
 ١٦. المفردات بالإنجليزية بجانب العربية (vocab)
 ١٧. صفحة واحدة فقط، أو صفحتان بتفاصيل أكثر"""


def build(d, pdf, out):
    st = {'theme': 'rich', 'columns': 2, 'boxed': True, 'student_line': True, 'answers': True, **(d.get('style') or {})}
    lang = 'en' if d.get('lang') == 'en' else 'ar'
    dk = Deck(d, pdf); dk.out = out          # لقصّ صور الكتاب بالطريقة نفسها
    acc, soft = ACCENT.get(d.get('subject', 'other'), ACCENT['other'])
    theme = st.get('theme', 'rich')
    if theme == 'plain':
        acc, soft = '#333C4A', '#F1F3F6'
    if st.get('accent'):
        acc = st['accent']
    L = {'ar': ('الإجابات', 'الاسم', 'الصف', 'التاريخ', 'الخطأ', 'الصواب', 'تذكّر أن', 'المفردات', 'انتبه: خطأ شائع', 'خريطة الدرس', 'تدرّب', 'ملخّص الدرس'),
         'en': ('Answers', 'Name', 'Class', 'Date', 'Wrong', 'Right', 'Remember', 'Vocabulary', 'Watch out: common mistake', 'Lesson map', 'Practice', 'Lesson summary')}[lang]
    blocks, answers = [], []
    for b in d.get('blocks', []):
        t = b.get('type'); h = f'<h2>{fmt(b["title"])}</h2>' if b.get('title') else ''
        if t == 'rule':
            blocks.append(f'<div class="blk rule">{h}<p>{fmt(b["text"])}</p></div>')
        elif t == 'points':
            blocks.append(f'<div class="blk pts">{h}<ul>' + ''.join(f'<li>{fmt(x)}</li>' for x in b['items']) + '</ul></div>')
        elif t == 'example':
            blocks.append(f'<div class="blk ex">{h}<p class="q">{fmt(b["question"])}</p><ol>' +
                          ''.join(f'<li>{fmt(x)}</li>' for x in b.get('steps', [])) + '</ol>' +
                          (f'<p class="ans">{fmt(b["answer"])}</p>' if b.get('answer') else '') + '</div>')
        elif t == 'table':
            blocks.append(f'<div class="blk tbl">{h}<table><tr>' + ''.join(f'<th>{fmt(x)}</th>' for x in b['head']) + '</tr>' +
                          ''.join('<tr>' + ''.join(f'<td>{fmt(c)}</td>' for c in r) + '</tr>' for r in b['rows']) + '</table></div>')
        elif t == 'vocab':
            blocks.append(f'<div class="blk vocb">{h or "<h2>" + L[7] + "</h2>"}<div class="voc">' +
                          ''.join(f'<b>{fmt(x["term"])}</b><span>{fmt(x.get("meaning", ""))}' + (f' <i>({fmt(x["en"])})</i>' if x.get('en') else '') + '</span>'
                                  for x in b['items']) + '</div></div>')
        elif t == 'remember':
            blocks.append(f'<div class="blk rem">{h or "<h2>" + L[6] + "</h2>"}<ul>' + ''.join(f'<li>{fmt(x)}</li>' for x in b['items']) + '</ul></div>')
        elif t == 'mistake':
            blocks.append(f'<div class="blk mist">{h or "<h2>" + L[8] + "</h2>"}<div class="w"><b>✘ {L[4]}:</b> {fmt(b["wrong"])}</div><div class="r"><b>✔ {L[5]}:</b> {fmt(b["right"])}</div></div>')
        elif t == 'map':
            items = b['items'][:8]
            pos = [(1, 1), (2, 1), (3, 1), (1, 2), (3, 2), (1, 3), (2, 3), (3, 3)]
            cells = ''.join(f'<div style="grid-column:{c};grid-row:{r}">{fmt(x)}</div>' for x, (c, r) in zip(items, pos))
            blocks.append(f'<div class="blk mapb">{h or "<h2>" + L[9] + "</h2>"}<div class="map"><div class="c">{fmt(b["center"])}</div>{cells}</div></div>')
        elif t == 'figure':
            blocks.append(f'<div class="blk fig">{h}{dk.figure(b["fig"]).replace(chr(34) + "fig" + chr(34), chr(34) + chr(34))}'
                          + (f'<p class="cap">{fmt(b["caption"])}</p>' if b.get('caption') else '') + '</div>')
        elif t == 'practice':
            qs = b['items'][:5]
            blocks.append(f'<div class="blk prac">{h or "<h2>" + L[10] + "</h2>"}<ol>' + ''.join(f'<li>{fmt(x["q"])}<span class="space"></span></li>' for x in qs) + '</ol></div>')
            answers += [x.get('a', '') for x in qs]
        else:
            warn(f'نوع غير معروف: {t} (انظر --types)')
    meta = ' · '.join(x for x in (d.get('subject_name'), d.get('grade'), d.get('pages')) if x)
    logo = f'<img alt="" src="{dk.image(st["logo"])}">' if st.get('logo') else ''
    who = ' · '.join(x for x in (st.get('teacher'), st.get('school')) if x)
    student = (f'<div class="who"><span>{L[1]}:</span><span>{L[2]}:</span><span>{L[3]}:</span></div>' if st.get('student_line') else '')
    ans = ''
    if answers and st.get('answers'):
        ans = f'<div class="answers"><div><b>{L[0]}:</b> ' + ' · '.join(f'{dk.num(i + 1)}) {fmt(a)}' for i, a in enumerate(answers)) + '</div></div>'
    cls = ' '.join(x for x in (('cols2' if int(st.get('columns', 1)) == 2 else ''), ('boxed' if st.get('boxed') else '')) if x)
    css = open(os.path.join(HERE, 'assets', 'fonts.css'), encoding='utf-8').read() + open(os.path.join(HERE, 'assets', 'summary.css'), encoding='utf-8').read()
    fs = min(max(float(st.get('font_scale', 1)), 0.9), 1.2)
    doc = f'''<!DOCTYPE html><html lang="{lang}" dir="{'ltr' if lang == 'en' else 'rtl'}" data-theme="{theme}" data-bw="{1 if st.get('bw') else 0}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(d.get("title", ""))}</title>
<style>{css}:root{{--acc:{acc};--acc-soft:{soft};--fs:{fs}}}</style></head><body><div class="sheet {cls}">
<header class="hd"><div><span class="kick">{L[11]}</span><h1>{fmt((d.get("code", "") + " " if d.get("code") else "") + d.get("title", ""))}</h1></div>
<div class="meta">{fmt(meta)}{"<br>" + fmt(who) if who else ""}</div>{logo}</header>{student}
<div class="body">{''.join(blocks)}</div>{ans}
</div></body></html>'''
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(doc)
    print(f'{len(blocks)} كتلة ← {out}')
    if not any(b.get('type') in ('rule', 'points', 'remember') for b in d.get('blocks', [])):
        warn('لا قاعدة ولا نقاط: الملخّص يحتاج خلاصة الدرس')


def main():
    ap = argparse.ArgumentParser(description='ملخّص الدرس للطالب')
    ap.add_argument('--data'); ap.add_argument('--pdf'); ap.add_argument('--out'); ap.add_argument('--style')
    ap.add_argument('--types', action='store_true'); ap.add_argument('--suggest', action='store_true')
    a = ap.parse_args()
    if a.types:
        print(TYPES); return
    if a.suggest:
        print(SUGGEST); return
    if not (a.data and a.out):
        ap.error('أعطِ --data و --out')
    d = json.load(open(a.data, encoding='utf-8'))
    if a.style and os.path.exists(a.style):
        d['style'] = {**(d.get('style') or {}), **json.load(open(a.style, encoding='utf-8'))}
    build(d, a.pdf, a.out)


if __name__ == '__main__':
    main()
