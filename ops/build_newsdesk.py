#!/usr/bin/env python3
"""Build the newsdesk section. Added 2026-11-14 (SEO audit, item D1 and D2).

Writes /newsdesk/ (latest news with publish times), two beat pages, three editorial pages and a
news-only feed, and keeps their sitemap entries. Every file it writes lives under newsdesk/ (plus
its own lines in sitemap.xml). No other page is touched.

Called by ops/build_news.py at the end of every news build, inside try/except, so a problem here
can never block an article from publishing. Output depends only on the repo, so a rebuild with no
new article changes nothing.

Chrome (head, menu, footer) is copied from clients.html so the pages match the rest of the site.
A news spec may name its beat: "beat": "outbound-compliance" or "outbound-tools". Without it the
beat is guessed from the title, keywords and slug.

Later on 2026-11-14 (audit items D3 and the rest of D4): two trackers, one per beat, built from
content/news/tracker-rules.jsonl and content/news/tracker-prices.jsonl (one JSON row per line; a
broken line is skipped and reported, never fatal), and pictures in the news feed.

2026-11-15 (audit item "homepage Latest block"): the three Industry News cards in the homepage
block "Latest insights" show the three newest news stories. Only the link and the title of those
three cards change. If the block does not look as expected, the homepage is left alone.
"""
import glob, html, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://imisofts.com'
esc = lambda t: html.escape(t or '', quote=True)

BEATS = [
    {'slug': 'ai', 'name': 'AI',
     'line': 'Model launches, release dates, prices and limits, and AI agents: what changed and what it means for a business that uses AI.'},
    {'slug': 'security', 'name': 'Security',
     'line': 'Breaches, scams and phishing, post-quantum encryption, email security and AI-driven attacks, and what to fix first.'},
    {'slug': 'ai-and-money', 'name': 'AI and money',
     'line': 'AI jobs and layoffs, AI stocks and the bubble debate, robots and wages, and the economic signals business owners watch.'},
    {'slug': 'outbound-compliance', 'name': 'Outbound compliance',
     'line': 'The rules for calling, texting and emailing people you want to sell to: TCPA, A2P 10DLC, do not call lists, cold email laws and the regulators behind them.'},
    {'slug': 'outbound-tools', 'name': 'Tools outbound teams run on',
     'line': 'Changes to the platforms sales teams depend on: Twilio, HighLevel, Google, Microsoft, the AI models and what they cost.'},
    {'slug': 'tech', 'name': 'Tech',
     'line': 'Big tech, chips, games and the deals that move them, when the whole internet is talking about it.'},
]
# 2026-12-04: the four beats above (AI, Security, AI and money, Tech) were added for stories published from
# NEW_FROM on. A spec may name any beat; the guess uses the new beats only for specs dated NEW_FROM or later,
# so every older story keeps the beat, breadcrumb and listing it had.
NEW_FROM = '2026-12-05'
# Search titles of the beat pages (2026-12-05). The heading on the page stays the beat name.
BEAT_TITLES = {
    'ai': 'AI News: Model Launches, Prices and Agents | imisofts Newsdesk',
    'security': 'Security News: Breaches, Scams and Fixes | imisofts Newsdesk',
    'ai-and-money': 'AI and Money: Jobs, Stocks, the AI Economy | imisofts Newsdesk',
    'outbound-compliance': 'Outbound Compliance News: TCPA, 10DLC, Email | imisofts Newsdesk',
    'outbound-tools': 'Sales Tool News: Prices, Limits and Launches | imisofts Newsdesk',
    'tech': 'Tech News: Big Tech, Chips and Deals | imisofts Newsdesk',
}
_CORE = r'tcpa|can-spam|can spam|10dlc|a2p|robocall|stir.?shaken|do not call|do-not-call|\bdnc\b|telemarketing|toll.?free verification|caller id|opt.?out|consent|unsubscribe|sender (requirements|guidelines)|cold (email|calling) laws?|\bspam'
_CHANNEL = r'\bcall|dial|voice|\bsms\b|\btext|email|outreach|outbound|messag|whatsapp|linkedin|lead gen'
_RULE = r'\blaws?\b|legal|complian|gdpr|\bfcc\b|\bftc\b|regulat|ruling|lawsuit|settlement|penalt|\bfines?\b|\bban|\brules?\b|privacy|disclosure|registry|solicitation'
_TOOLS = r'pricing|\bprices?\b|\bapi\b|releas|launch|update|model|\bgpt|claude|gemini|twilio|highlevel|workspace|microsoft|outlook|gmail|hubspot|apollo|instantly|zoominfo|\bclay\b|n8n|openai|anthropic|deprecat|shutdown|\blimits?\b|outage|copilot|chatgpt|search console|whatsapp|linkedin'

def nl_box():
    """imisofts AI signup card in the newsdesk sidebar (added 2026-12-05). Markup and CSS come from
    ops/inject_newsletter.py, which also puts the shared script in the footer these pages copy."""
    import inject_newsletter as NL
    return NL.card_html("newsdesk", "newsdesk", "Stay ahead of AI in 5 minutes",
                        "The AI and security news that matters to your business, twice a week. Free.", points=True)

def guess_beat(text):
    if re.search(_CORE, text) or (re.search(_CHANNEL, text) and re.search(_RULE, text)): return 'outbound-compliance'
    if re.search(_TOOLS, text): return 'outbound-tools'
    return None

_SEC = r'secur|cyber|breach|hack|ransomware|phish|malware|vulnerab|exploit|pentest|encrypt|quantum|\brsa\b|zero.?day|dmarc|spoof|scam|fraud|password|passkey|\bmfa\b|\b2fa\b|deepfake'
_MONEY = r'stocks?\b|shares\b|market cap|valuation|\bipo\b|bubble|recession|econom|inflation|interest rates?|tariff|layoff|\bjobs?\b|wages|bitcoin|crypto|earnings|acquisition|acquires|merger|funding round|raises \$|trillion|billion'
_AI = r'\bai\b|\bgpt|chatgpt|openai|anthropic|claude|gemini|\bllms?\b|\bmodel|agent|copilot|grok|deepseek|llama|mistral|\bsora\b|\bveo\b|midjourney|superintelligence|\bagi\b'

def guess_beat_new(text):
    """The guess for specs dated NEW_FROM or later: compliance first, then security, money, AI, outbound tools, tech."""
    if re.search(_CORE, text) or (re.search(_CHANNEL, text) and re.search(_RULE, text)): return 'outbound-compliance'
    if re.search(_SEC, text): return 'security'
    if re.search(_MONEY, text): return 'ai-and-money'
    if re.search(_AI, text): return 'ai'
    if re.search(_TOOLS, text): return 'outbound-tools'
    return 'tech'

def beat_for(o):
    """The beat of a spec: the one it names, else the guess. Also used by ops/news_template.py for the breadcrumb."""
    if o.get('beat') in [b['slug'] for b in BEATS]: return o['beat']
    text = (str(o.get('title', '')) + ' ' + str(o.get('keywords', '')) + ' ' + str(o.get('slug', ''))).lower()
    if str(o.get('date', ''))[:10] >= NEW_FROM: return guess_beat_new(text)
    return guess_beat(text)

