#!/usr/bin/env python3
# اللعبة التعليمية: ملف HTML واحد يعمل دون إنترنت، من أسئلة الدرس في ملف JSON.
#
#   python3 build_game.py --data لعبة.json [--style "<مهارة المعلّم>/لمسات-اللعبة.json"] --out "<مجلد الدرس>/اللعبة.html"
#   python3 build_game.py --suggest      ← تحسينات جاهزة يختار منها المعلّم
#
# النسخة الأولى بسيطة عمداً: لوحة أسئلة مرقّمة بين فريقين، بلا مؤقّت ولا أصوات ولا ألوان، ليضيف المعلّم لمساته.
# JSON: {"lang","subject","subject_name","grade","code","title",
#        "questions":[{"q":"…","choices":["…","…","…"],"answer":0,"hard":false,"points":1} أو {"q":"…","answer":"نص الإجابة"} …],
#        "style":{"mode":"teams|wheel|ladder","teams":2,"team_names":[…],"team_colors":[…],"timer":30,"double_hard":true,
#                 "sounds":true,"celebrate":true,"theme":"plain|color|dark","accent":"#…","font_scale":1.1}}
# الأسئلة من تمارين الكتابين وأمثلة الدرس فقط (٦ إلى ١٦ سؤالاً)، والتنسيق داخلها كما في العرض: س^{٢}، [[بسط/مقام]]، <<H_{2}O>>.
import argparse, html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_deck import fmt, ACCENT, warn

HERE = os.path.dirname(os.path.abspath(__file__))
SUGGEST = """تحسينات جاهزة للعبة (يختار المعلّم منها، وتُحفظ لمساته لكل دروسه):
نوع اللعبة
  ١. عجلة دوّارة تختار السؤال ............................. "mode": "wheel"
  ٢. «من سيربح»: سلّم أسئلة متدرّجة لطالب أو فريق ......... "mode": "ladder"
الفرق
  ٣. ٣ أو ٤ فرق ........................................... "teams": 3
  ٤. أسماء الفرق (مثل أسماء علماء أو مدن عُمانية) ......... "team_names": […]
  ٥. ألوان الفرق ........................................... "team_colors": […]
الإثارة
  ٦. مؤقّت لكل سؤال (اذكر الثواني) ......................... "timer": 30
  ٧. نقاط مضاعفة للأسئلة الصعبة ............................ "double_hard": true
  ٨. أصوات للإجابة والمؤقّت ................................ "sounds": true
  ٩. احتفال للإجابة الصحيحة وللفائز ........................ "celebrate": true
الشكل
 ١٠. ألوان المادة، أو لون تختاره، أو خلفية داكنة ........... "theme", "accent"
 ١١. تكبير الخط ............................................ "font_scale": 1.15
المحتوى (لهذا الدرس أو قاعدة لكل الدروس)
 ١٢. أسئلة أكثر أو أقل، أو أسئلة اختيار بدل الأسئلة المفتوحة
 ١٣. أسئلة صعبة من تمارين «المتميّزين» في الكتاب"""


def build(d, out):
    st = dict(d.get('style') or {})
    st.setdefault('mode', 'teams'); st.setdefault('teams', 2); st.setdefault('theme', 'plain')
    st['teams'] = min(max(int(st['teams']), 1), 4)
    lang = 'en' if d.get('lang') == 'en' else 'ar'
    qs = []
    for i, q in enumerate(d.get('questions', [])):
        item = {'q': fmt(q['q']), 'hard': bool(q.get('hard')), 'points': int(q.get('points', 1))}
        if q.get('choices'):
            ch = q['choices'][:4]
            a = int(q.get('answer', 0))
            if not 0 <= a < len(ch):
                warn(f'السؤال {i + 1}: رقم الإجابة خارج الاختيارات'); a = 0
            item.update(choices=[fmt(c) for c in ch], answer=a)
        else:
            item['answer'] = fmt(q.get('answer', ''))
        qs.append(item)
    if not 4 <= len(qs) <= 20:
        warn(f'عدد الأسئلة {len(qs)}: الأنسب ٦ إلى ١٦')
    acc = ACCENT.get(d.get('subject', 'other'), ACCENT['other'])[0] if st['theme'] != 'plain' else '#4A5568'
    acc = st.get('accent', acc)
    fs = min(max(float(st.get('font_scale', 1)), 1.0), 1.3)
    data = json.dumps({'lang': lang, 'style': st, 'questions': qs}, ensure_ascii=False).replace('</', '<\\/')
    css = open(os.path.join(HERE, 'assets', 'fonts.css'), encoding='utf-8').read() + open(os.path.join(HERE, 'assets', 'game.css'), encoding='utf-8').read()
    js = open(os.path.join(HERE, 'assets', 'game.js'), encoding='utf-8').read()
    U = {'ar': ('أظهر الإجابة', '✔ صحيح', '✘ خطأ', 'التالي', 'العب من جديد', 'ابدأ السؤال'),
         'en': ('Show answer', '✔ Correct', '✘ Wrong', 'Next', 'Play again', 'Start question')}[lang]
    sub = ' · '.join(x for x in (d.get('subject_name'), d.get('grade')) if x)
    doc = f'''<!DOCTYPE html><html lang="{lang}" dir="{'ltr' if lang == 'en' else 'rtl'}" data-theme="{st['theme']}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(d.get("title", ""))}</title>
<style>{css}:root{{--acc:{acc};--fs:{fs}}}</style></head><body>
<div id="stage"><div class="hd"><div><div class="ttl">{fmt((d.get("code", "") + " " if d.get("code") else "") + d.get("title", ""))}</div><div class="sub">{fmt(sub)}</div></div>
<div class="teams" id="teams"></div></div>
<div class="board" id="board" hidden></div>
<div class="wheelwrap" id="wheelwrap" hidden><div style="position:relative"><div class="pointer"></div><div class="wheel" id="wheel"></div></div><button class="spin" id="spin"></button></div>
<div class="ladwrap" id="ladwrap" hidden><div class="ladder" id="ladder"></div><div class="ladgo"><button class="spin" id="ladgo">{U[5]}</button></div></div>
</div>
<div class="modal" id="modal"><div class="qbox"><div class="qtop"><span id="qno"></span><span class="clock" id="clock"></span></div>
<div class="qtext" id="qtext"></div><div class="chs" id="chs"></div><div class="ans" id="ans"></div>
<div class="acts"><button id="show">{U[0]}</button><button class="yes" id="yes" hidden>{U[1]}</button><button class="no" id="no" hidden>{U[2]}</button><button class="go" id="next" hidden>{U[3]}</button></div></div></div>
<div class="win" id="win"><h2 id="wtitle"></h2><p id="wtext"></p><button id="again">{U[4]}</button></div>
<canvas id="fx"></canvas><script>window.GAME={data};</script><script>{js}</script></body></html>'''
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(doc)
    print(f'{len(qs)} سؤالاً · نوع اللعبة: {st["mode"]} ← {out}')


def main():
    ap = argparse.ArgumentParser(description='اللعبة التعليمية')
    ap.add_argument('--data'); ap.add_argument('--out'); ap.add_argument('--style'); ap.add_argument('--suggest', action='store_true')
    a = ap.parse_args()
    if a.suggest:
        print(SUGGEST); return
    if not (a.data and a.out):
        ap.error('أعطِ --data و --out')
    d = json.load(open(a.data, encoding='utf-8'))
    if a.style and os.path.exists(a.style):
        d['style'] = {**(d.get('style') or {}), **json.load(open(a.style, encoding='utf-8'))}
    build(d, a.out)


if __name__ == '__main__':
    main()
