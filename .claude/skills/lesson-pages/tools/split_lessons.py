#!/usr/bin/env python3
# تقطيع الكتب إلى ملف PDF واحد لكل درس: صفحات كتاب الطالب، ثم كتاب النشاط، ثم دليل المعلم وإجاباته.
#
#   python3 split_lessons.py --index <فهرس>.json --books <مجلد الكتب> --out <مجلد الدروس>
#   python3 split_lessons.py ... --only ١-١            ← درس واحد (للتجربة)
#   python3 split_lessons.py ... --check ١-١           ← صور أول صفحة من كل جزء في الدرس للتحقّق بالنظر
#
# الفهرس بالأرقام المطبوعة (guides/INDEXING.md). الفرق بين رقم PDF والمطبوع يُقرأ من <مجلد الكتب>/offsets.json
# (تكتبه auto_index.py) وإلا من pdf_offsets في الفهرس. الناتج لكل درس:
#   <out>/<الرمز> <العنوان>/صفحات-الدرس.pdf   (بفهرس داخلي: كتاب الطالب ص…، دليل المعلم ص…)
# و <out>/index.json و <out>/README.md (جدول الدروس).
import argparse, os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import open_pdf, save_json, log, to_ar, render

PARTS = [  # (الكتاب، حقل الصفحات في الفهرس، اسم الجزء)
    ('student', 'book_pages', 'كتاب الطالب'),
    ('activity', 'activity_printed_pages', 'كتاب النشاط'),
    ('guide', 'guide_pages', 'دليل المعلم'),
    ('guide', 'book_answers_guide_pages', 'دليل المعلم: إجابات كتاب الطالب'),
    ('guide', 'activity_answers_guide_pages', 'دليل المعلم: إجابات كتاب النشاط'),
]
ALIAS = {'student_book': 'student', 'teacher_guide': 'guide', 'activity_book': 'activity'}
FILE = 'صفحات-الدرس.pdf'


def load_offsets(books, idx):
    off, ranges = {}, {}
    p = os.path.join(books, 'offsets.json')
    if os.path.exists(p):
        for k, v in json.load(open(p, encoding='utf-8')).items():
            if k == '_ranges':
                ranges = {ALIAS.get(a, a): r for a, r in v.items()}
            elif v is not None:
                off[ALIAS.get(k, k)] = v
    for k, v in (idx.get('pdf_offsets') or idx.get('pdf_offsets_reference') or {}).items():
        off.setdefault(ALIAS.get(k, k), v)
    return off, ranges


def to_pdf(printed, kind, off, ranges):
    for r in ranges.get(kind, []):
        p = printed + r['offset']
        if r['from_pdf'] <= p <= r['to_pdf']:
            return p
    return printed + off.get(kind, 0)


def runs(nums):
    """[5,6,7,10] ← [(5,7),(10,10)]"""
    out = []
    for n in nums:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return [tuple(r) for r in out]


def show(pdf_path, pdf_no, out, dpi=60):
    """صورة صفحة للتحقّق بالنظر. poppler أولاً: MuPDF يعرض بعض الخطوط العربية في كتب الوزارة معكوسة الترتيب
    (الملف نفسه سليم، والعيب في العرض فقط)."""
    import shutil, subprocess
    if shutil.which('pdftoppm'):
        subprocess.run(['pdftoppm', '-r', str(dpi), '-f', str(pdf_no), '-l', str(pdf_no), '-png', '-singlefile',
                        pdf_path, out[:-4]], check=True)
        return out
    return render(open_pdf(pdf_path)[pdf_no - 1], out, dpi=dpi)


def folder_name(lesson):
    t = re.sub(r'[\\/:*?"<>|\n\r\t]', '', (lesson.get('title') or '')).strip()
    name = f"{lesson['code']} {t}".strip()
    return name[:70]


def rasterize(doc, dpi, quality, tmp):
    """يحوّل كل صفحة إلى صورة JPEG (بـ poppler، لأن MuPDF قد يعكس بعض الخطوط العربية). للكتب التي تثقلها الزخارف
    المتّجهية: الحجم ينزل نحو ٨٥٪، والنص المستخرج منها مشوّه أصلاً، والوكيل يقرأ الصفحات صوراً."""
    import subprocess, glob, pymupdf
    src = os.path.join(tmp, 'src.pdf'); doc.save(src)
    for f in glob.glob(os.path.join(tmp, 'pg-*.jpg')):
        os.remove(f)
    subprocess.run(['pdftoppm', '-r', str(dpi), '-jpeg', '-jpegopt', f'quality={quality},optimize=y', src,
                    os.path.join(tmp, 'pg')], check=True)
    out = pymupdf.open()
    for page, f in zip(doc, sorted(glob.glob(os.path.join(tmp, 'pg-*.jpg')))):
        p = out.new_page(width=page.rect.width, height=page.rect.height)
        p.insert_image(p.rect, filename=f)
    return out


def shrink(doc, dpi, quality):
    """يصغّر الصور داخل الملف ليبقى المستودع خفيفاً (إن دعمته نسخة PyMuPDF)."""
    try:
        doc.rewrite_images(dpi_threshold=dpi + 20, dpi_target=dpi, quality=quality)
    except Exception as e:
        log(f'(تصغير الصور غير متاح: {e})')


