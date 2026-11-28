#!/usr/bin/env python3
# العرض التفاعلي المعتمد في المعهد: يولّد ملف HTML واحداً يعمل بلا إنترنت من ملف JSON، بتصميم ثابت لكل المواد.
#
#   python3 build_deck.py --data عرض.json --pdf "<مجلد الدرس>/صفحات-الدرس.pdf" --out "<مجلد الدرس>/العرض التفاعلي.html"
#   python3 build_deck.py --grid "<مجلد الدرس>/صفحات-الدرس.pdf" --page 3 --out شبكة.png   ← شبكة نسب مئوية لاختيار حدود صورة
#   python3 build_deck.py --types                                                            ← أنواع الشرائح وحقولها
#   python3 build_deck.py --suggest                                                          ← تحسينات جاهزة يختار منها المعلّم
#   ... --style "<مهارة المعلّم>/لمسات-العرض.json"                                          ← لمسات المعلّم المحفوظة
#
# النسخة الأولى غنيّة جاهزة: شريط وعناوين بلون المادة، وأصوات واحتفال عند الإجابة، وسؤال تفاعلي لكل قسم.
# ولمسات المعلّم (اسمه ومدرسته وشعارها، والمؤقّت، واختيار طالب عشوائي، والخط، وخلفية داكنة…) تُحفظ في ملف
# واحد وتُطبَّق على كل دروسه. "theme": "plain" يعطي نسخة بيضاء بسيطة، و"sounds": false يوقف الأصوات. لوحة ١٦٠٠×٩٠٠ تملأ الشاشة، وخط Readex Pro مضمَّن، واتجاه عربي أو إنجليزي بحسب "lang".
#
# JSON:
# {
#  "lang": "ar" | "en",  "subject": "math|physics|chemistry|biology|science|arabic|english|islamic|social|it|other",
#  "subject_name": "الرياضيات الأساسية", "grade": "الحادي عشر", "code": "١-١", "title": "…", "pages": "كتاب الطالب ص ١٩–٢٤",
#  "slides": [ {"type": "…", …, "note": "ملاحظة للمعلّم (تظهر بالزر N فقط)"} ]
# }
# "style" (أو ملف --style، وهو الأولى): لمسات المعلّم، كلها اختيارية:
#   {"theme": "plain|color|dark", "accent": "#1F5FAD", "font_scale": 1.0–1.3, "school": "…", "teacher": "أ. …",
#    "logo": "<مسار صورة>", "sounds": true, "celebrate": true, "timer": 5, "picker": 30, "progress": true}
# الغلاف يُبنى تلقائياً من الرأس. تنسيق داخل النصوص: **غامق** · ==تظليل== · x^{2} · H_{2}O · [[بسط/مقام]] كسر · <<نص من اليسار لليمين>>
# لا تكتب الكسر بشرطة مائلة «٩/٢» ولا «٩⁄٢»: تنعكس في النص العربي. اكتبه [[٩/٢]].
import argparse, base64, html, io, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, 'assets')
ACCENT = {'math': ('#1F5FAD', '#E6EEF8'), 'physics': ('#5B3A9C', '#EEE9F7'), 'chemistry': ('#0E7C86', '#E2F3F4'),
          'biology': ('#2E7D4F', '#E6F3EB'), 'science': ('#2E7D4F', '#E6F3EB'), 'arabic': ('#9B2C2C', '#F7E9E9'),
          'english': ('#B3541E', '#FBEEE6'), 'islamic': ('#7A5C12', '#F5EFDF'), 'social': ('#7B4B2A', '#F3EBE4'),
          'it': ('#3B4A63', '#E9ECF2'), 'other': ('#16325C', '#E6EBF3')}
