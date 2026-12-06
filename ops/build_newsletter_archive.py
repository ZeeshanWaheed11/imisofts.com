#!/usr/bin/env python3
"""imisofts AI newsletter: the public archive of SENT editions (added 2026-12-06).

  /newsletter/archive/   every sent edition, newest first
  /newsletter/<date>/    one sent edition as a web page, e.g. /newsletter/2026-12-15/

Source: content/newsletter/sent/<date>.json, the issue.json that ops/newsletter_issue.py built for
an edition that was really sent. A file lands there in one of two ways: the Monday and Wednesday
newsletter workflow copies it when Kit reports that edition as sent (needs the KIT_API_KEY secret),
or someone runs ops/newsletter_mark_sent.py after sending by hand.

Nothing is published until at least one edition was sent: an empty archive is a thin page.
Only adds pages. The one existing page it touches is /newsletter/ (a "Past editions" list is
added there once editions exist). Adds each new URL to sitemap.xml once. Writes nothing when
nothing changed. Edition pages keep to short summaries and link to the full stories, so they do
not repeat the articles.

Run from the repo root:  python3 ops/build_newsletter_archive.py
"""
import datetime, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_newsdesk as ND
import build_newsletter_pages as NP
import inject_newsletter as NL

SITE, ROOT, esc = ND.SITE, ND.ROOT, ND.esc
SENT_DIR = os.path.join(ROOT, 'content', 'newsletter', 'sent')
DASHES = [chr(c) for c in (0x2012, 0x2013, 0x2014, 0x2015)]

CSS = '''
.nl-ed{max-width:68ch}
.nl-ed .nl-sec{padding:26px 0 0}
.nl-ed .nl-sec h2{font-size:22px;line-height:1.3;margin:0 0 8px}
.nl-ed .nl-label{font-size:13px;font-weight:700;color:#C2410C;margin:0 0 6px}
.nl-ed p,.nl-ed li{font-size:17px;line-height:1.65;color:var(--body)}
.nl-ed ul{padding-left:20px;margin:8px 0 0}
.nl-ed li{margin:0 0 8px}
.nl-ed a{color:var(--ink);text-decoration:underline;text-decoration-color:#B0B0B0;text-underline-offset:3px}
.nl-ed a:hover{text-decoration-color:var(--ink)}
.nl-ed .nl-move{background:#FFF7ED;border-left:4px solid #F45407;padding:14px 18px;margin:8px 0 0}
.nl-ed .nl-move p{margin:0;font-weight:600;color:var(--ink)}
.nl-ed .nl-house{border:1px solid #E2E8F0;border-radius:10px;padding:16px 18px;margin:8px 0 0}
.nl-ed .nl-house p{margin:0 0 8px}
.nl-ed .nl-hits li{margin:0 0 12px}
.nl-ed .nl-hits span{display:block;font-size:15px;color:var(--meta)}
.nl-edlist .nd-row strong{display:block}
@media (max-width:720px){.nl-ed p,.nl-ed li{font-size:16px}.nl-ed .nl-sec h2{font-size:20px}}
@media (max-width:900px){.nd-grid.nl-content-first{grid-template-areas:"list" "sub"}.nl-content-first .nd-sub{padding-top:28px!important}}
'''


def clean(url):
    """Site links without the email tracking tags."""
    return re.sub(r'\?utm_[^#]*', '', url).replace('https://imisofts.com', '') or '/'


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return '%s, %s %d, %d' % (d.strftime('%A'), d.strftime('%B'), d.day, d.year)


def load_sent():
    out = []
    for p in sorted(glob.glob(os.path.join(SENT_DIR, '*.json')), reverse=True):
        try:
            i = json.load(open(p, encoding='utf-8'))
        except Exception:
            print('skipped, not valid JSON:', p); continue
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(i.get('send_date', ''))) or not i.get('big_story'):
            print('skipped, missing send_date or big_story:', p); continue
        if any(d in json.dumps(i, ensure_ascii=False) for d in DASHES):
            print('skipped, has a dash character:', p); continue
        out.append(i)
    return out


def render(path, title, desc, main, ld):
    """build_newsletter_pages.render, with this page's extra CSS."""
    out = NP.render(path, title, desc, main, ld)
    s = open(out, encoding='utf-8').read()
    s2 = s.replace('<style id="newsletter-page">', '<style id="newsletter-archive">' + CSS + '</style><style id="newsletter-page">', 1)
    ND.put(out, s2)
    NL.inject_file(out)
    return out


def card():
    return NL.card_html('page', 'page', 'Get the next edition first',
                        'Two short emails a week, free. Your welcome email arrives the moment you join.')