def load_news():
    out = []
    try:
        import news_affiliate as NA
    except Exception:
        NA = None
    files = glob.glob(os.path.join(ROOT, 'content', 'news', '*.json')) + glob.glob(os.path.join(ROOT, 'content', 'affiliate', '*.json'))
    for f in files:
        try: o = json.load(open(f, encoding='utf-8'))
        except Exception: continue
        if os.sep + 'affiliate' + os.sep in f and not (NA and NA.wants(o)): continue   # 2026-12-04: only affiliate stories that opted into news
        slug = o.get('slug'); page = os.path.join(ROOT, 'blog', str(slug), 'index.html')
        if not slug or not o.get('title') or not os.path.exists(page): continue
        h = open(page, encoding='utf-8').read()
        m = re.search(r'<meta property="article:published_time" content="(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d)"', h)
        stamp = m.group(1) if m else None                      # only articles the builder time-stamped carry an hour
        date = (stamp or str(o.get('date', '')))[:10]
        if not re.match(r'\d{4}-\d\d-\d\d$', date): continue
        beat = beat_for(o)
        im = re.search(r'<meta property="og:image" content="(https://imisofts\.com/assets/blog/[^"]+\.jpg)"', h)   # the article's own picture, if it has one
        out.append({'slug': slug, 'title': o['title'], 'desc': o.get('desc', ''), 'date': date, 'stamp': stamp, 'beat': beat,
                    'sort': stamp or (date + 'T00:00:00+04:00'), 'image': im.group(1) if im else None})
    out.sort(key=lambda a: (a['sort'], a['slug']), reverse=True)
    return out

MONTHS = 'January February March April May June July August September October November December'.split()
def when(a):
    y, m, d = a['date'].split('-'); day = '%s %d, %s' % (MONTHS[int(m) - 1], int(d), y)
    if not a['stamp']: return '<time datetime="%s">%s</time>' % (a['date'], day)
    hh, mm = int(a['stamp'][11:13]), a['stamp'][14:16]
    return '<time datetime="%s">%s, %d:%s %s GMT+4</time>' % (a['stamp'], day, (hh % 12) or 12, mm, 'AM' if hh < 12 else 'PM')