UI = {'ar': {'goals': 'في نهاية هذا الدرس سأكون قادراً على أن:', 'vocab': 'المفردات', 'example': 'مثال',
             'answer': 'الإجابة', 'show': '👆 اضغط لإظهار الإجابة', 'mistake': 'انتبه: خطأ شائع', 'wrong': '✘ خطأ',
             'right': '✔ الصواب', 'quiz': 'سؤال', 'exit': 'بطاقة الخروج', 'answers': '👆 الإجابات', 'hw': 'الواجب المنزلي',
             'summary': 'الخلاصة', 'section': 'القسم', 'menu': 'فهرس العرض', 'notes': 'ملاحظات المعلّم (N)', 'cover': 'الغلاف',
             'prev': 'السابق', 'next': 'التالي', 'full': 'ملء الشاشة', 'letters': 'أبجد'},
      'en': {'goals': 'By the end of this lesson, I will be able to:', 'vocab': 'Key vocabulary', 'example': 'Example',
             'answer': 'Answer', 'show': '👆 Tap to show the answer', 'mistake': 'Watch out: common mistake', 'wrong': '✘ Wrong',
             'right': '✔ Right', 'quiz': 'Question', 'exit': 'Exit ticket', 'answers': '👆 Answers', 'hw': 'Homework',
             'summary': 'Summary', 'section': 'Section', 'menu': 'Contents', 'notes': 'Teacher notes (N)', 'cover': 'Cover',
             'prev': 'Previous', 'next': 'Next', 'full': 'Full screen', 'letters': 'ABCD'}}
LETTERS_AR = ['أ', 'ب', 'جـ', 'د']
LIMITS = {'goals': ('items', 5), 'points': ('items', 4), 'summary': ('items', 5), 'homework': ('items', 3),
          'example': ('steps', 4), 'exit': ('qs', 3), 'vocab': ('items', 4), 'figure': ('items', 3)}
TYPES = '''goals      {"items": [...≤5]}                                 الأهداف (من دليل المعلّم)
vocab      {"items": [{"term","meaning","en"?} …≤4]}           المفردات (en: المقابل الإنجليزي إن وُجد في الكتاب)
section    {"title","sub"?}                                   عنوان قسم (يظهر في الفهرس)
points     {"title","items": [...≤4],"ref"?}                  نقاط تظهر بالتتابع
definition {"term","text","ref"?}                             تعريف أو قاعدة
example    {"title"?,"question","steps":[...≤4],"answer"?,"ref"?,"fig"?}   مثال محلول: الخطوات بالتتابع، والإجابة بضغطة
figure     {"title","fig":{"page","box":[يسار,أعلى,يمين,أسفل]},"caption"?,"items"?:[...≤3]}   صورة من صفحات الدرس
table      {"title","head":[...],"rows":[[...]…≤6],"reveal"?:true}   جدول (reveal: صفوف بالتتابع)
compare    {"title","a":{"title","items"},"b":{"title","items"}}     مقارنة بين أمرين
mistake    {"title"?,"wrong","right","why"}                    خطأ شائع (من دليل المعلّم)
quiz       {"q","choices":[2–4],"ok": رقم الصحيح من ٠,"why"}  سؤال اختيار تفاعلي
exit       {"title"?,"qs":[...≤3],"answers":[...]}             بطاقة خروج
homework   {"items":[...≤3]}                                  الواجب (بأرقام التمارين والصفحات)
summary    {"items":[...≤5]}                                  الخلاصة
كل شريحة تقبل "note" (ملاحظة للمعلّم) و"title" (عدا section/quiz).'''

SUGGEST = """تحسينات جاهزة للعرض التفاعلي (يختار المعلّم منها، وتُحفظ لمساته لكل دروسه):
الشكل
  ١. نسخة بيضاء هادئة بدل ألوان المادة ...................... "theme": "plain"
  ٢. لون تختاره أنت (اذكر اللون) ........................... "accent": "#…"
  ٣. خلفية داكنة مريحة للعرض في قاعة مضيئة .............. "theme": "dark"
  ٤. تكبير الخط ليُقرأ من آخر الصف ......................... "font_scale": 1.15
  ٥. اسمك واسم مدرستك في الغلاف .......................... "teacher", "school"
  ٦. شعار المدرسة في الغلاف والشريط العلوي (أرفق الصورة) .. "logo"
أدوات الحصة
  ٧. مؤقّت للتمارين (اذكر الدقائق) ......................... "timer": 5
  ٨. زرّ لاختيار طالب عشوائي (اذكر عدد الطلاب) ............. "picker": 30
  ٩. إيقاف الأصوات أو الاحتفال ............................ "sounds": false
 ١٠. اختيار طالب عشوائي مع اسم الصف ...................... "picker": 30
 ١١. شريط تقدّم أسفل الشرائح .............................. "progress": true
المحتوى (يُطلب لهذا الدرس أو كقاعدة لكل الدروس)
 ١٢. سؤالان تفاعليان لكل قسم بدل سؤال واحد
 ١٣. شريحة نقاش: سؤال مفتوح يربط الدرس بحياة الطالب
 ١٤. مثال إضافي محلول من تمارين الكتاب
 ١٥. شريحة نشاط جماعي من كتاب النشاط
 ١٦. المفردات بالإنجليزية بجانب العربية (إن كانت في الكتاب)
 ١٧. ملاحظات للمعلّم على الشرائح (تظهر بالزر N)
 ١٨. بطاقة خروج أطول (٣ أسئلة) أو خلاصة بنقاط أقل"""


