#!/usr/bin/env python3
# يجد مفاتيح الدروس الجاهزة لمادة وصف، للفصلين معاً (أو لفصل واحد إن طُلب).
#
#   python3 find_sets.py --subject "الفيزياء" --grade 11              ← الفصلان
#   python3 find_sets.py --subject "هذا وطني" --grade العاشر --semester 2
#   python3 find_sets.py --subject عربي --grade 11                     ← كتابا العربي (١ الأدب، ٢ النحو) لكل فصل
#   python3 find_sets.py --list                                         ← كل المجموعات مرتّبة بالصف ثم المادة
#
# يقرأ catalog.json في مجلد المهارة. الناتج JSON: لكل فصل (١ و٢) قائمة المجموعات المطابقة، ولكل مجموعة:
# المفتاح، والمادة، والفصل، ومسار مجلد الدروس، ووجود كتاب النشاط ودليل المعلّم، و whole_year (كتاب سنة كاملة
# غير مقسوم، فالمجموعة نفسها تخدم الفصلين). «missing» = الفصول التي لم توجد لها مجموعة جاهزة.
import argparse, json, os, re, sys

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORD = {'السابع': 7, 'الثامن': 8, 'التاسع': 9, 'العاشر': 10, 'الحادي عشر': 11, 'الثاني عشر': 12,
       'سابع': 7, 'ثامن': 8, 'تاسع': 9, 'عاشر': 10}
AR_DIG = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
# أسماء شائعة ← بادئة المفتاح (المادة قد تُكتب بأكثر من اسم)
ALIASES = {
    'رياضيات': ['math'], 'فيزياء': ['phys'], 'كيمياء': ['chem'], 'احياء': ['bio'],
    'علوم بيئية': ['sci-env', 'sci12'], 'علوم': ['sci-env', 'sci12'],
    'انجليزي': ['english', 'insights'], 'انجليزية': ['english', 'insights'], 'english': ['english', 'insights'],
    'تقنية معلومات': ['it'], 'حاسوب': ['it'], 'it': ['it'],
    'اجتماعيات': ['social', 'watani', 'world', 'geo', 'hadhara'], 'دراسات اجتماعية': ['social', 'watani', 'world', 'geo', 'hadhara'],
    'هذا وطني': ['watani'], 'وطني': ['watani'], 'عالم من حولي': ['world'], 'جغرافيا': ['geo'], 'حضارة': ['hadhara'],
    'عربي': ['arabic'], 'عربية': ['arabic'], 'لغة عربية': ['arabic'], 'نحو': ['arabic-'], 'ادب': ['arabic-lit'],
    'اسلامية': ['islamic'], 'تربية اسلامية': ['islamic'], 'مهارات حياتية': ['life'], 'ريادة': ['life'],
}


def norm(s):
    s = (s or '').strip().lower()
    s = re.sub('[ًٌٍَُِّْـ]', '', s)
    s = s.translate(str.maketrans('أإآةى', 'اااهي'))
    s = re.sub(r'\bال', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def grade_of(g):
    if g is None:
        return None
    g = str(g).translate(AR_DIG).strip()
    if g.isdigit():
        return int(g)
    g2 = re.sub(r'^(الصف\s*)', '', g).strip()
    return ORD.get(g2)


def key_prefix(key):
    return re.sub(r'-\d+(-[12])?$', '', key)


def direct(book, q):
    """كل كلمة في الطلب بداية كلمة في اسم المادة («عربي» ← «عربية»، لا «علوم» ← «معلومات»)، أو بادئة المفتاح نفسها."""
    qn, pre = norm(q), key_prefix(book['key'])
    if not qn:
        return False
    if qn == pre or pre.startswith(qn + '-'):
        return True
    sw = re.findall(r'\w+', norm(book.get('subject', '')))
    return all(any(w.startswith(t) for w in sw) for t in qn.split())


def by_alias(book, q):
    words = set(norm(q).split())
    pre = key_prefix(book['key'])
    for alias, prefixes in ALIASES.items():
        if set(norm(alias).split()) <= words:
            if any(pre == p.rstrip('-') or (not p.endswith('-') and pre.startswith(p + '-')) or pre == p for p in prefixes):
                return True
    return False


def entry(b):
    whole = b.get('semester') is None
    return {'key': b['key'], 'subject': b.get('subject'), 'semester': b.get('semester'), 'whole_year': whole,
            'lessons': b.get('lessons') or f"lessons/{b['key']}", 'index': b.get('index'),
            'activity': bool(b.get('activity')) or None, 'guide': bool(b.get('guide')) or None}


def main():
    ap = argparse.ArgumentParser(description='مفاتيح الدروس الجاهزة لمادة وصف في الفصلين')
    ap.add_argument('--subject'); ap.add_argument('--grade'); ap.add_argument('--semester', type=int, choices=[1, 2])
    ap.add_argument('--catalog', default=os.path.join(S, 'catalog.json')); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    books = json.load(open(a.catalog, encoding='utf-8'))['books']

    if a.list:
        for b in sorted(books, key=lambda b: (b.get('grade') or 0, key_prefix(b['key']), b.get('semester') or 0)):
            sem = b.get('semester') or 'سنة كاملة'
            print(f"{b.get('grade')}\t{sem}\t{b['key']}\t{b.get('subject')}")
        return
    if not (a.subject and a.grade):
        ap.error('حدّد --subject و --grade (أو --list)')
    g = grade_of(a.grade)
    if g is None:
        sys.exit(f'صف غير مفهوم: {a.grade}')
    same = [b for b in books if b.get('grade') == g]
    hits = [b for b in same if direct(b, a.subject)] or [b for b in same if by_alias(b, a.subject)]
    sems = [a.semester] if a.semester else [1, 2]
    out = {'subject': a.subject, 'grade': g, 'semesters': {}, 'missing': []}
    for s in sems:
        found = [entry(b) for b in hits if b.get('semester') in (s, None)]
        out['semesters'][str(s)] = found
        if not found:
            out['missing'].append(s)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