CSS = '''
.nd-page{--brand:#F45407;--ink:#404040;--body:#404040;--meta:#666666;--rule:#D0D0D0;--wash:#F5F5F5;--focus:#2563EB;color:var(--body);background:#fff;line-height:1.5;-webkit-font-smoothing:antialiased;overflow-wrap:break-word;padding:112px 0 88px}
.nd-page a{color:inherit;text-decoration:none}
.nd-page :focus-visible{outline:2px solid var(--focus);outline-offset:3px}
.nd-shell{max-width:1240px;margin:0 auto}
.nd-page h1,.nd-page h2,.nd-page h3{color:var(--ink);font-weight:600;letter-spacing:-.01em}
.nd-crumbs ol{list-style:none;display:flex;flex-wrap:wrap;gap:8px;font-size:13px;color:var(--meta);margin:0 0 10px;padding:0}
.nd-crumbs li+li::before{content:"/";margin-right:8px;color:#B0B0B0}
.nd-crumbs a:hover{text-decoration:underline;text-underline-offset:3px}
.nd-crumbs [aria-current]{color:var(--ink)}
.nd-mast{padding:0 0 18px}
.nd-mast h1{font-size:48px!important;line-height:1.12!important;font-weight:600;letter-spacing:-.02em;margin:0;max-width:24ch}
.nd-dek{font-size:17px;line-height:1.55;color:var(--body);max-width:64ch;margin:12px 0 0}
.nd-page .nd-links a,.nd-page .nd-box p a,.nd-prose a,.nd-fine a,.nd-how a{color:var(--ink);text-decoration:underline;text-decoration-color:#B0B0B0;text-underline-offset:3px}
.nd-page .nd-links a:hover,.nd-page .nd-box p a:hover,.nd-prose a:hover,.nd-fine a:hover,.nd-how a:hover{text-decoration-color:var(--ink)}
.nd-beats{display:flex;gap:0 26px;overflow-x:auto;scrollbar-width:none;border-bottom:1px solid var(--rule);margin:0 0 28px}
.nd-beats::-webkit-scrollbar{display:none}
.nd-beats a{flex:none;padding:10px 0 9px;font-size:15px;color:var(--ink);white-space:nowrap;border-bottom:3px solid transparent;margin-bottom:-1px}
.nd-beats a:hover{text-decoration:underline;text-underline-offset:3px}
.nd-beats a[aria-current]{font-weight:600;border-bottom-color:var(--brand)}
.nd-rule{border:0;border-top:1px solid var(--rule);margin:0 0 32px}
.rt-time{display:block;font-size:12px;line-height:1.4;color:var(--meta);margin-top:6px;font-variant-numeric:tabular-nums}
.rt-kick{font-size:12px;line-height:1.4;color:var(--meta);margin:0 0 6px}
.rt-kick span+span::before{content:"\\00B7";margin:0 6px}
.rt-img img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:var(--wash)}
.nd-page a:hover h2,.nd-page a:hover h3,.nd-page h2 a:hover,.nd-page h3 a:hover{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
.rt-hero{display:grid;grid-template-columns:296px minmax(0,1fr) 300px;gap:0 28px;align-items:start}
.rt-hero-text h2{font-size:32px;line-height:1.25;margin:0 0 10px}
.rt-hero-text p.rt-sum{font-size:14px;line-height:1.43;margin:0}
.rt-hero .rt-img{grid-column:2}
.rt-hero-side{grid-column:3;grid-row:1/3}
.rt-three{grid-column:1/3;list-style:none;margin:28px 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 28px}
.rt-three h3,.rt-col h3{font-size:18px;line-height:1.44;margin:0}
.rt-band{border:0;border-top:1px solid var(--rule);margin:28px 0 20px}
.rt-cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 28px}
.rt-col{display:flex;flex-direction:column;gap:20px}
.rt-col .rt-img{margin-bottom:10px}
.rt-river-wrap{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:0 56px;margin-top:40px;border-top:1px solid var(--rule);padding-top:8px}
.rt-river{min-width:0}
.rt-river h2.rt-sec{font-size:22px;line-height:1.3;margin:16px 0 4px}
.rt-list{list-style:none;margin:0;padding:0}
.rt-list li{border-bottom:1px solid var(--rule)}
.rt-item{display:grid;grid-template-columns:minmax(0,1fr) 236px;gap:0 36px;padding:20px 0}
.rt-item--text{grid-template-columns:minmax(0,1fr)}
.rt-item h3{font-size:18px;line-height:1.44;margin:0 0 8px}
.rt-item p.rt-sum{font-size:15px;line-height:1.6;margin:0;color:var(--body)}
.nd-links{display:flex;flex-wrap:wrap;gap:8px 28px;margin:0;padding:20px 0 0;font-size:15px}
.nd-desk{align-self:start}
.nd-page .imi-nl-card{margin:0;padding:22px;border:1px solid var(--rule);border-top:3px solid var(--ink);border-radius:0;background:#fff;box-shadow:none}
.nd-page .imi-nl-card .imi-nl-kicker,.nd-page .imi-nl-card .imi-nl-title{color:var(--ink)}
.nd-page .imi-nl-card .imi-nl-title{font-size:21px}
.nd-page .imi-nl-card .imi-nl-sub,.nd-page .imi-nl-card .imi-nl-points li{color:var(--body)}
.nd-page .imi-nl-card .imi-nl-points li::before{border-color:var(--ink)}
.nd-page .imi-nl-card .imi-nl-input,.nd-page .imi-nl-card .imi-nl-btn{border-radius:4px}
.rt-hero-side .imi-nl-row,.nd-sub .imi-nl-row{flex-direction:column}
.rt-hero-side .imi-nl-btn,.nd-sub .imi-nl-btn{width:100%}
.rt-three li,.rt-c,.rt-item{position:relative}
.rt-three h3 a::after,.rt-c h3 a::after,.rt-item h3 a::after{content:"";position:absolute;inset:0}
.nd-box{margin-top:28px}
.nd-box h2{font-size:18px;margin:0;padding:0 0 10px;border-bottom:1px solid var(--rule);line-height:1.4}
.nd-box ul{list-style:none;margin:0;padding:0}
.nd-box li{border-bottom:1px solid var(--rule)}
.nd-box li a{display:block;padding:12px 0}
.nd-box li span{display:block;font-size:15px;font-weight:600;color:var(--ink);line-height:1.4}
.nd-box li small{display:block;font-size:13px;color:var(--meta);margin-top:2px;line-height:1.5}
.nd-box li a:hover span{text-decoration:underline;text-underline-offset:3px}
.nd-box p{font-size:14px;line-height:1.6;color:var(--body);margin:12px 0 0}
.nd-desk--top .nd-box:first-child{margin-top:0}
.rt-river-wrap>.nd-desk{padding-top:18px}
.nd-grid{display:grid;grid-template-columns:minmax(0,1fr) 300px;grid-template-areas:"list sub" "list desk";grid-template-rows:auto 1fr;gap:0 56px}
.nd-feed{grid-area:list;min-width:0}
.nd-sub{grid-area:sub;align-self:start}
.nd-grid>.nd-desk{grid-area:desk}
.nd-feedhead{display:flex;align-items:baseline;justify-content:space-between;gap:4px 24px;flex-wrap:wrap;padding:28px 0 0}
.nd-feedhead h2{font-size:22px;margin:0;line-height:1.3}
.nd-feedhead p{font-size:13px;color:var(--meta);margin:0}
.nd-rows{list-style:none;margin:8px 0 0;padding:0}
.nd-rows li{border-bottom:1px solid var(--rule)}
.nd-row{display:block;padding:16px 0}
.nd-row strong{display:block;font-size:18px;line-height:1.44;font-weight:600;color:var(--ink)}
a.nd-row:hover strong{text-decoration:underline;text-underline-offset:3px}
.nd-m{display:flex;flex-wrap:wrap;gap:2px 12px;margin-top:4px;font-size:12px;line-height:1.5;color:var(--meta)}
.nd-x{display:block;margin-top:4px;font-size:15px;line-height:1.6;color:var(--body)}
.nd-prose{grid-area:list;max-width:68ch;padding:0 0 24px}
.nd-prose h2{font-size:24px;margin:34px 0 10px;line-height:1.3}
.nd-prose h2:first-child{margin-top:0}
.nd-prose p,.nd-prose li{font-size:17px;line-height:1.7;color:var(--body)}
.nd-prose p{margin:0 0 16px}
.nd-prose ul{margin:0 0 18px;padding-left:22px}
.nd-prose li{margin-bottom:8px}
.nd-note{margin-top:32px;padding:16px 18px;border-left:3px solid var(--brand);background:var(--wash);font-size:15px;color:var(--body)}
.nd-trackmeta{display:flex;flex-wrap:wrap;gap:6px 24px;font-size:14px;color:var(--meta);margin:0 0 14px}
.nd-trackmeta b{color:var(--ink);font-weight:600}
.nd-track{width:100%;border-collapse:collapse;table-layout:fixed;font-size:15px;border-top:1px solid var(--ink)}
.nd-track th{text-align:left;font-size:13px;font-weight:600;color:var(--ink);padding:12px 14px 10px 0;border-bottom:1px solid var(--rule)}
.nd-track td{padding:16px 14px 16px 0;vertical-align:top;border-bottom:1px solid var(--rule);color:var(--body);line-height:1.55}
.nd-track th:nth-child(1){width:13%}.nd-track th:nth-child(2){width:18%}.nd-track th:nth-child(4){width:13%}.nd-track th:nth-child(5){width:21%}
.nd-track time,.nd-track strong{display:block;color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.nd-track td small{display:block;font-size:13px;color:var(--meta);margin-top:3px;line-height:1.45}
.nd-track td a{display:block;color:var(--ink);text-decoration:underline;text-decoration-color:#B0B0B0;text-underline-offset:3px;font-size:14px;line-height:1.45}
.nd-track td a:hover{text-decoration-color:var(--ink)}
.nd-track td a+a{margin-top:8px}
.nd-how{margin-top:40px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px 48px}
.nd-how h3{font-size:18px;margin:0 0 10px;padding:0 0 10px;border-bottom:1px solid var(--rule)}
.nd-how p{font-size:15px;color:var(--body);margin:0 0 10px}
.nd-actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}
.nd-btn{display:inline-flex;align-items:center;justify-content:center;min-height:48px;border-radius:4px;padding:12px 22px;font-size:15px;font-weight:600;line-height:1.2}
.nd-btn-primary{background:#D24704;color:#fff!important}
.nd-btn-primary:hover{background:#B53C03}
.nd-btn-secondary{background:#fff;color:var(--ink)!important;border:1px solid var(--rule)}
.nd-btn-secondary:hover{border-color:var(--ink)}
.nd-fine{font-size:14px;color:var(--meta);margin:28px 0 0}
@media (min-width:901px){.nd-sticky{position:sticky;top:96px}}
@media (max-width:1100px){.rt-hero{grid-template-columns:minmax(0,1fr) minmax(0,1.3fr)}.rt-hero-side{grid-column:1/-1;grid-row:auto;margin-top:28px;order:3}.rt-three{grid-column:1/-1;order:2}.rt-cards{grid-template-columns:repeat(2,minmax(0,1fr));gap:28px}}
@media (max-width:900px){.rt-river-wrap,.nd-grid{grid-template-columns:minmax(0,1fr)}.nd-grid{grid-template-areas:"sub" "list" "desk";grid-template-rows:auto}
.nd-desk{margin-top:16px}
.nd-track,.nd-track tbody,.nd-track tr,.nd-track td{display:block;width:auto}.nd-track thead{display:none}
.nd-track tr{padding:16px 0;border-bottom:1px solid var(--rule)}.nd-track td{padding:0;border:0}.nd-track td+td{margin-top:12px}
.nd-track td[data-th]::before{content:attr(data-th);display:block;font-size:12.5px;font-weight:600;color:var(--meta);margin-bottom:2px}
.nd-track td.nd-empty{display:none}.nd-how{grid-template-columns:minmax(0,1fr)}}
@media (max-width:767px){.nd-page{padding:88px 0 56px}.nd-mast{padding-bottom:12px}.nd-mast h1{font-size:30px!important}.nd-dek{font-size:15.5px;margin-top:8px}
.nd-beats{margin:0 -16px 20px;padding:0 16px;gap:0 22px;-webkit-mask-image:linear-gradient(90deg,#000 82%,transparent);mask-image:linear-gradient(90deg,#000 82%,transparent)}
.nd-beats a:last-child{margin-right:40px}
.rt-hero{grid-template-columns:minmax(0,1fr)}.rt-hero .rt-img{grid-column:1;grid-row:1;margin:0 -16px 14px}
.rt-hero-text{order:1}.rt-hero-text h2{font-size:24px;line-height:1.25;margin-bottom:8px}.rt-hero-text p.rt-sum{font-size:15px;line-height:1.5}
.rt-hero-side{margin:24px 0 4px}.nd-page .imi-nl-card{padding:20px 18px}.nd-page .imi-nl-card .imi-nl-title{font-size:20px}
.rt-three{grid-template-columns:minmax(0,1fr);margin-top:12px;border-bottom:1px solid var(--rule)}.rt-three li{padding:14px 0;border-top:1px solid var(--rule)}
.rt-band{display:none}.rt-cards{display:block}.rt-col{display:block}
.rt-c{display:grid;grid-template-columns:minmax(0,1fr) 104px;column-gap:14px;align-items:start;padding:14px 0;border-top:1px solid var(--rule)}
.rt-c .rt-img{grid-column:2;grid-row:1/3;margin:0}.rt-c h3{grid-column:1;grid-row:1}.rt-c .rt-time{grid-column:1;grid-row:2}
.rt-c--text{grid-template-columns:minmax(0,1fr)}
.rt-c .rt-img img,.rt-item .rt-img img{border-radius:4px}
.rt-three h3,.rt-col h3,.rt-item h3,.nd-row strong{font-size:16.5px;line-height:1.38}
.rt-river-wrap{margin-top:0;border-top:1px solid var(--rule);padding-top:0}
.rt-river h2.rt-sec{font-size:20px;margin:28px 0 0;padding-bottom:10px;border-bottom:1px solid var(--ink)}
.rt-item{grid-template-columns:minmax(0,1fr) 104px;gap:0 14px;padding:14px 0}.rt-item--text{grid-template-columns:minmax(0,1fr)}
.rt-item>div{display:flex;flex-direction:column;min-width:0}.rt-item h3{order:1;margin:0 0 4px}
.rt-item .rt-kick{order:2;margin:0;display:flex;gap:0 8px;white-space:nowrap;min-width:0}.rt-item .rt-kick span+span::before{content:none}.rt-item .rt-kick span:last-child{order:-1;flex:none}.rt-item .rt-kick span:first-child:not(:last-child){overflow:hidden;text-overflow:ellipsis;min-width:0}.rt-item .rt-kick span:first-child:not(:last-child)::before{content:"\\00B7";margin-right:8px}.rt-item p.rt-sum{display:none}
.rt-list li:last-child{border-bottom:0}.nd-links{border-top:1px solid var(--rule)}
.nd-box{margin-top:32px}.nd-prose p,.nd-prose li{font-size:16.5px}}
'''