def edition_page(i, newer, older):
    d, path = i['send_date'], '/newsletter/%s/' % i['send_date']
    big, sec = i['big_story'], i.get('security_watch')
    h1 = i['subject']
    dek = 'The %s edition of imisofts AI, sent %s.' % (i.get('edition', ''), ND.dayname(d))

    def story(label, c, h2id):
        pts = ''.join('<li>%s</li>' % esc(p) for p in c.get('points', []))
        return ('<section class="nl-sec" aria-labelledby="%s"><p class="nl-label">%s</p><h2 id="%s"><a href="%s">%s</a></h2><ul>%s</ul>'
                '<p><a href="%s">Read the full story</a></p></section>' % (h2id, esc(label), h2id, esc(clean(c['url'])), esc(c['title']), pts, esc(clean(c['url']))))

    body = '<p>%s</p>' % esc(i.get('opening', ''))
    body += story('The big story' + (': ' + big['beat'] if big.get('beat') else ''), big, 'nl-big')
    if sec:
        body += story('Security watch', sec, 'nl-sec')
    if i.get('one_move'):
        m = i['one_move']
        body += ('<section class="nl-sec" aria-labelledby="nl-move"><h2 id="nl-move">One move today</h2><div class="nl-move"><p>%s</p></div>'
                 '<p><a href="%s">Why, and the next steps</a></p></section>' % (esc(m['text']), esc(clean(m['url']))))
    if i.get('quick_hits'):
        body += ('<section class="nl-sec" aria-labelledby="nl-hits"><h2 id="nl-hits">Quick hits</h2><ul class="nl-hits">%s</ul></section>'
                 % ''.join('<li><a href="%s">%s</a><span>%s</span></li>' % (esc(clean(c['url'])), esc(c['title']), esc(c.get('summary', ''))) for c in i['quick_hits']))
    if i.get('house'):
        h = i['house']
        body += ('<section class="nl-sec" aria-labelledby="nl-house"><h2 id="nl-house">From imisofts</h2><div class="nl-house"><p><strong>%s</strong></p><p>%s</p>'
                 '<p><a href="%s">%s</a></p></div></section>' % (esc(h['head']), esc(h['blurb']), esc(clean(h['url'])), esc(h['label'])))
    nav = '<p class="nd-links"><a href="/newsletter/archive/">All editions</a>'
    if older:
        nav += '<a href="/newsletter/%s/">Previous edition</a>' % older['send_date']
    if newer:
        nav += '<a href="/newsletter/%s/">Next edition</a>' % newer['send_date']
    nav += '</p>'
    m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
         + ND.mast([('Home', '/'), ('Newsletter', '/newsletter/'), ('Archive', '/newsletter/archive/'), (long_date(d), None)], h1, dek, hid='nl-title')
         + '<hr class="nd-rule"><div class="nd-grid nl-content-first">'
         + '<div class="nd-sub nd-sticky" style="padding-top:0">' + card() + '</div>'
         + '<div class="nd-feed"><article class="nl-ed">' + body + '</article>' + nav
         + '<p class="nd-fine">This is the web copy of an email sent to imisofts AI subscribers. Links go to the full stories on imisofts.com, each with its sources.</p>'
         + '</div></div></div></div>\n</main>\n')
    title = '%s | imisofts AI, %s' % (h1, ND.dayname(d))
    if len(title) > 70:
        title = '%s | imisofts AI' % h1
    desc = (big.get('summary') or i.get('preview') or i.get('opening', ''))[:155]
    ld = ND.ld_page(path, h1, desc, [('Home', '/'), ('Newsletter', '/newsletter/'), ('Archive', '/newsletter/archive/'), (long_date(d), None)])
    ld['@graph'].append({
        "@type": "Article", "@id": SITE + path + "#edition", "headline": h1, "description": desc,
        "datePublished": d, "dateModified": d, "inLanguage": "en", "mainEntityOfPage": {"@id": SITE + path + "#webpage"},
        "author": {"@type": "Person", "name": "Zeeshan Waheed", "url": SITE + "/author/zeeshan-waheed/"},
        "publisher": {"@id": SITE + "/#organization"},
        "isPartOf": {"@type": "Periodical", "name": "imisofts AI", "url": SITE + "/newsletter/"},
        "mentions": [{"@type": "Article", "url": SITE + clean(c['url']), "name": c['title']} for c in [big] + ([sec] if sec else []) + i.get('quick_hits', [])]})
    return render(path, title, desc, m, ld)


