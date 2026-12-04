#!/usr/bin/env python3
"""News treatment for timely stories built by ops/build_affiliate.py. Added 2026-12-04 (SEO audit).

Before this, every affiliate-built page was an evergreen guide: Article markup, no newsdesk beat and
never in news-sitemap.xml, so timely AI and security stories could not reach Google News or Top Stories.

A spec gets the news treatment only when BOTH hold:
  - it is dated NEW_FROM (2026-12-05) or later, so every page built before that day stays byte for byte
    as it was; and
  - it opts in: "news": true, or a "beat", or "qtype": "change" (the story is about something that changed).
    "news": false keeps a change story evergreen.

What such a page gets (the article text is not changed):
  - NewsArticle markup through ops/news_template.py (imisofts Newsdesk as author, Zeeshan Waheed as editor,
    the publisher with its logo, isAccessibleForFree, the beat as articleSection) and the page's own
    picture as its image;
  - the breadcrumb and category tag lead to the newsdesk and the beat page;
  - a place in news-sitemap.xml (last 48 hours, same format as ops/build_news.py) and in the newsdesk lists.
"""
import datetime, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://imisofts.com'
NEW_FROM = '2026-12-05'


def wants(meta):
    if str(meta.get('date', ''))[:10] < NEW_FROM:
        return False
    if meta.get('news') is False:
        return False
    return meta.get('news') is True or bool(meta.get('beat')) or meta.get('qtype') == 'change'


def _dump(o):
    return '<script type="application/ld+json">\n' + json.dumps(o, indent=1, ensure_ascii=False) + '\n</script>'


def _to_news(html, image):
    def repl(m):
        try:
            o = json.loads(m.group(1))
        except Exception:
            return m.group(0)
        if not (isinstance(o, dict) and o.get('@type') == 'Article'):
            return m.group(0)
        o['@type'] = 'NewsArticle'
        if image:
            o['image'] = [image]
        return _dump(o)
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', repl, html, flags=re.S)


_CRUMB = re.compile(r'(<nav class="breadcrumbs" aria-label="Breadcrumb">\s*<a href="/">Home</a><span>/</span>)'
                    r'<a href="/blog/">Blog</a><span>/</span><a href="/blog/\?cat=[^"]*">[^<]*</a>(<span>/</span>)')
_TAG = re.compile(r'<a href="/blog/\?cat=[^"]*" class="category-tag">[^<]*</a>')


def apply(html, meta):
    """Return the page with the news treatment, or unchanged when the spec does not want it."""
    if not wants(meta):
        return html
    import news_template as NT
    im = re.search(r'<meta property="og:image" content="(https://imisofts\.com/assets/blog/[^"]+)"', html)
    html = _to_news(html, im.group(1) if im else None)
    html = NT._markup(html, meta, None)
    html = NT._byline(html)
    bslug, bname = NT.beat(meta)
    trail = '<a href="/newsdesk/">Newsdesk</a>' + (('<span>/</span><a href="/newsdesk/%s/">%s</a>' % (bslug, NT.esc(bname))) if bslug else '')
    html = _CRUMB.sub(lambda m: m.group(1) + trail + m.group(2), html, count=1)
    tag = ('<a href="/newsdesk/%s/" class="category-tag">%s</a>' % (bslug, NT.esc(bname))) if bslug else '<a href="/newsdesk/" class="category-tag">News</a>'
    html = _TAG.sub(lambda m: tag, html, count=1)
    print('news treatment: %s (beat %s)' % (meta.get('slug'), bslug))
    return html


def news_sitemap(metas, root=ROOT):
    """Merge the opted-in stories into news-sitemap.xml, keeping the last 48 hours of the newest entry."""
    import publish_time as PT
    mine = [m for m in metas if wants(m) and m.get('_pub')]
    if not mine:
        return 0
    nsp = os.path.join(root, 'news-sitemap.xml')
    entries = {}
    if os.path.exists(nsp):
        for blk in re.findall(r'<url>.*?</url>', open(nsp, encoding='utf-8').read(), re.S):
            loc = re.search(r'<loc>(.*?)</loc>', blk); pd = re.search(r'<news:publication_date>(.*?)</news:publication_date>', blk)
            ti = re.search(r'<news:title>(.*?)</news:title>', blk)
            if loc and pd:
                try:
                    d = datetime.datetime.fromisoformat(pd.group(1).replace('Z', '+00:00')).replace(tzinfo=None)
                except Exception:
                    continue
                entries[loc.group(1)] = (d, ti.group(1) if ti else '')
    for m in mine:
        entries['%s/blog/%s/' % (SITE, m['slug'])] = (PT.naive(m['_pub']), (m['title'] or '').replace('&', '&amp;'))
    newest = max(d for d, _ in entries.values())
    fresh = {u: (d, t) for u, (d, t) in entries.items() if (newest - d).total_seconds() <= 48 * 3600}
    out = ''
    for u, (d, t) in sorted(fresh.items(), key=lambda kv: kv[1][0], reverse=True):
        out += ('<url>\n<loc>%s</loc>\n<news:news><news:publication><news:name>imisofts</news:name><news:language>en</news:language></news:publication>\n'
                '<news:publication_date>%s+04:00</news:publication_date>\n<news:title>%s</news:title></news:news>\n</url>\n') % (u, d.isoformat(), t)
    new = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
           'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n' + out + '</urlset>\n')
    old = open(nsp, encoding='utf-8').read() if os.path.exists(nsp) else ''
    if new != old:
        open(nsp, 'w', encoding='utf-8').write(new)
    print('news-sitemap: %d fresh url(s), %d from affiliate stories' % (len(fresh), sum(1 for m in mine if '%s/blog/%s/' % (SITE, m['slug']) in fresh)))
    return len(fresh)