def chrome():
    s = open(os.path.join(ROOT, 'clients.html'), encoding='utf-8').read()
    a, b = s.find('<main'), s.find('</main>') + 7
    head_body, tail = s[:a], s[b:]
    tail = re.sub(r'<script>\s*\(function\(\)\{\s*var items=\[\]\.slice\.call\(document\.querySelectorAll\(\'\.cl-item.*?</script>\s*', '', tail, flags=re.S)
    assert 'cl-item' not in tail
    return head_body, tail

def render(path, title, desc, main, ld):
    head_body, tail = chrome(); url = SITE + path; s = head_body
    def sub(rx, new, n=1):
        nonlocal s
        s2, k = re.subn(rx, lambda m: new, s, count=n, flags=re.S); assert k >= 1, rx; s = s2
    sub(r'<title>.*?</title>', '<title>%s</title>' % esc(title))
    sub(r'<meta name="description" content="[^"]*">', '<meta name="description" content="%s">' % esc(desc))
    sub(r'<link rel="canonical" href="[^"]*">', '<link rel="canonical" href="%s">' % url)
    sub(r'<meta property="og:url" content="[^"]*">', '<meta property="og:url" content="%s">' % url)
    for p in ('og:title', 'twitter:title'): sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s">' % ('property' if p.startswith('og') else 'name', p, esc(title)))
    for p in ('og:description', 'twitter:description'): sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s">' % ('property' if p.startswith('og') else 'name', p, esc(desc)))
    for p in ('og:image', 'twitter:image'): sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="%s/og-image.jpg">' % ('property' if p.startswith('og') else 'name', p, SITE))
    for p in ('og:image:alt', 'twitter:image:alt'): sub(r'<meta (property|name)="%s" content="[^"]*">' % p, '<meta %s="%s" content="imisofts">' % ('property' if p.startswith('og') else 'name', p))
    sub(r'<script type="application/ld\+json">.*?</script>', '<script type="application/ld+json">\n' + json.dumps(ld, indent=1, ensure_ascii=False) + '\n</script>')
    sub(r'<style id="clients-page">.*?</style>', '<style id="newsdesk-page">' + CSS + '</style>')
    sub(r'</head>', '<link rel="alternate" type="application/rss+xml" title="imisofts Newsdesk" href="/newsdesk/feed.xml">\n</head>')
    return put(os.path.join(ROOT, path.strip('/'), 'index.html'), s + main + tail)

def put(out, content):
    """Write only when the content differs, so a rebuild with nothing new changes no file."""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        if open(out, encoding='utf-8').read() == content: return out
    except OSError: pass
    open(out, 'w', encoding='utf-8').write(content); return out

def crumbs(items):
    lis = ''.join('<li><a href="%s">%s</a></li>' % (u, esc(n)) if u else '<li aria-current="page">%s</li>' % esc(n) for n, u in items)
    return '<nav class="nd-crumbs" aria-label="Breadcrumb"><ol>%s</ol></nav>' % lis
def ld_page(path, name, desc, trail, extra=None):
    g = [{"@type": "CollectionPage" if extra else "WebPage", "@id": SITE + path + "#webpage", "url": SITE + path, "name": name, "description": desc, "inLanguage": "en",
          "isPartOf": {"@id": SITE + "/#website"}, "publisher": {"@id": SITE + "/#organization"}, "breadcrumb": {"@id": SITE + path + "#breadcrumb"}},
         {"@type": "BreadcrumbList", "@id": SITE + path + "#breadcrumb", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + (u or path)} for i, (n, u) in enumerate(trail)]}]
    if extra: g[0]["mainEntity"] = {"@id": SITE + path + "#list"}; g.append(extra)
    if path == '/newsdesk/':
        g[0]["about"] = {"@id": SITE + "/newsdesk/#newsdesk"}
        g.append({"@type": "NewsMediaOrganization", "@id": SITE + "/newsdesk/#newsdesk", "name": "imisofts Newsdesk", "url": SITE + "/newsdesk/",
                  "parentOrganization": {"@id": SITE + "/#organization"}, "publishingPrinciples": SITE + "/newsdesk/editorial-standards/",
                  "ethicsPolicy": SITE + "/newsdesk/editorial-standards/", "verificationFactCheckingPolicy": SITE + "/newsdesk/how-we-report/",
                  "correctionsPolicy": SITE + "/newsdesk/corrections/", "actionableFeedbackPolicy": SITE + "/newsdesk/corrections/",
                  "masthead": SITE + "/author/zeeshan-waheed/",
                  "contactPoint": {"@type": "ContactPoint", "contactType": "Newsroom", "email": "growth@imisofts.com"}})
    return {"@context": "https://schema.org", "@graph": g}
