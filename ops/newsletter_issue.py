#!/usr/bin/env python3
"""imisofts AI newsletter: build the draft of one issue from the stories the site just published.

Added 2026-12-06 (Sprint 2 of the imisofts AI plan: "email automation"). It only READS the repo and
writes four files into --out. It never edits a page, never commits and never sends an email.

What it does
  1. Collects the articles published since the previous issue was built, from content/affiliate and
     content/news. Built Monday for Tuesday: the 120 hours back to the Wednesday build. Built Wednesday
     for Thursday: the 48 hours back to the Monday build. So every story is considered once and none
     twice. A story older than 72 hours scores 0 on freshness, so it gets in only on merit.
  2. Scores each one 0 to 10 the way the sprint plan says: a primary-source gate, then impact (3),
     freshness (2), reader pull (2), our edge (2) and fit (1). The score is a first pass for the
     editor. A slate override file can change any score or pin a story to a slot.
  3. Fills the issue format: opening, big story, security watch, one move today, quick hits,
     From imisofts (a labelled house slot), reply question, signature.
  4. Writes issue.json (the structure), issue.html (the email body for Kit), preview.html (the same
     body as a page you can open in a browser), issue.txt (plain text) and slate.md (the scored slate,
     for the vault note "Newsletter Slate").

Send days: Tuesday and Thursday, 7:00 a.m. US Eastern (owner decision of 5 Dec 2026). Editions go out
automatically (owner decision of 7 Dec 2026).
Tone (owner, 7 Dec 2026): words a 5th grader understands; the subject and the first lines raise a real
question the reader wants answered, so they open and read on. Curiosity is fine, bait is not: the email
must answer what the subject asks, with no fake urgency. Owner, 7 Dec 2026: the emails must not look
salesy. So the subject reads like news a friend tells you, never like an offer: no price hook unless the
story is about a price, no commands ("do this today") in the subject or preview, plain links instead of
buttons, and the house slot is one quiet labelled line. The build warns when the opening or preview
reads above grade 6.
Rules it keeps: only our own published stories with their primary sources, the house slot is labelled,
no paid placement, no em dashes, every link carries utm_source=newsletter.

The editor file: content/newsletter/<send date>.json. It is optional. It can pin stories to slots, change
a score and set the subject, preview, opening line, the one move, the reply question and the house
headline. Committing it rebuilds the draft (see .github/workflows/newsletter-issue.yml).

Run from the repo root:
  python3 ops/newsletter_issue.py --send-date 2026-12-15 --out /tmp/issue
  python3 ops/newsletter_issue.py --send-date 2026-12-15 --overrides content/newsletter/2026-12-15.json
"""
import argparse, datetime, glob, html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://imisofts.com'
BEAT_NAMES = {'ai': 'AI', 'security': 'Security', 'ai-and-money': 'AI and money', 'tech': 'Tech',
              'outbound-compliance': 'Outbound compliance', 'outbound-tools': 'Outbound tools'}
# Thursday's house slot rotates through these (free tool, University, guide). No promises in the copy.
THURSDAY_ROTATION = [   # every line below was checked against the page it links to on 2026-12-06
    ('Free tool', 'Do ChatGPT, Gemini and Perplexity mention your brand?',
     'Ask them a buyer question live and see whether they name you or cite your website. Free, no sign-up.',
     '/ai-visibility-checker', 'Run the free check'),
    ('Guide', 'Lock down Microsoft 365 or Google Workspace',
     'A plain checklist for the two places most small companies keep their email and files.',
     '/blog/microsoft-365-google-workspace-security-checklist/', 'Read the checklist'),
    ('Free tool', 'Check your SPF, DKIM and DMARC in one click',
     'A free Chrome extension that reads any domain\'s email records and explains the fixes in plain English. No sign-up.',
     '/spf-dkim-dmarc-checker', 'Get the free checker'),
    ('Free tool', 'Score any website from 0 to 100',
     'Our free Website Authority Checker shows backlinks, referring domains and spam score for any domain. No sign-up.',
     '/website-authority-checker', 'Open the free checker'),
]
BEAT_ORDER = ['ai', 'ai-and-money', 'security', 'tech', 'outbound-compliance', 'outbound-tools', '']
# The advice section a business owner should act on, best first. Breach stories keep "what to do"
# for the people whose data was taken and "lessons for business" for our reader.
MOVE_SECTIONS = ['lessons-for-business', 'what-businesses-should-do', 'what-buyers-should-do', 'what-marketers-should-do',
                 'what-it-means-for-business', 'what-it-means-for-buyers', 'should-you-use-it', 'what-to-do']
