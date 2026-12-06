#!/usr/bin/env python3
"""Newsletter signup band on the homepage (added 2026-12-06, Zeeshan approved "Homepage signup band").

One marked section right after "Latest AI and automation insights" and before the contact section,
in the homepage's own style (orange chip, heavy heading, white card). Uses Kit form 10287737 (the
homepage form) through ops/inject_newsletter.py's form, CSS and script, so it behaves like every other
signup box: inline confirmation, bot filter, GA4 newsletter_signup with nl_spot "home".

Only adds: the band, the shared signup CSS in <head>, and nothing else. The homepage text, title,
description, headings above it, links and schema stay as they are. Idempotent: run it again and
nothing changes.

Run from the repo root:  python3 ops/home_newsletter_band.py
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inject_newsletter as NL

ROOT = NL.ROOT
START, END = '<!-- home-newsletter:start -->', '<!-- home-newsletter:end -->'
ANCHOR = '<section id="contact"'

CSS = ('<style id="home-nl-css">'
       '.home-nl{padding:72px 0;background:#fff}'
       '.home-nl-in{max-width:1200px;margin:0 auto;padding:0 24px}'
       '.home-nl-box{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:28px 56px;align-items:center;'
       'padding:40px 44px;border:1px solid #e5e7eb;border-left:6px solid #F45407;border-radius:18px;background:#fff;box-shadow:0 1px 2px rgba(15,23,42,.04)}'
       '.home-nl-chip{display:inline-block;padding:6px 14px;border-radius:999px;background:#fff3ec;color:#F45407;font-weight:600;font-size:14px;letter-spacing:.02em}'
       '.home-nl-h{font-size:clamp(26px,3.4vw,34px);line-height:1.2;font-weight:800;color:#0B1220;margin:14px 0 10px}'
       '.home-nl-p{color:#475569;font-size:17px;line-height:1.6;margin:0}'
       '.home-nl-list{list-style:none;margin:0 0 18px;padding:0}'
       '.home-nl-list li{position:relative;padding:0 0 0 26px;margin:0 0 9px;font-size:15.5px;line-height:1.45;color:#334155}'
       '.home-nl-list li::before{content:"";position:absolute;left:5px;top:3px;width:5px;height:10px;border:solid #F45407;border-width:0 2px 2px 0;transform:rotate(45deg)}'
       '@media (max-width:860px){.home-nl{padding:48px 0}.home-nl-box{grid-template-columns:1fr;padding:26px 22px}'
       '.home-nl .imi-nl-row{flex-direction:column}.home-nl .imi-nl-btn{width:100%}}'
       '</style>')

BAND = (START + '\n  <section class="home-nl" aria-labelledby="home-nl-title">\n'
        '    <div class="home-nl-in"><div class="home-nl-box">\n'
        '      <div><span class="home-nl-chip">FREE NEWSLETTER</span>'
        '<h2 class="home-nl-h" id="home-nl-title">Stay ahead of AI in 5 minutes, twice a week</h2>'
        '<p class="home-nl-p">imisofts AI: the AI and security news that matters to your business, from the imisofts Newsdesk. '
        'Every Tuesday and Thursday.</p></div>\n'
        '      <div><ul class="home-nl-list">%s</ul>%s</div>\n'
        '    </div></div>\n'
        '    %s\n'
        '  </section>\n  ' + END) % (
            ''.join('<li>%s</li>' % p for p in NL.POINTS), NL.form_html('home', 'home'), NL.SCRIPT)


def main():
    p = os.path.join(ROOT, 'index.html')
    s = open(p, encoding='utf-8').read()
    orig = s
    if START in s:
        a, b = s.find(START), s.find(END) + len(END)
        s = s[:a] + BAND + s[b:]
    else:
        assert s.count(ANCHOR) == 1, 'homepage layout changed: contact section not found once'
        s = s.replace(ANCHOR, BAND + '\n\n  ' + ANCHOR, 1)
    for css in (NL.CSS, CSS):
        tag = css[:css.find('>') + 1]
        if tag in s:
            i = s.find(tag); j = s.find('</style>', i) + len('</style>')
            s = s[:i] + css + s[j:]
        else:
            s = s.replace('</head>', css + '\n</head>', 1)
    if s != orig:
        open(p, 'w', encoding='utf-8').write(s)
    print('homepage band:', 'updated' if s != orig else 'unchanged')


if __name__ == '__main__':
    main()