def itemlist(path, arts):
    return {"@type": "ItemList", "@id": SITE + path + "#list", "numberOfItems": len(arts), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": "%s/blog/%s/" % (SITE, a['slug']), "name": a['title']} for i, a in enumerate(arts)]}
bname = {b['slug']: b['name'] for b in BEATS}

def clock(a):
    if not a['stamp']: return ''
    hh, mm = int(a['stamp'][11:13]), a['stamp'][14:16]
    return '<time datetime="%s">%d:%s %s</time>' % (a['stamp'], (hh % 12) or 12, mm, 'AM' if hh < 12 else 'PM')

def dayname(iso):
    y, m, d = iso.split('-'); return '%s %d, %s' % (MONTHS[int(m) - 1], int(d), y)

def mast(trail, h1, dek, byline='', hid='nd-title'):
    return ('<header class="nd-mast">' + crumbs(trail) + '<h1 id="%s">%s</h1><p class="nd-dek">%s</p>%s</header>'
            % (hid, esc(h1), esc(dek), ('<p class="nd-byline">%s</p>' % byline) if byline else ''))

def beatnav(news, current=None):
    items = [('/newsdesk/', 'All news', current == 'all')] + [('/newsdesk/%s/' % b['slug'], b['name'], current == b['slug']) for b in live_beats(news)]
    return ('<nav class="nd-beats" aria-label="Newsdesk sections">' +
            ''.join('<a href="%s"%s>%s</a>' % (u, ' aria-current="page"' if on else '', esc(n)) for u, n, on in items) + '</nav>')

def story(a, chip=True):
    """One row: the headline, then its publish time (when stored) and beat."""
    meta = clock(a) + (('<span>%s</span>' % esc(bname[a['beat']])) if chip and a['beat'] else '')
    return '<li><a class="nd-row" href="/blog/%s/"><strong>%s</strong>%s</a></li>' % (a['slug'], esc(a['title']), ('<span class="nd-m">%s</span>' % meta) if meta else '')

# ---- 2026-12-05 newsdesk design, after Zeeshan asked for the Reuters look: a plain section title, a beat bar,
# a top story (headline, summary, time) beside its picture with the signup box in the right column, three
# headlines under it (on phones and tablets the signup box comes after those three headlines), a row of four picture cards, then a river of stories with a summary and a thumbnail.
# Grey text (#404040), hairline rules, square pictures. Brand orange only on the current beat and the button.
def rtime(a):
    return '<time class="rt-time" datetime="%s"%s>%s</time>' % (a['stamp'] or a['date'], ' data-rel' if a['stamp'] else '', dayname(a['date']))

def rimg(a, eager=False):
    img = a.get('image') or ''
    img = img.replace(SITE, '') if img.startswith(SITE + '/assets/') else ''
    if not img: return ''
    return ('<a class="rt-img" href="/blog/%s/" tabindex="-1" aria-hidden="true"><img src="%s" alt="" width="1200" height="675" %s decoding="async"></a>'
            % (a['slug'], esc(img), 'fetchpriority="high"' if eager else 'loading="lazy"'))

def rhead(a, tag='h3'):
    return '<%s><a href="/blog/%s/">%s</a></%s>' % (tag, a['slug'], esc(a['title']), tag)

REL_JS = ('<script>(function(){var n=Date.now();document.querySelectorAll(".nd-page time[data-rel]").forEach(function(t){'
          'var d=Date.parse(t.getAttribute("datetime"));if(!d)return;var m=Math.round((n-d)/60000);if(m<0||m>=1440)return;'
          'var h=Math.round(m/60);t.textContent=m<60?(m<2?"1 min ago":m+" mins ago"):(h<2?"1 hour ago":h+" hours ago");});'
          'var b=document.querySelector(".nd-beats"),c=b&&b.querySelector("[aria-current]");if(b&&c&&b.scrollWidth>b.clientWidth)b.scrollLeft=Math.max(0,c.offsetLeft-b.offsetLeft-16);'
          '})();</script>\n')

def front(pool, beats=True, desk='', river_title='Latest news'):
    """The Reuters-style front for /newsdesk/ and each beat page. Returns the html and the stories shown, in order."""
    if not pool: return '', []
    hero, rest = pool[0], pool[1:]
    three, rest = rest[:3], rest[3:]
    cards = [a for a in rest if a.get('image')][:4]
    rest = [a for a in rest if a not in cards]
    texts, rest = rest[:len(cards)], rest[len(cards):]
    river = rest[:16]
    pic = rimg(hero, True)
    h = ['<section class="rt-hero" aria-label="Top story"><div class="rt-hero-text"%s>%s<p class="rt-sum">%s</p>%s</div>%s'
         % ('' if pic else ' style="grid-column:1/3"', rhead(hero, 'h2'), esc(hero['desc']), rtime(hero), pic),
         '<aside class="rt-hero-side" aria-label="Newsletter">' + nl_box() + '</aside>']
    if three: h.append('<ul class="rt-three">' + ''.join('<li>' + rhead(a) + rtime(a) + '</li>' for a in three) + '</ul>')
    h.append('</section>')
    if cards:
        h.append('<hr class="rt-band"><section class="rt-cards" aria-label="More top stories">')
        for i, a in enumerate(cards):
            t = texts[i] if i < len(texts) else None
            h.append('<div class="rt-col"><div class="rt-c">' + rimg(a) + rhead(a) + rtime(a) + '</div>'
                     + (('<div class="rt-c rt-c--text">' + rhead(t) + rtime(t) + '</div>') if t else '') + '</div>')
        h.append('</section>')
    items = []
    for a in river:
        th = rimg(a)
        kick = (('<span>%s</span>' % esc(bname[a['beat']])) if beats and a['beat'] else '') + '<span>' + rtime(a).replace('class="rt-time" ', '') + '</span>'
        items.append('<li><article class="rt-item%s"><div><p class="rt-kick">%s</p>%s<p class="rt-sum">%s</p></div>%s</article></li>'
                     % ('' if th else ' rt-item--text', kick, rhead(a), esc(a['desc']), th))
    h.append('<div class="rt-river-wrap"><section class="rt-river" aria-labelledby="nd-latest"><h2 class="rt-sec" id="nd-latest">%s</h2><ul class="rt-list">%s</ul>'
             '<p class="nd-links"><a href="/blog">All articles in the blog</a><a href="/newsdesk/feed.xml">RSS feed</a></p></section>%s</div>'
             % (esc(river_title), ''.join(items), desk))
    shown = [hero] + three + [x for i, a in enumerate(cards) for x in ([a] + ([texts[i]] if i < len(texts) else []))] + river
    return ''.join(h), shown

DESK_LINKS = (('how-we-report', 'How we report', 'Where a story starts and how we check it.'),
              ('editorial-standards', 'Editorial standards', 'Sources, accuracy, opinion, and what we sell.'),
              ('corrections', 'Corrections', 'How to tell us we got something wrong.'))

def side_desk(trackers=(), top=False):
    t = ('<div class="nd-box"><h2>Trackers</h2><ul>%s</ul></div>' % ''.join(
        '<li><a href="/newsdesk/%s/"><span>%s</span><small>%d dated changes</small></a></li>' % (s, esc(n), k) for s, n, k in trackers)) if trackers else ''
    about = ('<div class="nd-box"><h2>About this desk</h2><p>Every story is checked at the primary source and shows the date and time we published it. '
             'Editor: <a href="/author/zeeshan-waheed/">Zeeshan Waheed</a>. Tips and corrections: <a href="mailto:growth@imisofts.com">growth@imisofts.com</a>.</p><ul>%s</ul></div>'
             % ''.join('<li><a href="/newsdesk/%s/"><span>%s</span><small>%s</small></a></li>' % x for x in DESK_LINKS))
    return '<aside class="nd-desk%s" aria-label="About the newsdesk">' % (' nd-desk--top' if top else '') + t + about + '</aside>'

def side_sub():
    return '<div class="nd-sub">' + nl_box() + '</div>'

TRACKERS = [
    {'slug': 'outbound-rules-tracker', 'file': 'tracker-rules.jsonl', 'beat': 'outbound-compliance', 'name': 'Outbound rules tracker',
     'title': 'Outbound Rules Tracker: Call, Text and Email Law Changes',
     'desc': 'A dated log of law, regulator, court and carrier rule changes for sales calls, texts and email. Every row links the primary source and our story.',
     'lead': 'Law, regulator, court and carrier changes that affect sales calls, texts and email. Every row links the primary source and the story where we reported it.',
     'card': 'Every rule change we have reported for sales calls, texts and email, in one dated table.',
     'who': 'Who and where', 'tail': 'This is general information, not legal advice.'},
    {'slug': 'outbound-price-tracker', 'file': 'tracker-prices.jsonl', 'beat': 'outbound-tools', 'name': 'Outbound tool price tracker',
     'title': 'Outbound Tool Price Tracker: Price and Limit Changes',
     'desc': 'A dated log of price, limit and shutdown changes in the AI models, voice tools, email platforms and CRMs outbound teams run on, each with its source.',
     'lead': 'Price, limit and shutdown changes in the tools outbound teams run on: AI models, voice and phone AI, email platforms, CRMs and messaging. Every row links the vendor\'s own page and our story.',
     'card': 'Every price, limit and shutdown change we have reported for outbound tools, in one dated table.',
     'who': 'Vendor and product', 'tail': 'Prices are the list prices the vendor published. Your contract may differ.'},
]
_ISO = re.compile(r'\d{4}-\d\d-\d\d$')

def load_rows(t):
    """Rows of one tracker, newest first. A line that is not valid JSON, misses a field, or names a story that has no page is skipped and reported."""
    rows = []
    try: lines = open(os.path.join(ROOT, 'content', 'news', t['file']), encoding='utf-8').read().split('\n')
    except OSError: return rows
    for i, l in enumerate(lines):
        if not l.strip(): continue
        try:
            r = json.loads(l)
            ok = (_ISO.match(str(r.get('date', ''))) and _ISO.match(str(r.get('added', ''))) and (not r.get('effective') or _ISO.match(str(r['effective'])))
                  and all(str(r.get(k, '')).strip() for k in ('who', 'place', 'type', 'change', 'date_label', 'source_name', 'story'))
                  and str(r.get('source_url', '')).startswith('https://') and re.match(r'[a-z0-9-]+$', str(r['story']))
                  and os.path.exists(os.path.join(ROOT, 'blog', r['story'], 'index.html')))
            if not ok: raise ValueError('a field is missing or wrong')
        except Exception as e:
            print('tracker: line %d of %s skipped (%s)' % (i + 1, t['file'], e)); continue
        rows.append(r)
    rows.sort(key=lambda r: (r['date'], r['added'], r['story'], r['change']), reverse=True)
    return rows

def day(iso, month_only=False):
    y, m, d = iso.split('-')
    return '%s %s' % (MONTHS[int(m) - 1], y) if month_only else '%s %d, %s' % (MONTHS[int(m) - 1][:3], int(d), y)

def story_title(slug):
    try: h = open(os.path.join(ROOT, 'blog', slug, 'index.html'), encoding='utf-8').read()
    except OSError: return slug
    m = re.search(r'<h1[^>]*>(.*?)</h1>', h, re.S)
    return html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip() if m else slug

def tracker_page(t, rows, news=()):
    p = '/newsdesk/' + t['slug'] + '/'; trs = []
    for r in rows:
        mo = r.get('date_precision') == 'month'
        sub = ' &middot; '.join(esc(x) for x in (r['place'], r.get('channel'), r['type']) if x)
        key = ('<td data-th="Key date"><strong><time datetime="%s">%s</time></strong><small>%s</small></td>' % (r['effective'], day(r['effective']), esc(r.get('effective_label') or 'Key date'))) if r.get('effective') else '<td class="nd-empty"></td>'
        trs.append('<tr><td data-th="Date"><time datetime="%s">%s</time><small>%s</small></td><td data-th="%s"><strong>%s</strong><small>%s</small></td><td data-th="What changed">%s</td>%s'
                   '<td data-th="Source and story"><a href="%s" rel="noopener">Source: %s</a><a href="/blog/%s/">Our story: %s</a></td></tr>'
                   % (r['date'][:7] if mo else r['date'], day(r['date'], mo), esc(r['date_label']), esc(t['who']), esc(r['who']), sub, esc(r['change']), key,
                      esc(r['source_url']), esc(r['source_name']), r['story'], esc(story_title(r['story']))))
    newest = max(r['added'] for r in rows)
    shown = lambda r: day(r['date'], r.get('date_precision') == 'month')
    first = shown(min(rows, key=lambda r: r['date'])); last = shown(max(rows, key=lambda r: r['date']))
    m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
         + mast([('Home', '/'), ('Newsdesk', '/newsdesk/'), (t['name'], None)], t['name'], t['lead']) + beatnav(news) +
         ('<p class="nd-trackmeta"><span><b>%d</b> changes</span><span>From <b>%s</b> to <b>%s</b></span><span>Last row added <b><time datetime="%s">%s</time></b></span></p>'
          '<table class="nd-track"><thead><tr><th scope="col">Date</th><th scope="col">%s</th><th scope="col">What changed</th><th scope="col">Key date</th><th scope="col">Source and story</th></tr></thead>\n<tbody>\n%s\n</tbody></table>'
          '<div class="nd-how"><div><h3>How to read this table</h3><p>Each row is one dated change that we reported in a story. Date is the day the source announced, decided or published it. Key date is the day it starts or the next deadline, when the source gave one.</p><p>%s</p></div>'
          '<div><h3>How rows get here</h3><p>A row is added when we publish a story about the change. It links the page that owns the fact and our story. Rules and prices move after a row is written, so check the source before you act.</p>'
          '<p>Seen an error? <a href="/newsdesk/corrections/">Tell us</a>. More in this beat: <a href="/newsdesk/%s/">%s</a>.</p></div></div>'
          ) % (len(rows), first, last, newest, day(newest), esc(t['who']), '\n'.join(trs), esc(t['tail']), t['beat'], esc(bname[t['beat']]))
         + '</div></div>\n</main>\n')
    seen = []; items = []
    for r in rows:
        if r['story'] not in seen: seen.append(r['story']); items.append({'slug': r['story'], 'title': story_title(r['story'])})
    ld = ld_page(p, t['name'], t['desc'], [('Home', '/'), ('Newsdesk', '/newsdesk/'), (t['name'], None)], itemlist(p, items))
    ld['@graph'][0]['dateModified'] = newest
    return render(p, t['title'], t['desc'], m, ld)