DASHES = [chr(c) for c in (0x2012, 0x2013, 0x2014, 0x2015)]


def text_of(h):
    t = re.sub(r'<[^>]+>', ' ', h or '')
    return re.sub(r'\s+', ' ', html.unescape(t)).strip()


def load_stories():
    out = []
    for kind in ('affiliate', 'news'):
        for p in glob.glob(os.path.join(ROOT, 'content', kind, '*.json')):
            try:
                s = json.load(open(p, encoding='utf-8'))
            except Exception:
                continue
            if not isinstance(s, dict) or not s.get('slug') or not s.get('date'):
                continue
            s['_kind'] = kind
            out.append(s)
    return out


def published_at(spec):
    """Publish moment of a spec, UTC. The builder stamps the real time on the page; the spec holds only the day."""
    page = os.path.join(ROOT, 'blog', spec['slug'], 'index.html')
    try:
        m = re.search(r'"datePublished":\s*"([^"]+)"', open(page, encoding='utf-8').read())
        if m:
            t = datetime.datetime.fromisoformat(m.group(1).replace('Z', '+00:00'))
            if t.tzinfo is None:
                t = t.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=4)))
            return t.astimezone(datetime.timezone.utc)
    except (OSError, ValueError):
        pass
    try:
        return datetime.datetime.fromisoformat('%sT12:00:00+04:00' % str(spec.get('date'))[:10]).astimezone(datetime.timezone.utc)
    except ValueError:
        return None


def score(spec, now):
    """0 to 10, or None when the story fails the primary-source gate."""
    body = spec.get('body', '')
    ext = re.findall(r'href="https?://(?!imisofts\.com)[^"]+"', body)
    if len(ext) < 2:
        return None, ['fails the primary-source gate (fewer than 2 outside sources linked)']
    why = []
    title = (spec.get('title', '') + ' ' + spec.get('keywords', '')).lower()
    beat = spec.get('beat', '')
    impact = 1
    if re.search(r'breach|ransom|hack|outage|ban|fine|lawsuit|probe|price|pricing|deal|acquire|billion|million', title):
        impact += 1
    if beat in ('security', 'ai', 'ai-and-money'):
        impact += 1
    impact = min(impact, 3); why.append('impact %d of 3' % impact)
    age_h = (now - published_at(spec)).total_seconds() / 3600 if published_at(spec) else 999
    fresh = 2 if age_h <= 36 else 1 if age_h <= 72 else 0
    why.append('freshness %d of 2' % fresh)
    pull = 1                                   # no live search data in this script: the editor raises or lowers it
    why.append('reader pull %d of 2 (default, set by the editor)' % pull)
    edge = (1 if spec.get('key_numbers') else 0) + (1 if re.search(r'<table', body) else 0)
    why.append('our edge %d of 2' % edge)
    fit = 1 if beat in ('security', 'ai', 'ai-and-money', 'tech') else 0
    why.append('fit %d of 1' % fit)
    return impact + fresh + pull + edge + fit, why


DO_WORDS = set('ask test move tell brief keep list label give plan budget freeze check turn set review run use require write map train rotate back patch update block limit audit switch start stop remove add decide name expect treat watch separate log read'.split())


