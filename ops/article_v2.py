#!/usr/bin/env python3
"""Phone-first article design (v2) for NEW articles only. Added 2026-12-05.

Zeeshan's rule: pages that already exist are never changed, so nothing that ranks today
has to be re-crawled or re-judged. The rule is enforced by ops/article_v2_baseline.txt,
the frozen list of every article that existed when v2 went live. A slug on that list is
never touched by this module. Any other article under blog/<slug>/ is new and gets v2.

What v2 adds to a new article page (style in /blog/article-v2.css):
  - the marker data-article-design="v2" on <html>, and the v2 stylesheet after blog.css;
  - a one-line summary under the headline (the page's own meta description);
  - "Key points" under the byline when the spec has key_points (a list of 2 to 4 strings);
  - "In this article" as the contents label;
  - tables with 3 or more columns turn into one card per row on phones (data-label on cells);
  - a thin reading progress bar;
  - the imisofts AI newsletter box (ops/inject_newsletter.py);
  - from 11 Dec 2026, every FAQ answer shown open (data-faq="open" on <html>, specs dated
    FAQ_OPEN_FROM or later only).
The article text, headings, links, title, description, canonical and structured data are
not changed.

Used three ways, all idempotent:
  1. build_news.py and build_affiliate.py call apply_if_new(slug, html, meta) before writing;
  2. the publish workflows run `python3 ops/article_v2.py` after the builder (byline pages are
     written by the byline engine, so this is where they get v2);
  3. `python3 ops/article_v2.py --check` lists what would change and writes nothing.
"""
import glob, html as _h, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE = os.path.join(ROOT, 'ops', 'article_v2_baseline.txt')
MARK = 'data-article-design="v2"'
FAQ_OPEN = 'data-faq="open"'
FAQ_OPEN_FROM = '2026-12-11'   # specs dated on or after this day show every FAQ answer open
CSS_LINK = '<link rel="stylesheet" href="/blog/article-v2.css">'
PROGRESS = '<div class="v2-progress" aria-hidden="true"></div>'
SCRIPT = ('<script id="v2-js">(function(){var b=document.querySelector(".v2-progress"),'
          'a=document.querySelector(".article-content");if(!b||!a)return;var t=0;function u(){t=0;'
          'var r=a.getBoundingClientRect(),h=r.height-window.innerHeight;var p=h>0?Math.min(1,Math.max(0,-r.top/h)):1;'
          'b.style.transform="scaleX("+p.toFixed(4)+")";}addEventListener("scroll",function(){if(!t){t=1;'
          'requestAnimationFrame(u);}},{passive:true});addEventListener("resize",u);u();})();</script>')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def baseline():
    try:
        return {l.strip() for l in open(BASELINE, encoding='utf-8') if l.strip() and not l.startswith('#')}
    except OSError:
        return None   # no list means v2 is not switched on: touch nothing


def is_new(slug, _base=[]):
    if not _base:
        _base.append(baseline())
    b = _base[0]
    return b is not None and bool(slug) and slug not in b


def _meta_description(s):
    m = re.search(r'<meta name="description" content="([^"]*)"', s)
    return m.group(1).strip() if m else ''


def _stack_tables(s):
    """Give every table with a header row and 3+ columns the v2-stack class and data-label cells."""
    def one(m):
        t = m.group(0)
        if 'v2-stack' in t:
            return t
        heads = re.findall(r'<th\b[^>]*>(.*?)</th>', t.split('</thead>')[0], re.S) if '<thead' in t else []
        if len(heads) < 3:
            return t
        labels = [_h.escape(re.sub(r'<[^>]+>', '', x).strip(), quote=True) for x in heads]
        t = re.sub(r'<table\b(?![^>]*class=)', '<table class="v2-stack"', t, count=1)
        t = re.sub(r'<table\b([^>]*?)class="([^"]*)"', lambda k: '<table%sclass="%s v2-stack"' % (k.group(1), k.group(2))
                   if 'v2-stack' not in k.group(2) else k.group(0), t, count=1)
        body = t.split('</thead>', 1)
        if len(body) != 2:
            return t

        def row(r):
            i = [0]

            def cell(c):
                k = i[0]; i[0] += 1
                if c.group(1) == 'h' or k >= len(labels) or 'data-label=' in c.group(0):
                    return c.group(0)   # a row header keeps its place in the count
                return '<td data-label="%s"%s' % (labels[k], c.group(2))
            return re.sub(r'<t([hd])\b([^>]*>)', cell, r.group(0))
        return body[0] + '</thead>' + re.sub(r'<tr\b.*?</tr>', row, body[1], flags=re.S)
    return re.sub(r'<table\b.*?</table>', one, s, flags=re.S)