def live_beats(news):
    """2026-12-04: a beat added on that day gets its page, card and sitemap entry only once it has a story."""
    have = {a['beat'] for a in news}
    return [b for b in BEATS if b['slug'] in ('outbound-compliance', 'outbound-tools') or b['slug'] in have]

def main():
    news = load_news(); made = []
    tracks = {t['slug']: load_rows(t) for t in TRACKERS}
    live = [t for t in TRACKERS if tracks[t['slug']]]            # a tracker with no valid row is not built or linked
    # ---- /newsdesk
    trk = [(t['slug'], t['name'], len(tracks[t['slug']])) for t in live]
    body, shown = front(news, True, side_desk(trk, top=True))
    m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
         '<header class="nd-mast"><h1 id="nd-title">imisofts Newsdesk</h1><p class="nd-dek">AI, security and tech news for people who run a business. '
         'Checked at the primary source and stamped with the time we published.</p></header>' + beatnav(news, 'all') + body
         + '</div></div>\n' + REL_JS + '</main>\n')
    d = 'Tech, AI and security news for business owners from the imisofts Newsdesk: AI launches and prices, threats, the AI economy and outbound rule changes, with real publish times.'
    made.append(render('/newsdesk/', 'imisofts Newsdesk: Tech, AI and Security News for Business', d, m, ld_page('/newsdesk/', 'imisofts Newsdesk', d, [('Home', '/'), ('Newsdesk', None)], itemlist('/newsdesk/', shown))))
    # ---- beat pages
    for b in live_beats(news):
        arts = [a for a in news if a['beat'] == b['slug']]; p = '/newsdesk/' + b['slug'] + '/'
        trk = [(t['slug'], t['name'], len(tracks[t['slug']])) for t in live if t['beat'] == b['slug']]
        body, shown = front(arts, False, side_desk(trk, top=True), 'Latest in %s' % b['name'])
        m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
             + mast([('Home', '/'), ('Newsdesk', '/newsdesk/'), (b['name'], None)], b['name'], b['line'])
             + beatnav(news, b['slug']) + body + '</div></div>\n' + REL_JS + '</main>\n')
        t = BEAT_TITLES.get(b['slug'], '%s News | imisofts Newsdesk' % b['name'])
        made.append(render(p, t, b['line'], m, ld_page(p, t, b['line'], [('Home', '/'), ('Newsdesk', '/newsdesk/'), (b['name'], None)], itemlist(p, shown))))
    # ---- text pages
    for slug, name, desc, body in TEXT_PAGES:
        p = '/newsdesk/' + slug + '/'
        meta = TEXT_META.get(slug, desc)   # search snippet only; the line under the headline stays `desc`
        m = ('<main id="main" class="nd-page">\n<div class="container"><div class="nd-shell">'
             + mast([('Home', '/'), ('Newsdesk', '/newsdesk/'), (name, None)], name, desc) + beatnav(news)
             + '<div class="nd-grid"><article class="nd-prose">' + body + '</article>' + side_desk(top=True) + '</div></div></div>\n</main>\n')
        made.append(render(p, '%s | imisofts Newsdesk' % name, meta, m, ld_page(p, name, meta, [('Home', '/'), ('Newsdesk', '/newsdesk/'), (name, None)])))
    # ---- trackers
    for t in live:
        try: made.append(tracker_page(t, tracks[t['slug']], news))
        except Exception as e: print('tracker: %s not rebuilt (%s)' % (t['slug'], e))
    feed(news); sitemap(news, [(t, tracks[t['slug']]) for t in live])
    try: home_latest(news)
    except Exception as e: print('home latest: skipped (%s)' % e)
    # 2026-12-05: these pages copy the footer from an article without the signup box, so the box
    # (footer block, CSS, script) is put back on every page allowed to carry it. Never blocks a build.
    try:
        import inject_newsletter
        inject_newsletter.main()
    except Exception as e:
        print('newsletter box: skipped (%s)' % e)
    print('newsdesk: built', len(made), 'pages | news articles', len(news), '| with a real publish time', sum(1 for a in news if a['stamp']), '| beats', {b['slug']: sum(1 for a in news if a['beat'] == b['slug']) for b in BEATS}, '| in no beat', sum(1 for a in news if not a['beat']))