def one_move(spec):
    """One step from the article's own advice for a business, word for word. Prefers a step that
    starts with an instruction ("Test your own apps") over one that starts with an observation."""
    secs = re.split(r'<h2 id="([^"]+)"[^>]*>', spec.get('body', ''))
    found = {}
    for i in range(1, len(secs) - 1, 2):
        lis = [text_of(x) for x in re.findall(r'<li>(.*?)</li>', secs[i + 1], re.S)]
        if lis:
            found[secs[i]] = lis
    for hid in MOVE_SECTIONS:
        if hid in found:
            for li in found[hid]:
                if re.split(r'[^A-Za-z]+', li.strip(), maxsplit=1)[0].lower() in DO_WORDS:
                    return li
            return found[hid][0]
    return None


def url(path, campaign, slot):
    sep = '&' if '?' in path else '?'
    base = path if path.startswith('http') else SITE + path
    return '%s%sutm_source=newsletter&utm_medium=email&utm_campaign=%s&utm_content=%s' % (base, sep, campaign, slot)


def story_card(spec, campaign, slot):
    kp = [str(k) for k in (spec.get('key_points') or [])]
    if not kp:
        kp = [spec.get('desc', '')]
    return {'slug': spec['slug'], 'title': spec['title'], 'beat': BEAT_NAMES.get(spec.get('beat', ''), ''),
            'points': kp[:3], 'summary': kp[0],
            'url': url('/blog/%s/' % spec['slug'], campaign, slot)}


def house_slot(big, send_date, campaign):
    """Tuesday: the service that matches the big story. Thursday: a rotating free tool or guide."""
    if send_date.weekday() == 3:
        n = send_date.isocalendar()[1] % len(THURSDAY_ROTATION)
        kind, head, blurb, path, label = THURSDAY_ROTATION[n]
        return {'kind': kind, 'head': head, 'blurb': blurb, 'label': label, 'url': url(path, campaign, 'house')}
    href = (big.get('offer_box') or {}).get('href') if isinstance(big.get('offer_box'), dict) else None
    sys.path.insert(0, os.path.join(ROOT, 'ops'))
    try:
        import offer_box
        offers = offer_box.OFFERS
    except Exception:
        offers = {}
    if href not in offers:
        href = '/ai-automation' if '/ai-automation' in offers else None
    if not href:
        return None
    head, blurb, label = offers[href]
    return {'kind': 'Service', 'head': head, 'blurb': blurb, 'label': label, 'url': url(href, campaign, 'house')}


def grade(text):
    """Flesch-Kincaid grade level, rough. Used only to warn; the editor decides."""
    words = re.findall(r"[A-Za-z']+", text or '')
    if not words:
        return 0.0
    sentences = max(1, len(re.findall(r'[.!?]+', text)))
    def syl(w):
        w = w.lower().strip("'")
        n = len(re.findall(r'[aeiouy]+', w))
        if w.endswith('e') and not w.endswith(('le', 'ee')) and n > 1:
            n -= 1
        return max(1, n)
    sy = sum(syl(w) for w in words)
    return round(0.39 * len(words) / sentences + 11.8 * sy / len(words) - 15.59, 1)