def warn(msg):
    print('تنبيه:', msg)


def fmt(t):
    """نص آمن مع تنسيق خفيف."""
    t = html.escape(str(t), quote=False)
    t = re.sub(r'&lt;&lt;(.+?)&gt;&gt;', r'<span class="ltr">\1</span>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'==(.+?)==', r'<span class="hl">\1</span>', t)
    t = re.sub(r'\^\{(.+?)\}', r'<sup>\1</sup>', t)
    t = re.sub(r'_\{(.+?)\}', r'<sub>\1</sub>', t)
    t = re.sub(r'\[\[(.+?)/(.+?)\]\]', r'<span class="fr"><span>\1</span><span>\2</span></span>', t)
    return t


class Deck:
    def __init__(self, d, pdf):
        self.d, self.pdf = d, pdf
        self.lang = 'en' if d.get('lang') == 'en' else 'ar'
        self.u = UI[self.lang]
        self.slides, self.menu = [], []
        self.style = {'theme': 'color', 'sounds': True, 'celebrate': True, **(d.get('style') or {})}

    def image(self, path):
        try:
            from PIL import Image
            im = Image.open(path); im.thumbnail((600, 600))
            buf = io.BytesIO(); im.save(buf, 'PNG'); return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
        except Exception as e:
            warn(f'تعذّرت قراءة الشعار {path}: {e}'); return ''

    def note(self, s):
        return f'<aside class="tnote">{fmt(s["note"])}</aside>' if s.get('note') else ''

    def kicker(self, s, label):
        ref = f'<span class="ref">📘 {fmt(s["ref"])}</span>' if s.get('ref') else ''
        return f'<div class="kicker">{label}{ref}</div>' if (label or ref) else ''

    def add(self, inner, cls='', s=None):
        lg = f'<img class="tlogo" alt="" src="{self.logo}">' if getattr(self, 'logo', '') else ''
        top = (f'<div class="top"><span>{lg}{fmt(self.d.get("subject_name", ""))} · {fmt(self.d.get("grade", ""))}</span>'
               f'<span class="code">{fmt(self.d.get("code", ""))} {fmt(self.d.get("title", ""))}</span></div>') if cls != 'cover' else ''
        self.slides.append(f'<section class="slide {cls}">{top}{inner}{self.note(s or {})}<div class="bar"><i></i></div></section>')

    def pts(self, items, cls='pts', step=True):
        return f'<ul class="{cls}">' + ''.join(
            f'<li class="{"st" if step else ""}"><span class="n">{self.num(i + 1)}</span><span>{fmt(x)}</span></li>'
            for i, x in enumerate(items)) + '</ul>'

    def num(self, n):
        return str(n) if self.lang == 'en' else str(n).translate(str.maketrans('0123456789', '٠١٢٣٤٥٦٧٨٩'))

    def figure(self, f):
        if not self.pdf:
            warn('شريحة فيها صورة بلا --pdf'); return ''
        page, box = int(f['page']), f.get('box', [0, 0, 100, 100])
        from PIL import Image
        tmp = os.path.join(os.path.dirname(os.path.abspath(self.out)), '.fig_tmp')
        try:   # الصفحة كاملة بالأداة نفسها التي ترسم الشبكة، ثم القصّ بالنسب: الحدود تطابق الشبكة تماماً
            subprocess.run(['pdftoppm', '-r', '160', '-f', str(page), '-l', str(page), '-png', '-singlefile', self.pdf, tmp], check=True)
            im = Image.open(tmp + '.png').convert('RGB')
        except Exception as e:
            warn(f'تعذّر رسم الصفحة {page}: {e}'); return ''
        finally:
            if os.path.exists(tmp + '.png'):
                os.remove(tmp + '.png')
        W, H = im.size
        im = im.crop((int(W * box[0] / 100), int(H * box[1] / 100), int(W * box[2] / 100), int(H * box[3] / 100)))
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=82); data = buf.getvalue()
        alt = html.escape(f.get('alt', ''))
        return f'<div class="fig"><img alt="{alt}" src="data:image/jpeg;base64,{base64.b64encode(data).decode()}"></div>'

    def build(self, out):
        self.out = out
        d, u = self.d, self.u
        meta = ''.join(f'<span>{fmt(x)}</span>' for x in (d.get('subject_name'), d.get('grade'), d.get('pages')) if x)
        st = self.style
        who = ' · '.join(x for x in (st.get('teacher'), st.get('school')) if x)
        self.logo = self.image(st['logo']) if st.get('logo') else ''
        self.add(f'<div class="stripe"></div>' + (f'<img class="logo" alt="" src="{self.logo}">' if self.logo else '')
                 + f'<div class="meta">{meta}</div>'
                 f'<h1>{fmt((d.get("code", "") + " " if d.get("code") else "") + d.get("title", ""))}</h1>'
                 + (f'<p class="school">{fmt(who)}</p>' if who else ''), 'cover')
        self.menu.append((0, u['cover']))
        secn = 0
        for s in d.get('slides', []):
            t = s.get('type')
            if t in LIMITS:
                k, mx = LIMITS[t]
                if len(s.get(k, [])) > mx:
                    warn(f'«{t}» فيها {len(s[k])} عناصر، والحد {mx}: قسّمها على شريحتين')
            if re.search(r'[٠-٩0-9]\s*[/⁄]\s*[٠-٩0-9]', json.dumps(s, ensure_ascii=False).replace('[[', '').replace(']]', '§')) and '[[' not in json.dumps(s, ensure_ascii=False):
                warn(f'كسر بشرطة مائلة في «{t}»: اكتبه [[بسط/مقام]]')
            for v in re.findall(r'"([^"]{230,})"', json.dumps(s, ensure_ascii=False)):
                warn(f'نص طويل في «{t}» ({len(v)} حرفاً): اختصره أو قسّمه'); break
            title = f'<h2>{fmt(s["title"])}</h2>' if s.get('title') and t not in ('section', 'quiz') else ''
            if t == 'goals':
                self.add(f'<div class="kicker">🎯</div><h2>{u["goals"]}</h2><div class="body">{self.pts(s["items"])}</div>', '', s)
            elif t == 'vocab':
                cards = ''.join(f'<div class="v st"><div class="w">{fmt(x["term"])}</div>'
                                + (f'<div class="en">{fmt(x["en"])}</div>' if x.get('en') else '')
                                + f'<div class="m">{fmt(x.get("meaning", ""))}</div></div>' for x in s['items'])
                self.add(f'{self.kicker(s, "📖 " + u["vocab"])}{title or "<h2>" + u["vocab"] + "</h2>"}<div class="body"><div class="vocab">{cards}</div></div>', '', s)
            elif t == 'section':
                secn += 1
                self.menu.append((len(self.slides), s['title']))
                self.add(f'<div class="num">{u["section"]} {self.num(secn)}</div><h2>{fmt(s["title"])}</h2>'
                         + (f'<p class="sub">{fmt(s["sub"])}</p>' if s.get('sub') else ''), 'sec', s)
            elif t == 'points':
                self.add(f'{self.kicker(s, "")}{title}<div class="body">{self.pts(s["items"])}</div>', '', s)
            elif t == 'definition':
                self.add(f'{self.kicker(s, "")}{title}<div class="body"><div class="card def"><div class="term">{fmt(s["term"])}</div>'
                         f'<p>{fmt(s["text"])}</p></div></div>', '', s)
            elif t == 'example':
                steps = ''.join(f'<div class="s st"><i>{self.num(i + 1)}</i><span>{fmt(x)}</span></div>' for i, x in enumerate(s.get('steps', [])))
                ans = (f'<button class="flip"><span class="tap">{u["show"]}</span><span class="hid">{fmt(s["answer"])}</span></button>'
                       if s.get('answer') else '')
                q = f'<div class="q-card">{fmt(s["question"])}</div>'
                left = f'{q}<div class="steps">{steps}</div>{ans}'
                body = (f'<div class="figrow"><div class="col">{left}</div>{self.figure(s["fig"])}</div>'
                        if s.get('fig') else left)
                self.add(f'{self.kicker(s, "✏️ " + u["example"])}{title}<div class="body">{body}</div>', '', s)
            elif t == 'figure':
                fig = self.figure(s['fig'])
                cap = f'<p class="cap">{fmt(s["caption"])}</p>' if s.get('caption') else ''
                if s.get('items'):
                    body = f'<div class="figrow"><div>{fig}{cap}</div><div class="col">{self.pts(s["items"])}</div></div>'
                else:
                    body = f'<div class="figrow only"><div>{fig}{cap}</div></div>'
                self.add(f'{self.kicker(s, "")}{title}<div class="body">{body}</div>', '', s)
            elif t == 'table':
                rc = 'st' if s.get('reveal') else ''
                rows = ''.join(f'<tr class="{rc}">' + ''.join(f'<td>{fmt(c)}</td>' for c in r) + '</tr>' for r in s['rows'])
                self.add(f'{self.kicker(s, "")}{title}<div class="body"><table class="t"><tr>'
                         + ''.join(f'<th>{fmt(h)}</th>' for h in s['head']) + f'</tr>{rows}</table></div>', '', s)
            elif t == 'compare':
                col = lambda c: (f'<div class="card st"><h3>{fmt(c["title"])}</h3><ul>'
                                 + ''.join(f'<li>{fmt(x)}</li>' for x in c.get('items', [])) + '</ul></div>')
                self.add(f'{self.kicker(s, "")}{title}<div class="body"><div class="two">{col(s["a"])}{col(s["b"])}</div></div>', '', s)
            elif t == 'mistake':
                self.add(f'<div class="kicker">⚠️ {u["mistake"]}</div>{title}<div class="body"><div class="mist">'
                         f'<div class="w"><div class="lab">{u["wrong"]}</div>{fmt(s["wrong"])}</div>'
                         f'<div class="r st"><div class="lab">{u["right"]}</div>{fmt(s["right"])}</div></div>'
                         + (f'<p class="why st">{fmt(s["why"])}</p>' if s.get('why') else '') + '</div>', '', s)
            elif t == 'quiz':
                letters = LETTERS_AR if self.lang == 'ar' else ['A', 'B', 'C', 'D']
                ch = ''.join(f'<button class="ch"><span class="l">{letters[i]}</span><span>{fmt(c)}</span></button>'
                             for i, c in enumerate(s['choices'][:4]))
                why = html.escape(re.sub(r'\*\*|==|<<|>>|\^\{|_\{|\}', '', s.get('why', '')))
                s2 = dict(s); s2.setdefault('note', f'{u["answer"]}: {s["choices"][s["ok"]]} — {s.get("why", "")}')
                self.add(f'<div class="kicker">❓ {u["quiz"]}</div><h2>{fmt(s["q"])}</h2><div class="body">'
                         f'<div class="q" data-ok="{int(s["ok"])}">{ch}</div><div class="fb" data-why="{why}"></div></div>', '', s2)
            elif t == 'exit':
                ans = '<br>'.join(f'{self.num(i + 1)}) {fmt(x)}' for i, x in enumerate(s.get('answers', [])))
                self.add(f'<div class="kicker">🎫 {u["exit"]}</div>{title or "<h2>" + u["exit"] + "</h2>"}<div class="body">'
                         f'{self.pts(s["qs"], "pts exit")}<button class="flip"><span class="tap">{u["answers"]}</span><span class="hid">{ans}</span></button></div>', '', s)
            elif t == 'homework':
                self.add(f'<div class="kicker">🏠</div><h2>{u["hw"]}</h2><div class="body">{self.pts(s["items"], step=False)}</div>', '', s)
            elif t == 'summary':
                self.add(f'<div class="kicker">⭐</div><h2>{fmt(s.get("title") or u["summary"])}</h2><div class="body">{self.pts(s["items"])}</div>', '', s)
            else:
                warn(f'نوع غير معروف: {t} (انظر --types)')
        st = self.style
        acc, soft = ACCENT.get(d.get('subject', 'other'), ACCENT['other'])
        if st.get('accent'):
            acc = st['accent']
        theme = st.get('theme', 'color')
        css = open(os.path.join(ASSETS, 'fonts.css'), encoding='utf-8').read() + open(os.path.join(ASSETS, 'deck.css'), encoding='utf-8').read()
        js = open(os.path.join(ASSETS, 'deck.js'), encoding='utf-8').read()
        menu = ''.join(f'<a href="#" data-i="{i}">{fmt(t)}</a>' for i, t in self.menu)
        dirn = 'ltr' if self.lang == 'en' else 'rtl'
        body_attrs = (' data-sounds="1"' if st.get('sounds') else '') + (' data-celebrate="1"' if st.get('celebrate') else '') + \
                     (' class="progress"' if st.get('progress') else '')
        tools = ''
        if st.get('timer'):
            tools += f'<button id="timerBtn" data-s="{int(float(st["timer"]) * 60)}"></button>'
        if st.get('picker'):
            tools += f'<button id="pickBtn" data-n="{int(st["picker"])}">🎲</button>'
        tools = f'<div class="tool">{tools}</div><div class="pick" id="pick"><b></b></div>' if tools else ''
        fs = min(max(float(st.get('font_scale', 1)), 1.0), 1.3)
        doc = f'''<!DOCTYPE html><html lang="{self.lang}" dir="{dirn}" data-theme="{theme}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(d.get("title", ""))}</title>
<style>{css}:root{{--acc:{acc};--acc-soft:{soft};--fs:{fs}}}</style></head><body{body_attrs}>
<div id="stage">{''.join(self.slides)}</div>
<nav class="ctl"><button id="mbtn" aria-label="{u['menu']}">☰</button><button id="fsbtn" aria-label="{u['full']}">⛶</button>
<button id="prev" aria-label="{u['prev']}">{'›' if dirn == 'rtl' else '‹'}</button><button id="next" aria-label="{u['next']}">{'‹' if dirn == 'rtl' else '›'}</button></nav>
<div class="menu" id="menu"><h3>{u['menu']}</h3>{menu}<h3> </h3><label class="sw"><input type="checkbox" id="notesT"> {u['notes']}</label></div>
{tools}<canvas id="fx"></canvas><script>{js}</script></body></html>'''
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        open(out, 'w', encoding='utf-8').write(doc)
        print(f'{len(self.slides)} شريحة · {len(self.menu) - 1} قسم ← {out}')
        if not any(s.get('type') == 'goals' for s in d.get('slides', [])):
            warn('لا شريحة أهداف')
        if not any(s.get('type') in ('quiz', 'exit') for s in d.get('slides', [])):
            warn('لا سؤال ولا بطاقة خروج')


