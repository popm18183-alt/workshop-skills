#!/usr/bin/env python3
# تنزيل كتب المنهج العُماني آلياً مع التحقّق — guides/SOURCES.md
#
#   python3 fetch_books.py --subject math --grade 7 --semester 2 --out books/math-7-2
#   python3 fetch_books.py --subject math --grade 7 --semester 2 --list          ← يعرض ما وُجد دون تنزيل
#   python3 fetch_books.py --url <رابط PDF أو Drive أو صفحة أفدني> --as guide --out books/math-7-2
#
# كتاب الطالب وكتاب النشاط: من بوابة الوزارة (رسمية). دليل المعلم: من أفدني (غير رسمي) بعد التحقّق من الطبعة.
# الناتج: student.pdf و activity.pdf و guide.pdf في مجلد --out، و sources.json، وصورة الغلاف وصفحة البيانات
# في <out>/_check/ ليطّلع عليها الوكيل (الطبعة والعام). إن فشل مصدر انتقل للتالي، وفي النهاية يطبع ما على
# المعلّم تنزيله بنفسه (الخطة البديلة) — لا يتوقّف أبداً بخطأٍ غامض.
import argparse, os, re, sys, html, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import http_get, download, is_pdf, open_pdf, render, save_json, log

MOE = 'https://home.moe.gov.om'
AFEDNE = 'https://om.afedne.com'
GRADE_AR = {1: 'الأول', 2: 'الثاني', 3: 'الثالث', 4: 'الرابع', 5: 'الخامس', 6: 'السادس', 7: 'السابع', 8: 'الثامن',
            9: 'التاسع', 10: 'العاشر', 11: 'الحادي عشر', 12: 'الثاني عشر'}
GRADE_SHORT = {1: 'أول', 2: 'ثاني', 3: 'ثالث', 4: 'رابع', 5: 'خامس', 6: 'سادس', 7: 'سابع', 8: 'ثامن', 9: 'تاسع', 10: 'عاشر',
               11: 'حادي عشر', 12: 'ثاني عشر'}
SUBJECTS = {  # الرمز ← كلمات اسم المادّة في البوابة وأفدني
    'math': ['الرياضيات'], 'science': ['العلوم'], 'arabic': ['لغتي الجميلة', 'اللغة العربية'],
    'english': ['اللغة الانجليزية', 'اللغة الإنجليزية'], 'social': ['الدراسات الاجتماعية'],
    'islamic': ['ديني قيمي', 'التربية الإسلامية'], 'it': ['تقنية المعلومات'], 'life': ['المهارات الحياتية'],
    'physics': ['الفيزياء'], 'chemistry': ['الكيمياء'], 'biology': ['الأحياء'],
}
SEM_AR = {1: ['الفصل الأول', 'الفصل الاول'], 2: ['الفصل الثاني']}
SEM_SHORT = {1: ['أول', 'الأول', 'الاول'], 2: ['ثاني', 'الثاني']}
SKIP = ['الإعاقة', 'الاعاقة', 'كتيب', 'برايل']


def links(page_html):
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page_html, re.S):
        yield m.group(1), re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))).strip()


def moe_books(subject, grade, sem):
    """يعيد {'student': url, 'activity': url} من بوابة الوزارة (بالبنية الجديدة؛ المنطق نفسه في crawl_moe.py)."""
    from crawl_moe import grade_urls, list_books, parse_title
    names = SUBJECTS.get(subject, [subject])
    gu = grade_urls()
    if grade not in gu:
        raise RuntimeError(f'لم أجد الصف {GRADE_AR[grade]} في البوابة')
    cands = []
    for u, t in list_books(gu[grade]).items():
        subj, s, kind, extra = parse_title(t)
        if any(w in t for w in SKIP + ['Story', 'السبورة']):
            continue
        if not any(n in subj or n in extra for n in names):
            continue
        if s not in (sem, None):
            continue
        cands.append((0 if s == sem else 1, kind, u, t))   # كتاب الفصل نفسه قبل كتاب السنة الكاملة
    cands.sort(key=lambda c: c[0])
    out = {}
    for _, kind, u, t in cands:
        if kind in out:
            log(f'البوابة: تُرك كتاب {kind} آخر ({t}); تحقّق بالغلاف أو استعمل catalog.json')
            continue
        m = re.search(r'(files/manaheg/[^"\'<>\s]+\.pdf)', http_get(u))
        if m:
            out[kind] = urllib.parse.urljoin(MOE + '/', m.group(1))
            log(f'البوابة: {kind} ← {out[kind]} ({t})')
    if not out:
        raise RuntimeError(f'لم أجد {names[0]} للصف {GRADE_AR[grade]} الفصل {sem}')
    return out