def build(send_date, now, window_h, overrides):
    campaign = 'issue-%s' % send_date.isoformat()
    start = now - datetime.timedelta(hours=window_h)
    rows = []
    for s in load_stories():
        pa = published_at(s)
        if not pa or not (start <= pa <= now):
            continue
        sc, why = score(s, now)
        ov = (overrides.get('scores') or {}).get(s['slug'])
        if ov is not None:
            sc, why = ov, why + ['score set by the editor: %s' % ov]
        rows.append({'spec': s, 'score': sc, 'why': why})
    ok = sorted([r for r in rows if r['score'] is not None], key=lambda r: (-r['score'], BEAT_ORDER.index(r['spec'].get('beat', '') if r['spec'].get('beat', '') in BEAT_ORDER else ''), r['spec']['slug']))
    if not ok:
        return None, rows
    pin = overrides.get('pin') or {}
    by = {r['spec']['slug']: r for r in ok}
    big = by.get(pin.get('big')) or ok[0]
    sec = by.get(pin.get('security')) or next((r for r in ok if r['spec'].get('beat') == 'security' and r is not big), None)
    used = {big['spec']['slug']} | ({sec['spec']['slug']} if sec else set())
    hits = [by[s] for s in (pin.get('quick_hits') or []) if s in by and s not in used][:4]
    hits += [r for r in ok if r['spec']['slug'] not in used and r not in hits][:max(0, 4 - len(hits))]
    move_src = sec or big
    move = overrides.get('one_move') or one_move(move_src['spec']) or one_move(big['spec'])
    bigc = story_card(big['spec'], campaign, 'big-story')
    edition = 'Thursday' if send_date.weekday() == 3 else 'Tuesday' if send_date.weekday() == 1 else send_date.strftime('%A')
    title = big['spec']['title']
    q = (big['spec'].get('question') or '').strip()
    subject = overrides.get('subject') or (q if 15 <= len(q) <= 60 else title if len(title) <= 60 else re.sub(r':.*$', '', title).strip()[:60])
    sec_q = (sec['spec'].get('question') or '').strip() if sec else ''
    issue = {
        'send_date': send_date.isoformat(), 'edition': edition, 'campaign': campaign,
        'subject': subject,
        'preview': overrides.get('preview') or (('Also inside: ' + sec_q) if sec_q and len(sec_q) <= 97 else (bigc['points'][1] if len(bigc['points']) > 1 else bigc['summary']))[:140],
        'opening': overrides.get('opening') or (('Good morning. %s The answer is the first story below. After it: one security story to watch and one thing you can do today.' % q)
                                                 if q else ('Good morning. %s Below: what it means, one security story to watch and one move you can make today.' % bigc['summary'])),
        'big_story': bigc,
        'security_watch': story_card(sec['spec'], campaign, 'security-watch') if sec else None,
        'one_move': {'text': move, 'url': url('/blog/%s/' % move_src['spec']['slug'], campaign, 'one-move')} if move else None,
        'quick_hits': [story_card(r['spec'], campaign, 'quick-hit') for r in hits],
        'house': dict(house_slot(big['spec'], send_date, campaign) or {}, **{k: v for k, v in (overrides.get('house') or {}).items() if k in ('head', 'blurb')}) or None,
        'reply_question': overrides.get('reply_question') or 'One question for you: what is the AI or security problem you most want solved this month? Hit reply and tell me.',
        'sign_off': 'See you Thursday,' if send_date.weekday() == 1 else 'See you Tuesday,' if send_date.weekday() == 3 else 'Until next time,',
    }
    return issue, rows


# ---------- rendering ----------
# Email-safe: one column, tables, inline styles, system fonts, 16px text. Brand colours from the site
# (ink #0F172A, orange #F45407, hairline #E2E8F0, warm off-white ground). Orange is too light for small
# text on white, so labels use the darker #C2410C and links are ink with an underline.
T = "font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
P = 'margin:0 0 14px;font-size:16px;line-height:1.6;color:#334155;' + T
LABEL = 'margin:0 0 8px;font-size:13px;line-height:1.3;font-weight:700;color:#C2410C;' + T
LINK = 'color:#0F172A;font-weight:600;text-decoration:underline;'
BTN = 'display:inline-block;padding:12px 20px;background:#0F172A;color:#ffffff;border-radius:8px;text-decoration:none;font-weight:600;font-size:15px;line-height:1.2;' + T
RULE = '<tr><td style="padding:0 24px;"><div style="border-top:1px solid #E2E8F0;height:1px;line-height:1px;font-size:1px;">&nbsp;</div></td></tr>'
UNSUB = '{{ unsubscribe_url }}'          # Kit fills this in when it sends


def e(x):
    return html.escape(str(x), quote=True)


def block(inner, pad='24px 24px 10px'):
    return '<tr><td style="padding:%s;">%s</td></tr>' % (pad, inner)


def bullets(points):
    return ('<ul style="margin:0 0 16px;padding:0 0 0 20px;font-size:16px;line-height:1.6;color:#334155;%s">%s</ul>'
            % (T, ''.join('<li style="margin:0 0 8px;">%s</li>' % e(p) for p in points)))