def main():
    ap = argparse.ArgumentParser(description='تقطيع الكتب إلى ملف لكل درس')
    ap.add_argument('--index', required=True); ap.add_argument('--books', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--only', help='رمز درس واحد'); ap.add_argument('--check', help='رمز درس: صور أول صفحة من كل جزء')
    ap.add_argument('--dpi', type=int, default=110); ap.add_argument('--quality', type=int, default=60)
    ap.add_argument('--raster', type=int, metavar='DPI', help='حوّل الصفحات إلى صور بهذه الدقة (مثل 130) لكتب ثقيلة الزخارف')
    a = ap.parse_args()

    idx = json.load(open(a.index, encoding='utf-8'))
    off, ranges = load_offsets(a.books, idx)
    docs = {}
    for k in ('student', 'activity', 'guide'):
        f = os.path.join(a.books, f'{k}.pdf')
        if os.path.exists(f):
            docs[k] = open_pdf(f)
    if not docs:
        sys.exit(f'لا توجد كتب (student.pdf / guide.pdf / activity.pdf) في {a.books}')
    log('الكتب: ' + '، '.join(f'{k} ({d.page_count} ص، الفرق {off.get(k, 0)})' for k, d in docs.items()))

    units = idx.get('units', {})
    lessons = idx['lessons']
    if a.check:
        lessons = [l for l in lessons if l['code'] == a.check]
        if not lessons:
            sys.exit(f'لا يوجد درس {a.check} في الفهرس')
        chk = os.path.join(a.out, '_check'); os.makedirs(chk, exist_ok=True)
        for kind, field, label in PARTS:
            pages = lessons[0].get(field)
            if pages and kind in docs:
                p = to_pdf(pages[0], kind, off, ranges)
                f = os.path.join(chk, f'{a.check}_{field}_p{pages[0]}.png')
                show(os.path.join(a.books, f'{kind}.pdf'), p, f)
                print(f'{label}: الصفحة المطبوعة {pages[0]} = PDF {p} ← {f}')
        return
    if a.only:
        lessons = [l for l in lessons if l['code'] == a.only]

    import pymupdf
    os.makedirs(a.out, exist_ok=True)
    table, problems = [], []
    for l in lessons:
        out = pymupdf.open(); toc = []; parts = {}
        for kind, field, label in PARTS:
            pages = l.get(field) or []
            if not pages:
                continue
            if kind not in docs:
                problems.append(f"{l['code']}: {label} غير موجود"); continue
            d = docs[kind]
            pdfp = [to_pdf(p, kind, off, ranges) for p in pages]
            bad = [p for p in pdfp if not 1 <= p <= d.page_count]
            if bad:
                problems.append(f"{l['code']}: صفحات خارج {label} {bad}"); continue
            start = out.page_count
            for s, e in runs(pdfp):
                out.insert_pdf(d, from_page=s - 1, to_page=e - 1)
            toc.append([1, f'{label}: ص {to_ar(pages[0])}' + (f'–{to_ar(pages[-1])}' if len(pages) > 1 else ''), start + 1])
            parts[field] = pages
        if not out.page_count:
            problems.append(f"{l['code']}: لا صفحات"); continue
        if a.raster:
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                out = rasterize(out, a.raster, 50, tmp)
        out.set_toc(toc)
        shrink(out, a.dpi, a.quality)
        folder = os.path.join(a.out, folder_name(l)); os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, FILE)
        out.save(path, garbage=4, deflate=True)
        mb = round(os.path.getsize(path) / 1e6, 2)
        table.append({'code': l['code'], 'title': l.get('title', ''), 'unit': l.get('unit') or units.get(l['code'].split('-')[0], ''),
                      'sessions': l.get('sessions'), 'file': os.path.relpath(path, a.out), 'pages': out.page_count, 'size_mb': mb, **parts})
        log(f"✔ {l['code']} {l.get('title', '')[:30]} ← {out.page_count} صفحة، {mb} م.ب")

    if not a.only:
        meta = {k: idx.get(k) for k in ('subject', 'grade', 'semester', 'title', 'edition') if idx.get(k) is not None}
        save_json({**meta, 'page_numbers': 'أرقام مطبوعة', 'lessons': table}, os.path.join(a.out, 'index.json'))
        rng = lambda v: (f'{to_ar(v[0])}–{to_ar(v[-1])}' if len(v) > 1 else to_ar(v[0])) if v else '—'
        md = [f"# دروس {meta.get('title', '')}".strip(), '',
              '| الدرس | كتاب الطالب | دليل المعلم | الملف |', '|---|---|---|---|']
        md += [f"| {t['code']} {t['title']} | {rng(t.get('book_pages'))} | {rng(t.get('guide_pages'))} | {t['file']} |" for t in table]
        open(os.path.join(a.out, 'README.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    total = round(sum(t['size_mb'] for t in table), 1)
    print(f'الدروس: {len(table)}، الحجم الكلي {total} م.ب، المجلد {a.out}')
    if problems:
        print('تنبيهات:\n  ' + '\n  '.join(problems))


if __name__ == '__main__':
    main()