def grid(pdf, page, out):
    """صورة الصفحة بشبكة نسب مئوية (كل ١٠٪) لاختيار حدود الصورة [يسار، أعلى، يمين، أسفل]."""
    from PIL import Image, ImageDraw
    base = out[:-4] if out.endswith('.png') else out
    subprocess.run(['pdftoppm', '-r', '80', '-f', str(page), '-l', str(page), '-png', '-singlefile', pdf, base], check=True)
    im = Image.open(base + '.png').convert('RGB'); dr = ImageDraw.Draw(im); W, H = im.size
    for k in range(1, 10):
        x, y = W * k // 10, H * k // 10
        dr.line([(x, 0), (x, H)], fill=(230, 60, 60), width=1); dr.line([(0, y), (W, y)], fill=(230, 60, 60), width=1)
        dr.text((x + 2, 2), str(k * 10), fill=(200, 0, 0)); dr.text((2, y + 2), str(k * 10), fill=(200, 0, 0))
    im.save(base + '.png'); print(base + '.png')


def main():
    ap = argparse.ArgumentParser(description='العرض التفاعلي المعتمد')
    ap.add_argument('--data'); ap.add_argument('--pdf'); ap.add_argument('--out')
    ap.add_argument('--grid'); ap.add_argument('--page', type=int, default=1); ap.add_argument('--types', action='store_true')
    ap.add_argument('--style'); ap.add_argument('--suggest', action='store_true')
    a = ap.parse_args()
    if a.types:
        print(TYPES); return
    if a.suggest:
        print(SUGGEST); return
    if a.grid:
        grid(a.grid, a.page, a.out or 'grid.png'); return
    if not (a.data and a.out):
        ap.error('أعطِ --data و --out')
    data = json.load(open(a.data, encoding='utf-8'))
    if a.style and os.path.exists(a.style):
        data['style'] = {**(data.get('style') or {}), **json.load(open(a.style, encoding='utf-8'))}
    Deck(data, a.pdf).build(a.out)


if __name__ == '__main__':
    main()