def render_body(i, unsubscribe=UNSUB):
    d = datetime.date.fromisoformat(i['send_date'])
    big, sec, parts = i['big_story'], i.get('security_watch'), []
    parts.append(
        '<tr><td style="padding:22px 24px 16px;border-top:4px solid #F45407;">'
        '<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
        '<td style="padding:0 10px 0 0;vertical-align:middle;"><img src="%s/apple-touch-icon.png" width="32" height="32" alt="" style="display:block;border:0;"></td>'
        '<td style="vertical-align:middle;"><p style="margin:0;font-size:19px;line-height:1.2;font-weight:700;letter-spacing:-.01em;color:#0F172A;%s">imisofts AI</p>'
        '<p style="margin:2px 0 0;font-size:13px;line-height:1.3;color:#64748B;%s">%s edition, %s %d, %d</p></td>'
        '</tr></table></td></tr>' % (SITE, T, T, e(i['edition']), d.strftime('%B'), d.day, d.year))
    parts += [RULE, block('<p style="%s">%s</p>' % (P, e(i['opening'])), '20px 24px 6px'), RULE]
    parts.append(block(
        '<p style="%s">The big story%s</p>'
        '<p style="margin:0 0 12px;font-size:24px;line-height:1.25;font-weight:700;letter-spacing:-.01em;%s"><a href="%s" style="color:#0F172A;text-decoration:none;">%s</a></p>'
        '%s<p style="margin:0 0 14px;font-size:15px;%s"><a href="%s" style="%s">Read the full story</a></p>'
        % (LABEL, e(': ' + big['beat']) if big['beat'] else '', T, e(big['url']), e(big['title']), bullets(big['points']), T, e(big['url']), LINK)))
    if sec:
        parts += [RULE, block(
            '<p style="%s">Security watch</p>'
            '<p style="margin:0 0 10px;font-size:19px;line-height:1.3;font-weight:700;%s"><a href="%s" style="color:#0F172A;text-decoration:none;">%s</a></p>'
            '%s<p style="margin:0 0 14px;font-size:15px;%s"><a href="%s" style="%s">See what happened and what to do</a></p>'
            % (LABEL, T, e(sec['url']), e(sec['title']), bullets(sec['points']), T, e(sec['url']), LINK))]
    if i.get('one_move'):
        m = i['one_move']
        parts.append(block(
            '<table role="presentation" width="100%%" cellpadding="0" cellspacing="0"><tr>'
            '<td style="background:#FFF7ED;border-left:4px solid #F45407;padding:16px 18px 6px;">'
            '<p style="%s">One move today</p>'
            '<p style="margin:0 0 10px;font-size:18px;line-height:1.45;font-weight:600;color:#0F172A;%s">%s</p>'
            '<p style="margin:0 0 10px;font-size:15px;%s"><a href="%s" style="%s">Why, and the next steps</a></p>'
            '</td></tr></table>' % (LABEL, T, e(m['text']), T, e(m['url']), LINK), '10px 24px 20px'))
    if i.get('quick_hits'):
        rows = ''.join('<p style="margin:0 0 14px;font-size:15px;line-height:1.55;color:#475569;%s"><a href="%s" style="font-size:16px;%s">%s</a><br>%s</p>'
                       % (T, e(c['url']), LINK, e(c['title']), e(c['summary'])) for c in i['quick_hits'])
        parts += [RULE, block('<p style="%s">Quick hits</p>%s' % (LABEL, rows))]
    if i.get('house'):
        h = i['house']
        # Owner, 7 Dec 2026: the emails must not look salesy. The house slot is one quiet, labelled line.
        parts += [RULE, block(
            '<p style="margin:0 0 14px;font-size:14px;line-height:1.55;color:#64748B;%s"><strong style="color:#475569;">From imisofts:</strong> %s '
            '<a href="%s" style="color:#475569;text-decoration:underline;">%s</a></p>'
            % (T, e(h['blurb']), e(h['url']), e(h['label'])), '18px 24px 4px')]
    parts += [RULE, block('<p style="%s">%s</p>' % (P, e(i['reply_question'])), '22px 24px 0'),
              block('<p style="%s">%s<br>Zeeshan</p>'
                    '<p style="%s">P.S. Know someone who runs a business and worries about AI or security? Forward this to them. They can subscribe at <a href="%s" style="%s">imisofts.com/newsletter</a>.</p>'
                    '<p style="margin:0 0 4px;font-size:14px;line-height:1.55;color:#64748B;%s">Zeeshan Waheed<br>Founder and CEO, imisofts<br>'
                    '<a href="%s" style="color:#64748B;text-decoration:underline;">imisofts.com</a> | <a href="https://www.linkedin.com/in/izeeshanwaheed/" style="color:#64748B;text-decoration:underline;">LinkedIn</a></p>'
                    % (P, e(i['sign_off']), P, e(url('/newsletter/', i['campaign'], 'forward')), LINK, T, e(url('/', i['campaign'], 'signature'))), '8px 24px 22px')]
    foot = ''
    if unsubscribe:
        foot = ('<tr><td style="padding:14px 24px 4px;"><p style="margin:0;font-size:12px;line-height:1.5;color:#64748B;text-align:center;%s">'
                'You get imisofts AI because you signed up at imisofts.com. <a href="%s" style="color:#64748B;text-decoration:underline;">Unsubscribe</a></p></td></tr>' % (T, unsubscribe))
    # Full width on phones (owner feedback 8 Dec: the grey frame and rounded card made it look compact).
    # White all the way to the edges; on wide screens the column stops at 640px and stays centred.
    return ('<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="background:#ffffff;"><tr><td align="center" style="padding:0;">'
            '<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="max-width:640px;background:#ffffff;">%s</table>'
            '<table role="presentation" width="100%%" cellpadding="0" cellspacing="0" style="max-width:640px;">%s</table></td></tr></table>' % (''.join(parts), foot))