def afedne_guide(subject, grade, sem):
    """يبحث في أفدني عن دليل المعلم ويعيد قائمة مرشّحين [(العنوان، رابط الصفحة)] مرتّبة.
    بحث أفدني يطابق العبارة كاملة، فنبحث بـ«دليل المعلم» و«دليل معلم» ونصفّي العناوين بأنفسنا."""
    names = SUBJECTS.get(subject, [subject])
    found = []
    for q in ['دليل المعلم', 'دليل معلم']:
        for pg in range(1, 31):
            try:
                s = http_get(f'{AFEDNE}/library?search={urllib.parse.quote(q)}&page={pg}')
            except RuntimeError as e:
                log(e); break
            new = 0
            for href, text in links(s):
                if '/library/file/' in href and 'دليل' in text and all(href != h for _, h in found):
                    found.append((text, href)); new += 1
            if not new:
                break
    def has_grade(t):
        w = GRADE_SHORT[grade]
        for m in re.finditer(r'(?:ال)?' + w, t):
            after = t[m.end():m.end() + 4]
            if grade < 10 and 'عشر' in after:   # «الثاني» ليست «الثاني عشر»
                continue
            before = t[max(0, m.start() - 8):m.start()]
            if 'الفصل' in before or 'فصل' in before[-5:]:   # «الفصل الأول» ليست الصف الأول
                continue
            return True
        return False
    def score(t):
        sm = any(re.search(r'فصل\s*(?:ال)?' + w.replace('ال', '', 1), t) for w in SEM_SHORT[sem])
        other = any(re.search(r'فصل\s*(?:ال)?' + w.replace('ال', '', 1), t) for w in SEM_SHORT[3 - sem])
        subj = any(n.replace('ال', '', 1) in t for n in names)
        return (has_grade(t) and subj) * 4 + sm * 2 - other * 3
    found = [f for f in found if score(f[0]) >= 4]
    found.sort(key=lambda f: -score(f[0]))
    return found


def drive_id(text):
    m = re.search(r'(?:drive|docs)\.google\.com/(?:file/d/|u/\d/uc\?id=|uc\?id=|uc\?export=download&(?:amp;)?id=|open\?id=)([A-Za-z0-9_-]{20,})', text)
    return m.group(1) if m else None


def is_afedne(host):
    return host in ('afedne.com', 'www.afedne.com', 'om.afedne.com', 'afidni.com') or host.endswith('.afedne.com') or host.endswith('.afidni.com')


def resolve(url):
    """يحوّل رابط صفحة أفدني أو Drive إلى رابط تنزيل مباشر."""
    u = urllib.parse.urlparse(url)
    host = (u.hostname or '').lower()
    if is_afedne(host) and u.path.startswith('/library/file/'):
        if re.fullmatch(r'/library/file/\d+/?', u.path):   # الصفحة بلا «اسم» تعيد 404؛ أيّ اسم يكفي
            url = url.rstrip('/') + '/file'
        did = drive_id(http_get(url))
        if not did:
            raise RuntimeError('لم أجد رابط Drive في صفحة الملف')
        url = f'https://drive.google.com/file/d/{did}/view'
    did = drive_id(url)
    if did:
        return f'https://drive.usercontent.google.com/download?id={did}&export=download&confirm=t'
    return url


def drive_confirm_url(page):
    """صفحة Drive «لا يمكن فحص الملف بحثاً عن فيروسات»: نموذج إلى drive.usercontent.google.com/download
    بحقول مخفية (id، export، confirm، uuid…). يعيد رابط التنزيل المؤكَّد أو None."""
    m = re.search(r'<form[^>]+action="([^"]*drive\.usercontent\.google\.com/download[^"]*)"[^>]*>(.*?)</form>', page, re.S)
    if not m:
        return None
    fields = {}
    for inp in re.findall(r'<input[^>]*>', m.group(2)):
        n = re.search(r'name="([^"]+)"', inp); v = re.search(r'value="([^"]*)"', inp)
        if n:
            fields[n.group(1)] = html.unescape(v.group(1)) if v else ''
    if 'id' not in fields:
        return None
    return html.unescape(m.group(1)).split('?')[0] + '?' + urllib.parse.urlencode(fields)