def archive_page(eds):
    rows = '<ol class="nd-rows nl-edlist">%s</ol>' % ''.join(
        '<li><a class="nd-row" href="/newsletter/%s/"><strong>%s</strong><span class="nd-m"><time datetime="%s">%s</time><span>%s edition</span></span></a></li>'
        % (i['send_date'], esc(i['subject']), i['send_date'], ND.dayname(i['send_date']), esc(i.get('edition', ''))) for i in eds)
    m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
         + ND.mast([('Home', '/'), ('Newsletter', '/newsletter/'), ('Archive', None)], 'imisofts AI newsletter archive',
                   'Every edition we have sent, newest first. Two short emails a week on the AI and security news that matters to a business.', hid='nl-title')
         + '<hr class="nd-rule"><div class="nd-grid">'
         + '<div class="nd-sub nd-sticky" style="padding-top:0">' + card() + '</div>'
         + '<div class="nd-feed"><section aria-labelledby="nl-all"><div class="nd-feedhead" style="padding-top:0"><h2 id="nl-all">All editions</h2><p>%d sent</p></div>%s</section>'
         % (len(eds), rows)
         + '<p class="nd-links"><a href="/newsletter/">About the newsletter</a><a href="/newsdesk/">Open the newsdesk</a></p>'
         + '</div></div></div></div>\n</main>\n')
    title = 'imisofts AI Newsletter Archive: Every Edition'
    desc = 'Read every edition of imisofts AI, the free email on the AI and security news that matters to a business, with one thing to do today.'
    ld = ND.ld_page('/newsletter/archive/', 'imisofts AI newsletter archive', desc, [('Home', '/'), ('Newsletter', '/newsletter/'), ('Archive', None)],
                    extra={"@type": "ItemList", "@id": SITE + "/newsletter/archive/#list", "numberOfItems": len(eds),
                           "itemListElement": [{"@type": "ListItem", "position": n + 1, "url": "%s/newsletter/%s/" % (SITE, i['send_date']), "name": i['subject']} for n, i in enumerate(eds)]})
    return render('/newsletter/archive/', title, desc, m, ld)


def link_from_newsletter_page(eds):
    """Add a 'Past editions' list to /newsletter/ (above the recent stories), or refresh it."""
    p = os.path.join(ROOT, 'newsletter', 'index.html')
    s = open(p, encoding='utf-8').read()
    block = ('<!-- nl-past:start --><section aria-labelledby="nl-past"><div class="nd-feedhead"><h2 id="nl-past">Past editions</h2><p><a href="/newsletter/archive/">See all</a></p></div>'
             '<ol class="nd-rows">%s</ol></section><!-- nl-past:end -->'
             % ''.join('<li><a class="nd-row" href="/newsletter/%s/"><strong>%s</strong><span class="nd-m"><time datetime="%s">%s</time></span></a></li>'
                       % (i['send_date'], esc(i['subject']), i['send_date'], ND.dayname(i['send_date'])) for i in eds[:3]))
    if '<!-- nl-past:start -->' in s:
        s2 = re.sub(r'<!-- nl-past:start -->.*?<!-- nl-past:end -->', lambda _: block, s, count=1, flags=re.S)
    else:
        anchor = '<section aria-labelledby="nl-latest">'
        assert anchor in s, 'newsletter page layout changed'
        s2 = s.replace(anchor, block + anchor, 1)
    ND.put(p, s2)
    return s2 != s


def sitemap(eds):
    p = os.path.join(ROOT, 'sitemap.xml')
    s = open(p, encoding='utf-8').read()
    added = []
    for path, lastmod, freq in [('/newsletter/archive/', eds[0]['send_date'], 'weekly')] + [('/newsletter/%s/' % i['send_date'], i['send_date'], 'monthly') for i in eds]:
        loc = '<loc>%s%s</loc>' % (SITE, path)
        if loc in s:
            if path == '/newsletter/archive/':
                s = re.sub(r'(%s\s*<lastmod>)[^<]*' % re.escape(loc), lambda m: m.group(1) + lastmod, s, count=1)
            continue
        s = s.replace('</urlset>', '<url>\n%s\n<lastmod>%s</lastmod>\n<changefreq>%s</changefreq>\n<priority>0.6</priority>\n</url>\n' % (loc, lastmod, freq) + '</urlset>', 1)
        added.append(SITE + path)
    if s != open(p, encoding='utf-8').read():
        open(p, 'w', encoding='utf-8').write(s)
    return added


def main():
    eds = load_sent()
    if not eds:
        print('newsletter archive: no sent edition yet, nothing published')
        return 0
    pages = []
    for n, i in enumerate(eds):
        pages.append(edition_page(i, eds[n - 1] if n > 0 else None, eds[n + 1] if n + 1 < len(eds) else None))
    pages.append(archive_page(eds))
    touched = link_from_newsletter_page(eds)
    added = sitemap(eds)
    if added:   # for ops/indexnow_after_deploy.py, which submits them once they are live
        q = os.environ.get('INDEXNOW_QUEUE', '/tmp/indexnow_queue.json')
        old = json.load(open(q)) if os.path.exists(q) else []
        json.dump(list(dict.fromkeys(old + added)), open(q, 'w'))
    print('newsletter archive: %d edition(s), %d page(s) built, /newsletter/ list %s, sitemap +%d'
          % (len(eds), len(pages), 'updated' if touched else 'unchanged', len(added)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