def apply(s, meta=None):
    """Return the page with v2 applied. Running it twice gives the same page."""
    meta = meta or {}
    if 'class="article-content' not in s:
        return s
    if MARK not in s:
        s = re.sub(r'<html\b([^>]*)>', lambda m: '<html%s %s>' % (m.group(1), MARK), s, count=1)
    # open FAQs on articles dated FAQ_OPEN_FROM or later (10 Dec 2026, Zeeshan's yes to the Edward Sturm
    # rules): a SearchPilot test found 12% more organic sessions when text is fully visible instead of in an
    # accordion. Older articles never get the marker, so their pages do not change.
    if str(meta.get('date', ''))[:10] >= FAQ_OPEN_FROM and FAQ_OPEN not in s:
        s = re.sub(r'<html\b([^>]*)>', lambda m: '<html%s %s>' % (m.group(1), FAQ_OPEN), s, count=1)
    if CSS_LINK not in s:
        if '<link rel="stylesheet" href="/blog/blog.css">' in s:
            s = s.replace('<link rel="stylesheet" href="/blog/blog.css">',
                          '<link rel="stylesheet" href="/blog/blog.css">\n    ' + CSS_LINK, 1)
        else:
            s = s.replace('</head>', CSS_LINK + '\n</head>', 1)
    # one-line summary under the headline
    if 'class="v2-dek"' not in s:
        dek = re.split(r'(?<=[.!?])\s+(?=[A-Z])', _meta_description(s))[0]   # first sentence only
        a = s.find('<div class="article-header">')
        e = s.find('</h1>', a) if a != -1 else -1
        if dek and e != -1:
            s = s[:e + 5] + '\n            <p class="v2-dek">%s</p>' % dek + s[e + 5:]
    # key points, only when the spec gives them
    kp = [k for k in (meta.get('key_points') or []) if isinstance(k, str) and k.strip()][:4]
    if kp and 'class="v2-keypoints"' not in s:
        box = ('<div class="v2-keypoints"><p class="v2-keypoints-title">Key points</p><ul>%s</ul></div>'
               % ''.join('<li>%s</li>' % _h.escape(k.strip(), quote=False) for k in kp))
        i = s.find('<div class="mobile-toc">')
        if i != -1:
            s = s[:i] + box + '\n        ' + s[i:]
    # contents label
    s = re.sub(r'(<button class="mobile-toc-toggle"[^>]*>)\s*Table of Contents',
               r'\1 In this article', s, count=1)
    s = _stack_tables(s)
    if 'class="v2-progress"' not in s:
        s = re.sub(r'(<body\b[^>]*>)', lambda m: m.group(1) + '\n' + PROGRESS, s, count=1)
    if 'id="v2-js"' not in s:
        s = s.replace('</body>', SCRIPT + '\n</body>', 1)
    try:
        import inject_newsletter as NL
        s = NL.add_newsletter(s, {"files": 0, "changed": 0, "footer": 0, "css": 0, "no_anchor": []})
    except Exception as ex:   # the box is a bonus; never block a publish over it
        print('article_v2: newsletter box skipped (%s)' % ex)
    return s


def apply_if_new(slug, s, meta=None):
    """Never raises: if anything goes wrong the article still publishes, in the old design."""
    try:
        return apply(s, meta) if is_new(slug) else s
    except Exception as ex:
        print('article_v2: %s left in the old design (%s)' % (slug, ex))
        return s


def _spec(slug):
    for d in ('news', 'affiliate', 'byline'):
        p = os.path.join(ROOT, 'content', d, slug + '.json')
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding='utf-8'))
            except (OSError, ValueError):
                return {}
    return {}


def main(argv):
    if '--freeze' in argv:
        slugs = sorted(d for d in os.listdir(os.path.join(ROOT, 'blog'))
                       if os.path.isfile(os.path.join(ROOT, 'blog', d, 'index.html')))
        head = [l for l in open(BASELINE, encoding='utf-8') if l.startswith('#')] if os.path.exists(BASELINE) else []
        open(BASELINE, 'w', encoding='utf-8').write(''.join(head) + '\n'.join(slugs) + '\n')
        print('article_v2: baseline frozen with %d existing articles' % len(slugs)); return 0
    if baseline() is None:
        print('article_v2: no baseline list, nothing done'); return 0
    check = '--check' in argv
    done = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html'))):
        slug = os.path.basename(os.path.dirname(p))
        if not is_new(slug):
            continue
        s = open(p, encoding='utf-8').read()
        n = apply(s, _spec(slug))
        if n != s:
            done.append(slug)
            if not check:
                open(p, 'w', encoding='utf-8').write(n)
    print('article_v2: %s %d new article(s)%s' % ('would update' if check else 'updated', len(done),
                                                  (': ' + ', '.join(done)) if done else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