def fetch_file(url, dest):
    """ينزّل الملف؛ إن أعاد Drive صفحة تأكيد بدل PDF، يقرأ نموذجها ويعيد المحاولة (حتى مرّتين)."""
    for _ in range(3):
        download(url, dest)
        if is_pdf(dest):
            return url
        with open(dest, 'rb') as f:
            head = f.read(400000).decode('utf-8', 'ignore')
        nxt = drive_confirm_url(head)
        if not nxt or nxt == url:
            break
        log(f'Drive: صفحة تأكيد (ملف كبير) ← إعادة المحاولة بـ {nxt}')
        url = nxt
    return url


def verify(path, kind, out):
    """يتحقّق أنه PDF سليم ويحفظ الغلاف وصفحة البيانات صوراً، ويعيد ملخّصاً."""
    if not is_pdf(path):
        raise RuntimeError('الملف المنزَّل ليس PDF (غالباً صفحة HTML أو تحذير Drive)')
    d = open_pdf(path)
    chk = os.path.join(out, '_check'); os.makedirs(chk, exist_ok=True)
    for i in range(min(3, d.page_count)):
        render(d[i], os.path.join(chk, f'{kind}_p{i + 1}.png'), dpi=60)
    head = ' '.join(d[i].get_text()[:400] for i in range(min(4, d.page_count)))
    ed = re.findall(r'(الطبعة[^\n]{0,40}|1[34]\d\d ?هـ|20[12]\d ?م)', head)
    return {'pages': d.page_count, 'size_mb': round(os.path.getsize(path) / 1e6, 1), 'edition_hints': ed[:4],
            'check_images': f'_check/{kind}_p1..3.png'}


def main():
    ap = argparse.ArgumentParser(description='تنزيل كتب المنهج العُماني')
    ap.add_argument('--subject', default='math'); ap.add_argument('--grade', type=int); ap.add_argument('--semester', type=int)
    ap.add_argument('--out', default='books'); ap.add_argument('--kinds', default='student,activity,guide')
    ap.add_argument('--list', action='store_true', help='اعرض ما وُجد دون تنزيل')
    ap.add_argument('--url', help='رابط مباشر (PDF أو Drive أو صفحة أفدني)'); ap.add_argument('--as', dest='as_kind', default='guide')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    srcp = os.path.join(a.out, 'sources.json')
    sources = __import__('json').load(open(srcp, encoding='utf-8')) if os.path.exists(srcp) else {}
    todo = {}
    if a.url:
        todo[a.as_kind] = [a.url]
    else:
        if not (a.grade and a.semester):
            ap.error('حدّد --grade و --semester (أو --url)')
        kinds = a.kinds.split(',')
        if {'student', 'activity'} & set(kinds):
            try:
                for k, u in moe_books(a.subject, a.grade, a.semester).items():
                    if k in kinds:
                        todo[k] = [u]
            except RuntimeError as e:
                log('البوابة:', e)
        if 'guide' in kinds:
            cands = afedne_guide(a.subject, a.grade, a.semester)
            for t, h in cands[:5]:
                log(f'أفدني (مرشّح): {t} ← {h}')
            if cands:
                todo['guide'] = [h for _, h in cands[:3]]
    if a.list:
        print(__import__('json').dumps(todo, ensure_ascii=False, indent=1)); return
    missing = []
    for kind in a.kinds.split(',') if not a.url else [a.as_kind]:
        dest = os.path.join(a.out, f'{kind}.pdf')
        if os.path.exists(dest) and is_pdf(dest):
            log(f'{kind}: موجود مسبقاً ← {dest}'); continue
        ok = False
        for u in todo.get(kind, []):
            try:
                du = resolve(u)
                log(f'{kind}: تنزيل {du}')
                du = fetch_file(du, dest)
                info = verify(dest, kind, a.out)
                sources[kind] = {'url': u, 'download': du, **info}
                log(f'{kind}: ✔ {info["pages"]} صفحة، {info["size_mb"]} م.ب، الطبعة: {info["edition_hints"] or "اقرأها من صور _check"}')
                ok = True; break
            except Exception as e:
                log(f'{kind}: ✘ {e}')
                if os.path.exists(dest) and not is_pdf(dest):
                    os.remove(dest)
        if not ok:
            missing.append(kind)
    save_json(sources, srcp)
    if missing:
        names = {'student': 'كتاب الطالب', 'activity': 'كتاب النشاط', 'guide': 'دليل المعلم'}
        print('\nالخطة البديلة — اطلب من المعلّم وضع هذه الملفات بنفسه في ' + a.out + ':')
        for k in missing:
            print(f'  - {names.get(k, k)} ← {k}.pdf (أو أرفق صفحات الدرس فقط)')
    print('\nتحقّق الآن من الطبعة والعام في صور ' + os.path.join(a.out, '_check') + ' وفق guides/SOURCES.md.')


if __name__ == '__main__':
    main()
