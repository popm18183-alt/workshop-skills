#!/usr/bin/env python3
# مسح بوابة وزارة التربية والتعليم: كل كتب صفوف معيّنة مع روابط PDF المباشرة.
#
#   python3 crawl_moe.py --grades 10,11,12 --out moe_books.json
#   python3 crawl_moe.py --grades 10 --semester 1 --out moe_g10_s1.json
#
# بنية البوابة (تحقّق ٢٠٢٦-١١-٢٧): صفحة الصف ar/manaheg/<id> (مقسّمة صفحات /page/N) تسرد الكتب بروابط
# ar/manaheg/<قسم>/show/<id> وعنوانها «المادة - النوع - الصف - الفصل»، وصفحة الكتاب فيها الملف files/manaheg/<اسم>.pdf
import argparse, os, re, sys, html, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import http_get, log, save_json

MOE = 'https://home.moe.gov.om'
GRADE_AR = {1: 'الأول', 2: 'الثاني', 3: 'الثالث', 4: 'الرابع', 5: 'الخامس', 6: 'السادس', 7: 'السابع', 8: 'الثامن',
            9: 'التاسع', 10: 'العاشر', 11: 'الحادي عشر', 12: 'الثاني عشر'}
SKIP = ['الإعاقة', 'الاعاقة', 'برايل', 'كتيب', 'كتيّب', 'سمعية', 'بصرية']


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def grade_urls():
    home = http_get(MOE + '/ar/manaheg')
    out = {}
    for m in re.finditer(r'<a[^>]+href="([^"]*manaheg/\d+)"[^>]*>(.*?)</a>', home, re.S):
        name = re.sub(r'\s*\d+\s*(كتاب|كتب|كتابان).*$', '', clean(m.group(2))).replace('الصف ', '').strip()
        for g, n in GRADE_AR.items():
            if name == n:
                out[g] = urllib.parse.urljoin(MOE + '/', m.group(1))
    return out


def list_books(gurl):
    books, n = {}, 1
    while n < 30:
        page = http_get(gurl if n == 1 else f'{gurl}/page/{n}')
        new = 0
        for m in re.finditer(r'<a[^>]+href="([^"]*manaheg/\d+/show/\d+)"[^>]*>(.*?)</a>', page, re.S):
            u = urllib.parse.urljoin(MOE + '/', m.group(1))
            t = re.sub(r'\s*(تحميل)?\s*\d+\s*مشاهدة\s*$', '', clean(m.group(2))).replace(' تحميل', '').strip()
            if u not in books:
                books[u] = t; new += 1
        if not new:
            break
        n += 1
    return books


def parse_title(t):
    parts = [p.strip() for p in t.split(' - ')]
    sem = 1 if 'الفصل الأول' in t else 2 if 'الفصل الثاني' in t else None
    kind = 'activity' if ('النشاط' in t or 'Skills Book' in t or 'Workbook' in t or 'Activity' in t) else 'student'
    subject = parts[0]
    extra = [p for p in parts[1:] if not p.startswith('الصف') and not p.startswith('الفصل')]
    return subject, sem, kind, ' - '.join(extra)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--grades', default='10,11,12'); ap.add_argument('--semester', type=int)
    ap.add_argument('--out', default='moe_books.json')
    a = ap.parse_args()
    gu = grade_urls()
    res = []
    for g in [int(x) for x in a.grades.split(',')]:
        if g not in gu:
            log(f'لم أجد الصف {g}'); continue
        for u, t in list_books(gu[g]).items():
            subject, sem, kind, extra = parse_title(t)
            if a.semester and sem not in (a.semester, None):
                continue
            pdf = re.search(r'(files/manaheg/[^"\'<>\s]+\.pdf)', http_get(u))
            e = {'grade': g, 'semester': sem, 'subject': subject, 'kind': kind, 'variant': extra, 'title': t,
                 'page': u, 'pdf': urllib.parse.urljoin(MOE + '/', pdf.group(1)) if pdf else None,
                 'skip': any(w in t for w in SKIP)}
            res.append(e)
            log(f"{g} ف{sem or '-'} | {subject} | {kind} | {extra} | {e['pdf'].rsplit('/', 1)[-1] if e['pdf'] else '✘'}")
    save_json(res, a.out)
    print(f'{len(res)} كتاباً ← {a.out}')


if __name__ == '__main__':
    main()