_HOME_CARD = re.compile(r'(<a href=")/blog/[^"]+(" style="[^"]*">\s*<span style="[^"]*">Industry News</span>\s*<span style="[^"]*">)[^<]*(</span>)')

def home_latest(news):
    """Homepage block "Latest insights": its three Industry News cards carry the three newest news stories."""
    p = os.path.join(ROOT, 'index.html')
    try: s = open(p, encoding='utf-8').read()
    except OSError: return
    if '<!-- home-v2:start -->' in s:
        # the redesigned homepage (ops/home_v2.py): wire, desk stories and picture cards are rebuilt from the news list
        import home_v2
        home_v2.rebuild(news); return
    a = s.find('aria-label="Latest insights"'); b = s.find('</section>', a)
    if a < 0 or b < 0: print('home latest: block not found, homepage left alone'); return
    blk = s[a:b]; n = len(_HOME_CARD.findall(blk))
    if n != 3 or len(news) < 3: print('home latest: expected 3 news cards, found %d, homepage left alone' % n); return
    it = iter(news[:3]); txt = lambda t: t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    def card(m):
        x = next(it); return m.group(1) + '/blog/%s/' % x['slug'] + m.group(2) + txt(x['title']) + m.group(3)
    new = _HOME_CARD.sub(card, blk)
    if new != blk:
        open(p, 'w', encoding='utf-8').write(s[:a] + new + s[b:]); print('home latest: 3 stories set on the homepage')

def rfc822(stamp):
    y, mo, d = int(stamp[:4]), int(stamp[5:7]), int(stamp[8:10])
    import datetime
    wd = 'Mon Tue Wed Thu Fri Sat Sun'.split()[datetime.date(y, mo, d).weekday()]
    return '%s, %02d %s %d %s %s' % (wd, d, MONTHS[mo - 1][:3], y, stamp[11:19], stamp[19:].replace(':', ''))