def render_preview(i):
    """The same body wrapped as a page, for reading in a browser. Not what Kit receives."""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex"><title>%s</title></head><body style="margin:0;background:#ffffff;">'
            '<div style="max-width:640px;margin:0 auto;padding:14px 24px 0;font:13px/1.5 -apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#64748B;">'
            '<b style="color:#0F172A;">Subject:</b> %s<br><b style="color:#0F172A;">Preview:</b> %s</div>%s</body></html>'
            % (e(i['subject']), e(i['subject']), e(i['preview']), render_body(i, unsubscribe='#')))


def render_text(i):
    L = ['imisofts AI, %s edition, %s' % (i['edition'], i['send_date']), '', i['opening'], '']
    def story(label, c):
        L.extend([label.upper(), c['title']] + ['- ' + p for p in c['points']] + ['Read: ' + c['url'], ''])
    story('The big story', i['big_story'])
    if i.get('security_watch'): story('Security watch', i['security_watch'])
    if i.get('one_move'): L.extend(['ONE MOVE TODAY', i['one_move']['text'], i['one_move']['url'], ''])
    if i.get('quick_hits'):
        L.append('QUICK HITS')
        for c in i['quick_hits']: L.extend(['- %s: %s' % (c['title'], c['summary']), '  ' + c['url']])
        L.append('')
    if i.get('house'):
        h = i['house']; L.extend(['From imisofts: ' + h['blurb'], h['url'], ''])
    L.extend([i['reply_question'], '', i['sign_off'], 'Zeeshan'])
    return '\n'.join(L)


