#!/usr/bin/env python3
"""Build the imisofts AI newsletter pages (added 2026-12-05, Sprint 1 story S3.3).

  /newsletter/          what readers get, the signup card (Kit form 10287732), recent stories
  /newsletter/welcome/  the page Kit sends people to when JavaScript is off; never indexed

Chrome (head, menu, footer with the shared signup script) and the page CSS are reused from
ops/build_newsdesk.py, so these pages look like the newsdesk. Adds /newsletter/ to
sitemap.xml once. Writes nothing when nothing changed.

Run from the repo root:  python3 ops/build_newsletter_pages.py
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_newsdesk as ND
import inject_newsletter as NL

SITE, ROOT, esc = ND.SITE, ND.ROOT, ND.esc
TODAY = "2026-12-05"


def render(path, title, desc, main, ld, noindex=False):
    head_body, tail = ND.chrome()
    s = head_body
    url = SITE + path

    def sub(rx, new):
        nonlocal s
        s2, k = re.subn(rx, lambda m: new, s, count=1, flags=re.S)
        assert k == 1, rx
        s = s2
    sub(r'<title>.*?</title>', '<title>%s</title>' % esc(title))
    sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="%s">' % esc(desc))
    sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % url)
    sub(r'<meta property="og:url" content="[^"]*">', '<meta property="og:url" content="%s">' % url)
    for p in ('og:title', 'twitter:title'):
        sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s">' % ('property' if p.startswith('og') else 'name', p, esc(title)))
    for p in ('og:description', 'twitter:description'):
        sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s">' % ('property' if p.startswith('og') else 'name', p, esc(desc)))
    for p in ('og:image', 'twitter:image'):
        sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s/og-image.jpg">' % ('property' if p.startswith('og') else 'name', p, SITE))
    for p in ('og:image:alt', 'twitter:image:alt'):
        sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="imisofts AI newsletter">' % ('property' if p.startswith('og') else 'name', p))
    sub(r'<script type="application/ld\+json">.*?</script>', '<script type="application/ld+json">\n' + json.dumps(ld, indent=1, ensure_ascii=False) + '\n</script>')
    sub(r'<style id="clients-page">.*?</style>', '<style id="newsletter-page">' + ND.CSS + '</style>')
    if noindex:
        sub(r'<meta name="robots" content="[^"]*">', '<meta name="robots" content="noindex, nofollow">')
    return ND.put(os.path.join(ROOT, path.strip('/'), 'index.html'), s + main + tail)


def newsletter_page():
    news = ND.load_news()
    card = NL.card_html("page", "page", "Join imisofts AI, free",
                        "Twice a week, five minutes. Your first email arrives the moment you join.", "imi-nl-hero")
    gets = ''.join('<div class="nd-card"><h3>%s</h3><p>%s</p></div>' % x for x in (
        ('The big story', 'What changed in AI or security this week, and what it means for a business like yours.'),
        ('Security watch', 'One threat worth knowing about, and a fix you can make in five minutes.'),
        ('Do this today', 'One AI workflow or tool you can set up today, not someday.')))
    how = ''.join('<div class="nd-card"><h3>%s</h3><p>%s</p></div>' % x for x in (
        ('Five minutes, twice a week', 'Short enough to read with your morning coffee. Long enough to stay ahead.'),
        ('Checked at the source', 'Written to the same rules as our newsdesk: the primary source, a date, and corrections in the open.'),
        ('No spam, ever', 'One click unsubscribes you from any email. We never sell or share your address.')))
    m = ('<main id="main" class="nd-page">\n'
         '<section class="nd-hero" aria-labelledby="nl-title"><div class="container">%s<p class="nd-eyebrow">imisofts AI</p>'
         '<h1 id="nl-title">Stay ahead of AI in <em>5 minutes, twice a week</em></h1>'
         '<p class="nd-lead">The AI, security and growth news that matters for people who run a business, plus one thing you can do today. Free, from the imisofts newsdesk.</p>'
         '%s</div></section>\n'
         '<section class="nd-section" aria-labelledby="nl-get"><div class="container"><div class="nd-wrap"><div class="nd-head"><h2 id="nl-get">What you get in every email</h2><p>Same order every time</p></div>'
         '<div class="nd-cards nd-cards--3">%s</div></div></div></section>\n'
         '<section class="nd-section nd-section--grey" aria-labelledby="nl-how"><div class="container"><div class="nd-wrap"><div class="nd-head"><h2 id="nl-how">How it works</h2><p>Sent from growth@imisofts.com</p></div>'
         '<div class="nd-cards nd-cards--3">%s</div></div></div></section>\n'
         '<section class="nd-section" aria-labelledby="nl-latest"><div class="container"><div class="nd-wrap"><div class="nd-head"><h2 id="nl-latest">Recent stories from the desk</h2><p>The kind of news each email covers</p></div>'
         '<ul class="nd-list">%s</ul><a class="nd-more" href="/newsdesk/">Open the newsdesk <span aria-hidden="true">&rarr;</span></a>'
         '<p class="nd-lead" style="font-size:14px;margin-top:28px">By joining you agree to get imisofts AI by email. Read our <a href="/privacy-policy" style="text-decoration:underline">privacy policy</a>.</p>'
         '</div></div></section>\n</main>\n'
         ) % (ND.crumbs([('Home', '/'), ('Newsletter', None)]), card, gets, how, ''.join(ND.story(a) for a in news[:6]))
    title = 'imisofts AI Newsletter: AI, Security and Growth News, Free'
    desc = 'imisofts AI is a free email for people who run a business: the AI, security and growth news that matters, and one thing to do today. Five minutes, twice a week.'
    ld = ND.ld_page('/newsletter/', 'imisofts AI newsletter', desc, [('Home', '/'), ('Newsletter', None)])
    return render('/newsletter/', title, desc, m, ld)


def welcome_page():
    m = ('<main id="main" class="nd-page">\n'
         '<section class="nd-hero" aria-labelledby="nl-title"><div class="container"><p class="nd-eyebrow">imisofts AI</p>'
         '<h1 id="nl-title">You\'re in. <em>Day one starts now.</em></h1>'
         '<p class="nd-lead">Your welcome email is on its way from growth@imisofts.com. If it is not in your inbox in a minute, check Promotions or Spam, and drag it to Primary so the next one finds you.</p>'
         '<div class="nd-actions"><a class="nd-btn nd-btn-primary" href="/newsdesk/">Read today\'s AI news <span aria-hidden="true">&rarr;</span></a>'
         '<a class="nd-btn nd-btn-secondary" href="/">Back to imisofts.com</a></div></div></section>\n</main>\n')
    title = 'You are in | imisofts AI'
    desc = 'Welcome to imisofts AI. Your first email is on its way.'
    ld = ND.ld_page('/newsletter/welcome/', 'Welcome to imisofts AI', desc, [('Home', '/'), ('Newsletter', '/newsletter/'), ('Welcome', None)])
    return render('/newsletter/welcome/', title, desc, m, ld, noindex=True)


def sitemap():
    p = os.path.join(ROOT, 'sitemap.xml')
    s = open(p, encoding='utf-8').read()
    loc = '<loc>%s/newsletter/</loc>' % SITE
    if loc in s:
        return False
    entry = '<url>\n%s\n<lastmod>%s</lastmod>\n<changefreq>weekly</changefreq>\n<priority>0.7</priority>\n</url>\n' % (loc, TODAY)
    s = s.replace('</urlset>', entry + '</urlset>', 1)
    open(p, 'w', encoding='utf-8').write(s)
    return True


def main():
    a = newsletter_page()
    b = welcome_page()
    added = sitemap()
    print('newsletter pages: %s, %s | sitemap entry added: %s' % (os.path.relpath(a, ROOT), os.path.relpath(b, ROOT), added))


if __name__ == '__main__':
    main()