def feed(news):
    """News-only feed. Only stories with a stored publish time are listed, so every time in it is real."""
    items = [a for a in news if a['stamp']][:40]
    if not items: return
    x = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">', '<channel>',
         '<title>imisofts Newsdesk</title>', '<link>%s/newsdesk/</link>' % SITE,
         '<description>Tech, AI and security news for business owners: AI launches and prices, threats, the AI economy and outbound rule changes, reported from the primary source.</description>',
         '<language>en</language>', '<lastBuildDate>%s</lastBuildDate>' % rfc822(items[0]['stamp']),
         '<atom:link href="%s/newsdesk/feed.xml" rel="self" type="application/rss+xml"/>' % SITE]
    for a in items:
        u = '%s/blog/%s/' % (SITE, a['slug'])
        pic = ('<media:content url="%s" medium="image" type="image/jpeg" width="1200" height="675"/>' % esc(a['image'])) if a.get('image') else ''
        x.append('<item><title>%s</title><link>%s</link><guid isPermaLink="true">%s</guid><pubDate>%s</pubDate><description>%s</description>%s</item>' % (esc(a['title']), u, u, rfc822(a['stamp']), esc(a['desc']), pic))
    x += ['</channel>', '</rss>', '']
    put(os.path.join(ROOT, 'newsdesk', 'feed.xml'), '\n'.join(x))

def sitemap(news, trackers=()):
    """Keep one sitemap entry per newsdesk page. List pages carry the date of their newest story, a tracker the date its newest row was added."""
    p = os.path.join(ROOT, 'sitemap.xml')
    try: s = open(p, encoding='utf-8').read()
    except OSError: return
    newest = lambda arts: arts[0]['date'] if arts else '2026-11-14'
    want = [('/newsdesk/', newest(news), 'daily', '0.8')]
    want += [('/newsdesk/%s/' % b['slug'], newest([a for a in news if a['beat'] == b['slug']]), 'daily', '0.6') for b in live_beats(news)]
    want += [('/newsdesk/%s/' % t[0], '2026-11-14', 'monthly', '0.4') for t in TEXT_PAGES]
    want += [('/newsdesk/%s/' % t['slug'], max(r['added'] for r in rows), 'weekly', '0.6') for t, rows in trackers]
    orig = s
    for path, lastmod, freq, prio in want:
        loc = '<loc>%s%s</loc>' % (SITE, path); entry = '<url>\n%s\n<lastmod>%s</lastmod>\n<changefreq>%s</changefreq>\n<priority>%s</priority>\n</url>' % (loc, lastmod, freq, prio)
        if loc in s:
            s = re.sub(r'<url>\s*' + re.escape(loc) + r'.*?</url>', lambda m: entry, s, count=1, flags=re.S)
        else:
            k = s.rfind('</urlset>')
            if k == -1: return
            s = s[:k] + entry + '\n' + s[k:]
    if s != orig: open(p, 'w', encoding='utf-8').write(s)

# Meta descriptions of the three policy pages. Built only from sentences and headings that are on the page itself.
TEXT_META = {
 'how-we-report': 'Where a story starts, how it is checked, and what you can hold us to: primary sources, exact quotes, a check before publishing, and dated notes.',
 'editorial-standards': 'The rules every story on the newsdesk follows: accuracy first, sources named and linked, opinion labelled, and coverage that is not for sale.',
 'corrections': 'How to tell us we got something wrong, and how we fix it: we check the point against the source, correct the story, and add a dated note.',
}

TEXT_PAGES = [
 ('how-we-report', 'How we report', 'Where a story starts, how it is checked, and what you can hold us to.', '''
<h2>We start from the primary source</h2>
<p>A story begins with the page that owns the fact: the company's own changelog or price page, the regulator's own text, the court filing. We read the page itself, not a summary of it, and we link it in the article.</p>
<h2>We quote exactly</h2>
<p>Numbers and quotes are copied from the source at the time we read it, and the article says which day that was. When a number is our own count or calculation, we say so and show what it is based on.</p>
<h2>We say what we could not confirm</h2>
<p>If a page did not load, a number is not published, or two official pages disagree, the article says that in plain words. We do not fill the gap with a guess.</p>
<h2>Every story is checked before it goes out</h2>
<p>Before publishing, a separate check compares each number, date and quote in the draft with the notes taken from the source. Anything that does not match is fixed or removed.</p>
<h2>We show when we published</h2>
<p>Since November 14, 2026, each news story carries the date and the time it went live, in Dubai time (GMT+4). Older stories show the date only. If we change a story in a way that matters, we add a dated note that says what changed.</p>
<h2>We tell you what we sell</h2>
<p>imisofts is an agency. We sell services related to the topics we cover, and some stories link to one of them. Since November 14, 2026, every new news story ends with an "About this article" box that says so.</p>
<p class="nd-note">The newsdesk is run by imisofts. Editor: <a href="/author/zeeshan-waheed/">Zeeshan Waheed</a>. See also our <a href="/newsdesk/editorial-standards/">editorial standards</a> and <a href="/newsdesk/corrections/">corrections</a>.</p>'''),
 ('editorial-standards', 'Editorial standards', 'The rules every story on the newsdesk follows.', '''
<h2>Accuracy comes first</h2>
<p>We would rather publish later than publish something we have not read at the source. A claim we cannot trace to a source does not go in.</p>
<h2>Sources are named and linked</h2>
<p>Every story links the pages it relies on. We say what a source measured and when, in its own terms, and we do not make a claim stronger than the source does.</p>
<h2>Opinion is labelled</h2>
<p>When we add our own reading of what a change means, it is marked as ours, with words such as "our read" or "we suggest". Headlines describe what happened and match what the story says.</p>
<h2>Legal topics</h2>
<p>Stories about laws and regulations describe the rule from its own text. They are general information, not legal advice.</p>
<h2>What we sell, and what we do not</h2>
<p>imisofts sells services in the areas the newsdesk covers. That is why each new news story carries a note saying so. Coverage is not for sale: a company cannot pay to appear in a news story or to change what it says.</p>
<h2>Mistakes</h2>
<p>When we get something wrong, we fix it and say that we did. The <a href="/newsdesk/corrections/">corrections page</a> explains how.</p>'''),
 ('corrections', 'Corrections', 'How to tell us we got something wrong, and how we fix it.', '''
<h2>Tell us</h2>
<p>If you see an error in a story, write to us through the <a href="/contact">contact page</a>. Tell us which story, what is wrong, and where the correct information can be found. A link to the source helps most.</p>
<h2>What we do</h2>
<ul>
<li>We check the point against the source.</li>
<li>If the story is wrong, we correct it and add a dated note in the story that says what changed.</li>
<li>If the story is right but unclear, we may reword it and say so in the same way.</li>
<li>We do not delete a story to hide an error.</li>
</ul>
<h2>Corrections so far</h2>
<p>This page was created on November 14, 2026. No corrections have been issued since then. When there are some, they will be listed here with the date and the story.</p>'''),
]
if __name__ == '__main__':
    main()