def render_slate(i, rows, now, window_h, send_date):
    L = ['# Newsletter slate for %s' % send_date.isoformat(), '',
         'Built %s UTC from the %d hours before it. The score is a first pass out of 10: primary-source gate, then impact 3, freshness 2, reader pull 2, our edge 2, fit 1. Reader pull starts at 1 and the editor sets it. The editor may change any score or pin a story.'
         % (now.strftime('%Y-%m-%d %H:%M'), window_h), '',
         '| Score | Story | Beat | Notes |', '|---|---|---|---|']
    for r in sorted(rows, key=lambda r: (-(r['score'] if r['score'] is not None else -1), r['spec']['slug'])):
        s = r['spec']
        L.append('| %s | [%s](%s/blog/%s/) | %s | %s |' % ('out' if r['score'] is None else r['score'], s['title'].replace('|', '/'), SITE, s['slug'], s.get('beat', ''), '; '.join(r['why'])))
    if i:
        L += ['', '**Picked:** big story `%s`; security watch `%s`; quick hits %s.' % (
            i['big_story']['slug'], i['security_watch']['slug'] if i.get('security_watch') else 'none',
            ', '.join('`%s`' % c['slug'] for c in i['quick_hits']) or 'none'),
            '', '**Subject:** %s' % i['subject'], '', '**Preview:** %s' % i['preview']]
    else:
        L += ['', 'No story in the window passed the gate. No issue is built: an issue is never padded.']
    return '\n'.join(L) + '\n'


def default_window(now):
    """Hours back to the previous build: Monday reaches back to Wednesday, Wednesday back to Monday."""
    return {0: 120, 2: 48}.get(now.weekday(), 72)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--send-date', required=True, help='the day the issue goes out, YYYY-MM-DD')
    ap.add_argument('--now', help='build moment as ISO time (default: now, UTC)')
    ap.add_argument('--window-hours', type=int, help='default: back to the previous build (Mon 120, Wed 48, else 72)')
    ap.add_argument('--overrides', help='JSON file: {"scores": {slug: n}, "pin": {"big": slug, "security": slug, "quick_hits": [slugs]}, "subject", "preview", "opening", "one_move", "reply_question", "house": {"head", "blurb"}, "now": ISO time, "window_hours": n}')
    ap.add_argument('--out', default='newsletter-issue')
    a = ap.parse_args(argv)
    send_date = datetime.date.fromisoformat(a.send_date)
    overrides = {}
    if a.overrides and os.path.exists(a.overrides):
        overrides = json.load(open(a.overrides, encoding='utf-8'))
    # An editor file may fix the build moment, so a rebuild a day later picks the same stories.
    stamp = a.now or overrides.get('now')
    now = datetime.datetime.fromisoformat(stamp) if stamp else datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None: now = now.replace(tzinfo=datetime.timezone.utc)
    window_h = a.window_hours or overrides.get('window_hours') or default_window(now)
    issue, rows = build(send_date, now, window_h, overrides)
    os.makedirs(a.out, exist_ok=True)
    open(os.path.join(a.out, 'slate.md'), 'w', encoding='utf-8').write(render_slate(issue, rows, now, window_h, send_date))
    if not issue:
        print('no story in the window passed the gate: nothing to send (an issue is never padded)'); return 2
    htm, txt = render_body(issue), render_text(issue)
    blob = json.dumps(issue, ensure_ascii=False) + htm + txt
    if [d for d in DASHES if d in blob]:
        print('dash character found in the issue: fix the source story or the overrides'); return 1
    for name, data in (('issue.json', json.dumps(issue, ensure_ascii=False, indent=1)), ('issue.html', htm),
                       ('preview.html', render_preview(issue)), ('issue.txt', txt)):
        open(os.path.join(a.out, name), 'w', encoding='utf-8').write(data)
    for part in ('subject', 'preview', 'opening'):
        g = grade(issue[part])
        if g > 6:
            print('reading level: the %s reads at grade %.1f (aim for 6 or lower): %s' % (part, g, issue[part]))
    print('issue %s (%s): subject "%s" | big story %s | security %s | %d quick hits | %d candidates in %d hours'
          % (issue['send_date'], issue['edition'], issue['subject'], issue['big_story']['slug'],
             issue['security_watch']['slug'] if issue.get('security_watch') else 'none', len(issue['quick_hits']), len(rows), window_h))
    return 0


if __name__ == '__main__':
    sys.exit(main())
