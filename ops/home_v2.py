#!/usr/bin/env python3
"""Homepage redesign (2026-12-07, live since Zeeshan's "Go live." the same day). Zeeshan asked for a new homepage that keeps rankings safe and
borrows from Reuters, The Rundown and Y Combinator while still selling the agency's services.

What this script does: reads the current index.html and rewrites ONLY the part of <main> above the
newsletter band (hero, platforms, services, packages, process, results, latest). It keeps, byte for byte:
the <head> (title, description, canonical, robots, hreflang, both JSON-LD blocks, measure.js), the header
and menu, the newsletter band, the contact section with its form, the footer and the page scripts.
Two head edits only: the Inter font link also loads 600 and 700 (the page already uses those weights),
and one <style id="hv-css"> block is added.

Same URL, same title, same description, same H1 text. Every link the old sections carried is kept and
more are added (services, case studies, newsdesk stories). Only claims the site can stand behind are used
(see /case-studies and the service pages); the three "launch packages" and the sample results block of the
old page are not carried over.

Run: python3 ops/home_v2.py            (rewrites index.html in place)
     python3 ops/home_v2.py --check    (prints what would change, writes nothing)
Idempotent: a page that already carries the new sections is rebuilt from its own kept parts.
Every publish build calls rebuild() through ops/build_newsdesk.py (home_latest), so the wire, the desk
stories and the picture cards always carry the newest news. rebuild() refuses to write if anything
outside the homepage sections would change.
Roll back: revert the go-live commit's index.html (git checkout <commit before it> -- index.html); the
old three-card updater in build_newsdesk.py takes over again on its own.
"""
import os, re, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'ops'))
import build_newsdesk as ND

START, END = '<!-- home-v2:start -->', '<!-- home-v2:end -->'
BAND = '<!-- home-newsletter:start -->'
FONT_OLD = 'family=Inter:wght@400;500&display=swap'
FONT_NEW = 'family=Inter:wght@400;500;600;700&display=swap'
esc = lambda s: html.escape(str(s), quote=True)
MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()

CSS = '''<style id="hv-css">
.hv-page{--ink:#0F172A;--text:#404040;--mute:#666666;--rule:#D0D0D0;--soft:#E5E7EB;--tint:#F9FAFB;--warm:#FFF5F0;--brand:#F45407;--btn:#D24704;--btn-h:#B53C03;color:var(--text);font-family:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif}
.hv-page *,.hv-page *::before,.hv-page *::after{box-sizing:border-box}
.hv-wrap{max-width:1280px;margin:0 auto;padding:0 20px}
:where(.hv-page) a{color:inherit;text-decoration:none}
.hv-page a:focus-visible,.hv-btn:focus-visible{outline:2px solid var(--ink);outline-offset:3px;border-radius:2px}
:where(.hv-page) :is(h1,h2,h3,p,ol,ul,dl,dd,dt){margin:0;padding:0}
:where(.hv-page) :is(ol,ul){list-style:none}

/* hero: the offer on the left, today's newsdesk on the right */
.hv-hero{background:#fff;padding:132px 0 56px}
.hv-hero-grid{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:64px;align-items:start}
.hv-kicker{display:flex;align-items:center;gap:10px;font-size:15px;font-weight:500;color:var(--text);margin-bottom:22px}
.hv-mark{flex:none;width:26px;height:16px;display:block}
.hv-h1{font-size:clamp(2.25rem,3.4vw + .9rem,3.75rem)!important;line-height:1.06!important;letter-spacing:-.032em;font-weight:700;color:var(--ink);text-wrap:balance}
.hv-dek{font-size:1.125rem;line-height:1.6;color:var(--text);max-width:60ch;margin-top:24px}
.hv-cta{display:flex;flex-wrap:wrap;gap:12px;margin-top:32px}
.hv-btn{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:0 26px;border-radius:6px;background:var(--btn);color:#fff!important;font-size:1rem;font-weight:600;border:1px solid var(--btn);transition:background-color .15s ease}
.hv-btn:hover{background:var(--btn-h);border-color:var(--btn-h)}
.hv-btn-ghost{background:#fff;color:var(--ink)!important;border-color:var(--ink)}
.hv-btn-ghost:hover{background:var(--ink);border-color:var(--ink);color:#fff!important}
.hv-facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin-top:56px;border-top:1px solid var(--rule)}
.hv-facts div{padding:18px 16px 0 0}
.hv-facts div+div{padding-left:16px;border-left:1px solid var(--soft)}
.hv-facts dt{font-size:.8125rem;line-height:1.35;color:var(--mute);margin-top:4px}
.hv-facts dd{font-size:1.75rem;line-height:1.1;font-weight:600;letter-spacing:-.02em;color:var(--ink);font-variant-numeric:tabular-nums}
.hv-facts div{display:flex;flex-direction:column-reverse;justify-content:flex-end}

.hv-wire{border-top:3px solid var(--ink);padding-top:14px}
.hv-wire-top{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:2px 12px;padding-bottom:12px}
.hv-wire-top h2{font-size:1.125rem!important;line-height:1.2;font-weight:700;letter-spacing:-.01em;color:var(--ink)}
.hv-wire-top p{font-size:.8125rem;color:var(--mute)}
.hv-wire li{border-top:1px solid var(--soft)}
.hv-wire li a{display:block;padding:13px 0 14px}
.hv-wire-meta{display:flex;justify-content:space-between;gap:12px;font-size:.78125rem;line-height:1.3;color:var(--mute)}
.hv-wire-meta b{font-weight:600;color:var(--text)}
.hv-wire strong{display:block;margin-top:5px;font-size:1rem;line-height:1.32;font-weight:600;letter-spacing:-.005em;color:var(--ink)}
.hv-wire li a:hover strong,.hv-card:hover h3,.hv-desk a:hover .hv-n,.hv-desk-more a:hover,.hv-price a:hover{text-decoration:underline;text-decoration-thickness:1.5px;text-underline-offset:3px}
.hv-wire-foot{display:flex;gap:24px;border-top:1px solid var(--soft);padding-top:4px;font-size:.9375rem;font-weight:600;color:var(--ink)}
.hv-wire-foot a{display:inline-block;padding:11px 0;text-decoration:underline;text-decoration-thickness:1.5px;text-underline-offset:4px}
.hv-wire-foot a:hover{color:var(--btn)}

/* clients: a ruled wall of logos under the hero */
.hv-trust{border-top:1px solid var(--soft);background:#fff;padding:36px 0 24px}
.hv-trust-top{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:4px 24px;padding-bottom:16px}
.hv-trust-top h2{font-size:1.125rem!important;line-height:1.2;font-weight:700;letter-spacing:-.01em;color:var(--ink)}
.hv-trust-top a{display:inline-block;padding:6px 0;font-size:.9375rem;font-weight:600;color:var(--ink);text-decoration:underline;text-decoration-thickness:1.5px;text-underline-offset:4px}
.hv-trust-top a:hover{color:var(--btn)}
.hv-logos{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));border-top:3px solid var(--ink);border-left:1px solid var(--soft)}
.hv-logos li{display:flex;align-items:center;justify-content:center;height:96px;padding:0 20px;border-right:1px solid var(--soft);border-bottom:1px solid var(--soft)}
.hv-logos img{display:block;max-width:100%;height:auto;filter:grayscale(1);opacity:.82}

/* platforms */
.hv-plat{border-top:1px solid var(--soft);border-bottom:1px solid var(--soft);background:#fff;padding:26px 0}
.hv-plat-in{display:flex;align-items:center;gap:40px}
.hv-plat h2{flex:none;max-width:150px;font-size:.8125rem!important;line-height:1.35;font-weight:500;color:var(--mute)}
.hv-plat ul{display:flex;flex:1;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px 36px}
.hv-plat img{display:block;max-height:30px;max-width:112px;width:auto;height:auto;object-fit:contain;filter:grayscale(1);opacity:.75}

/* sections */
.hv-sec{padding:76px 0;background:#fff}
.hv-sec-tint{background:var(--tint)}
.hv-head{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:64px;align-items:end;margin-bottom:40px}
.hv-head h2{font-size:clamp(1.625rem,1.6vw + 1.1rem,2.375rem)!important;line-height:1.12;letter-spacing:-.028em;font-weight:700;color:var(--ink);text-wrap:balance}
.hv-head p{font-size:1.0625rem;line-height:1.55;color:var(--text)}

/* services, set out like the sections of a news front */
.hv-desks{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:36px}
.hv-desk{border-top:2px solid var(--ink);padding-top:14px;display:flex;flex-direction:column}
.hv-desk h3{font-size:.875rem;font-weight:600;color:var(--mute);margin-bottom:6px}
.hv-desk li{border-bottom:1px solid var(--soft)}
.hv-desk li a{display:block;padding:13px 0}
.hv-n{display:block;font-size:1.0625rem;line-height:1.3;font-weight:600;color:var(--ink);letter-spacing:-.008em}
.hv-desk li:first-child .hv-n{font-size:1.3125rem;letter-spacing:-.018em}
.hv-d{display:block;margin-top:4px;font-size:.9063rem;line-height:1.45;color:var(--mute)}
.hv-desk-more{display:flex;flex-wrap:wrap;gap:0 18px;padding:6px 0 0;font-size:.9063rem;font-weight:500;color:var(--ink)}
.hv-desk-more a{display:inline-block;padding:9px 0;text-decoration:underline;text-decoration-color:var(--rule);text-decoration-thickness:1.5px;text-underline-offset:4px}
.hv-desk-news{margin-top:auto;padding-top:18px}
.hv-desk-news a{display:block;background:var(--warm);padding:13px 14px 14px}
.hv-desk-news span{display:block;font-size:.75rem;color:var(--mute);margin-bottom:5px}
.hv-desk-news b{display:block;font-size:.9063rem;line-height:1.38;font-weight:500;color:var(--ink)}
.hv-desk-news a:hover b{text-decoration:underline;text-underline-offset:3px}

/* client work, as plain rows */
.hv-work{border-top:2px solid var(--ink)}
.hv-work li{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,5fr) minmax(0,4fr);gap:32px;padding:22px 0;border-bottom:1px solid var(--rule);align-items:start}
.hv-work h3{font-size:1.0625rem;line-height:1.3;font-weight:600;color:var(--ink)}
.hv-work .hv-where{display:block;font-size:.875rem;color:var(--mute);margin-top:4px}
.hv-work p{font-size:.9688rem;line-height:1.5;color:var(--text)}
.hv-work dl{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.hv-work dl div{display:flex;flex-direction:column-reverse;justify-content:flex-end}
.hv-work dd{font-size:1.375rem;line-height:1.1;font-weight:600;color:var(--ink);letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.hv-work dt{font-size:.78125rem;line-height:1.3;color:var(--mute);margin-top:4px}
.hv-note{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 32px;margin-top:14px;font-size:.9063rem;line-height:1.5;color:var(--mute)}
.hv-note a{display:inline-block;padding:8px 0;font-weight:600;color:var(--ink);text-decoration:underline;text-decoration-thickness:1.5px;text-underline-offset:4px}
.hv-note a:hover{color:var(--btn)}
.hv-note span{display:flex;gap:24px}

/* published prices */
.hv-price{width:100%;border-collapse:collapse;border-top:2px solid var(--ink);background:#fff}
.hv-price caption{caption-side:bottom;text-align:left;padding:16px 20px 0;font-size:.875rem;line-height:1.5;color:var(--mute)}
.hv-price th,.hv-price td{text-align:left;vertical-align:top;padding:16px 20px;border-bottom:1px solid var(--soft);font-size:.9688rem;line-height:1.45}
.hv-price thead th{font-size:.8125rem;font-weight:500;color:var(--mute);padding-top:12px;padding-bottom:12px;border-bottom:1px solid var(--rule)}
.hv-price tbody th{font-weight:600;color:var(--ink);width:27%}
.hv-price tbody th a{display:inline-block;padding:4px 0;text-decoration:underline;text-decoration-color:var(--rule);text-decoration-thickness:1.5px;text-underline-offset:4px}
.hv-price td:last-child,.hv-price thead th:last-child{text-align:right;white-space:nowrap;width:25%}
.hv-price td:last-child{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.hv-price td:last-child small{display:block;font-size:.8125rem;font-weight:400;color:var(--mute)}

/* process: a real sequence, so it is numbered */
.hv-steps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:36px;counter-reset:hv}
.hv-steps li{counter-increment:hv;border-top:2px solid var(--ink);padding-top:14px}
.hv-steps li::before{content:counter(hv);display:block;font-size:2.5rem;line-height:1;font-weight:600;letter-spacing:-.03em;color:var(--ink)}
.hv-steps h3{font-size:1.1875rem;font-weight:600;color:var(--ink);margin-top:14px}
.hv-steps .hv-when{display:block;font-size:.8125rem;color:var(--mute);margin-top:3px}
.hv-steps p{font-size:.9375rem;line-height:1.5;color:var(--text);margin-top:10px}

/* latest stories with pictures */
.hv-cards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:28px}
.hv-card{display:block}
.hv-card img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:var(--tint)}
.hv-card .hv-wire-meta{margin-top:12px}
.hv-card h3{margin-top:6px;font-size:1.0625rem;line-height:1.3;font-weight:600;color:var(--ink);letter-spacing:-.008em}
.hv-more{display:flex;flex-wrap:wrap;gap:12px;margin-top:36px}

@media (max-width:1024px){
  .hv-hero{padding:116px 0 48px}
  .hv-hero-grid{grid-template-columns:1fr;gap:48px}
  .hv-head{grid-template-columns:1fr;gap:12px;align-items:start}
  .hv-desks{grid-template-columns:repeat(2,minmax(0,1fr));gap:40px 32px}
  .hv-steps{grid-template-columns:repeat(2,minmax(0,1fr));gap:32px}
  .hv-cards{grid-template-columns:repeat(2,minmax(0,1fr))}
  .hv-work li{grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px 28px}
  .hv-work dl{grid-column:1 / -1}
  .hv-logos{grid-template-columns:repeat(4,minmax(0,1fr))}
  .hv-plat-in{flex-direction:column;align-items:flex-start;gap:16px}
  .hv-plat h2{max-width:none}
  .hv-plat ul{justify-content:flex-start;width:100%}
}
@media (max-width:640px){
  .hv-wrap{padding:0 18px}
  .hv-hero{padding:104px 0 40px}
  .hv-kicker{font-size:14px;margin-bottom:16px}
  .hv-dek{font-size:1.0625rem;margin-top:18px}
  .hv-cta{margin-top:26px}
  .hv-btn{width:100%}
  .hv-facts{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:40px}
  .hv-facts div{padding:14px 12px 14px 0}
  .hv-facts div:nth-child(3){padding-left:0;border-left:0}
  .hv-facts div:nth-child(n+3){border-top:1px solid var(--soft)}
  .hv-facts dd{font-size:1.5rem}
  .hv-sec{padding:56px 0}
  .hv-head{margin-bottom:28px}
  .hv-desks,.hv-steps{grid-template-columns:1fr;gap:36px}
  .hv-work li{grid-template-columns:1fr;gap:10px;padding:20px 0}
  .hv-note span{flex-wrap:wrap;gap:8px 24px}
  .hv-trust{padding:28px 0 8px}
  .hv-logos{grid-template-columns:repeat(2,minmax(0,1fr))}
  .hv-logos li{height:76px;padding:0 16px}
  .hv-logos li:nth-child(n+9){display:none}
  .hv-plat img{max-height:24px;max-width:88px}
  .hv-plat ul{gap:16px 26px}
  .hv-cards{grid-template-columns:1fr;gap:0}
  .hv-card{display:grid;grid-template-columns:112px minmax(0,1fr);gap:0 14px;padding:16px 0;border-top:1px solid var(--soft);align-items:start}
  .hv-card img{grid-row:1 / span 2;aspect-ratio:1/1;height:auto}
  .hv-card .hv-wire-meta{margin-top:0}
  .hv-card h3{font-size:1rem}
  .hv-price,.hv-price tbody,.hv-price tr,.hv-price th,.hv-price td{display:block;width:auto!important}
  .hv-price thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
  .hv-price tr{padding:16px 16px;border-bottom:1px solid var(--soft)}
  .hv-price th,.hv-price td{padding:0;border:0}
  .hv-price td{margin-top:4px;color:var(--text)}
  .hv-price td:last-child{text-align:left;margin-top:8px;white-space:normal}
  .hv-price td:last-child small{display:inline;margin-left:6px}
  .hv-price caption{display:block;padding:14px 16px 0}
}
@media (prefers-reduced-motion:reduce){.hv-btn{transition:none}}
</style>'''

# the logo mark exactly as the header draws it: the dot, then the two slanted bars
MARK = ('<svg class="hv-mark" viewBox="30 84 168 104" aria-hidden="true" focusable="false"><g fill="#F45407">'
        '<circle cx="48" cy="170" r="18"/><path d="M84,84 L136,84 L118,188 L66,188 Z"/><path d="M146,84 L198,84 L180,188 L128,188 Z"/></g></svg>')

# services grouped the way the menu groups them; the first link of each group is its lead
DESKS = [
    ('Growth', ('outbound-compliance', 'outbound-tools'), [
        ('/cold-email-marketing', 'Cold Email Marketing', 'Complete email infrastructure and campaigns that land in the inbox'),
        ('/lead-generation', 'Lead Generation', 'Qualified B2B appointments, booked onto your calendar'),
        ('/digital-marketing', 'Digital Marketing', 'Paid ads, SEO, content marketing that generates pipeline'),
    ], [('/email-infrastructure', 'Email Infrastructure'), ('/seo-services', 'SEO Services')]),
    ('AI and automation', ('ai',), [
        ('/ai-automation', 'AI Automation', 'Workflow orchestration, chatbots, sales agents that never sleep'),
        ('/ai-voice-agents', 'AI Voice Agents', 'Compliant AI calling that books meetings'),
        ('/crm-development', 'CRM Development', 'Custom CRM solutions that scale with you'),
    ], [('/ai-automation-agency', 'AI Automation Agency'), ('/ai-search-optimization', 'AI Search Optimization'), ('/gohighlevel-services', 'GoHighLevel Services')]),
    ('Development', ('tech', 'security'), [
        ('/web-development', 'Web Development', 'Fast, modern websites for SaaS & agencies'),
        ('/ecommerce', 'E-commerce', 'Shopify stores that convert visitors into customers'),
        ('/shopify-apps', 'Shopify Apps', 'Built for Shopify certified development'),
        ('/ai-mobile-apps', 'AI Mobile Apps', 'Intelligent mobile experiences powered by AI'),
    ], [('/launch-your-saas', 'Launch Your SaaS')]),
    ('AI content', ('ai-and-money', 'ai'), [
        ('/youtube-automation', 'YouTube Automation', 'Faceless channels, researched, scripted and published for you'),
        ('/ai-filmmaking', 'AI Filmmaking', 'AI commercials and brand films'),
        ('/ai-ugc-ads', 'AI Reels & Ads', 'AI UGC ads and reels that sell'),
    ], [('/ai-citation-services', 'AI Citation Services')]),
]

# five real projects, exactly as described on /case-studies (names withheld there too)
WORK = [
    ('AI sales coaching SaaS', 'United States', 'An outbound engine for an AI sales coaching platform: the full sending layer, a verified list of sales leaders and a five-step sequence.',
     [('25', 'Sending domains'), ('175', 'Inboxes'), ('3,000', 'Verified leads')]),
    ('Commercial cleaning group', 'United States', 'Acquisition outreach to cleaning company owners. We cleaned a raw list of 3,530 businesses, added owner contacts and ran the campaigns.',
     [('50', 'Inboxes'), ('1,821', 'Verified businesses'), ('6', 'Emails in the sequence')]),
    ('Steel door manufacturer', 'United Kingdom', 'Four sector campaigns for schools, facilities teams, industrial sites and construction firms, sent from UK domains with compliant footers.',
     [('4', 'Sector campaigns'), ('50', 'Inboxes'), ('10', 'UK domains')]),
    ('Real estate team', 'Texas', 'Waking up a list of past real estate contacts, with the sending setup built inside the platform the team already paid for.',
     [('63,000', 'Contacts in the list'), ('50', 'Inboxes'), ('10', 'Sending domains')]),
    ('Home inventory SaaS', 'North America', 'A launch site and an outbound setup for a new SaaS: landing site on Cloudflare, business email, sending domains and a partner lead list.',
     [('1', 'Website launched'), ('50', 'Inboxes'), ('10', 'Sending domains')]),
]

# starting prices as each service page publishes them (checked 7 Dec 2026)
PRICES = [
    ('/cold-email-marketing', 'Cold email infrastructure', 'Sending domains and inboxes with SPF, DKIM, DMARC and warm-up', '$489', 'a year'),
    ('/lead-generation', 'Done-for-you lead generation', 'Targeting, copy, campaigns and reply handling until the meeting is booked', '$2,997', 'a month'),
    ('/email-infrastructure', 'Email infrastructure, built and managed', 'Your sending layer built in your own accounts, then watched for placement, bounces and blacklists', '$2,497', 'one-time, or $1,997 a month managed'),
    ('/ai-voice-agents', 'AI voice agents', 'A compliant voice agent build, with managed operations if you want us to run it', '$2,497', 'one-time, or $1,997 a month managed'),
    ('/ai-search-optimization', 'AI search optimization', 'Entity and mention work so AI assistants can name your company', '$2,497', 'one-time, or $1,997 a month managed'),
    ('/ai-automation', 'AI automation', 'Chat, phone and workflow agents connected to the tools you already use', '$2,500', 'a month'),
    ('/gohighlevel-services', 'GoHighLevel services', 'A2P verification, automation builds from $1,500, AI voice agents and white-label SaaS setup', '$500', 'for A2P verification'),
    ('/web-development', 'Web development', 'Landing Sprint: a campaign landing page launched in 7 days', '$2,999', 'one-time'),
    ('/launch-your-saas', 'Launch your SaaS', 'Idea to product to first customer, as one package', '$4,997', 'one-time'),
    ('/seo-tools-pro', 'SEO Tools Pro', '50 live checks a day across our keyword, rank and backlink tools', '$19', 'a month'),
]

STEPS = [
    ('Discovery', 'Day 1-5', 'We dive deep into your business to understand exactly what will move the needle.'),
    ('Build', 'Day 6-20', 'Rapid development with daily updates. You see progress every single day.'),
    ('Launch', 'Day 21-30', 'Go live with confidence. Everything monitored, optimized, and documented.'),
    ('Scale', 'Month 2+', 'Now we compound your results. More channels, more automation, more revenue.'),
]

PLATFORMS = [
    ('Instantly', 'https://cdn.shopify.com/s/files/1/0780/0376/5469/files/instantly_logo.png?v=1757758097'),
]

REL_JS = ('<script>(function(){var n=Date.now();document.querySelectorAll(".hv-page time[data-rel]").forEach(function(t){'
          'var d=Date.parse(t.getAttribute("datetime"));if(!d)return;var m=Math.round((n-d)/60000);if(m<0||m>=1440)return;'
          'var h=Math.round(m/60);t.textContent=m<60?(m<2?"1 min ago":m+" mins ago"):(h<2?"1 hour ago":h+" hours ago");});})();</script>')


def short(a):
    y, m, d = a['date'].split('-')
    return '<time datetime="%s"%s>%s %d</time>' % (a['stamp'] or a['date'], ' data-rel' if a['stamp'] else '', MON[int(m) - 1], int(d))


# Client logos for the homepage, in display order. Every one is already public on /clients.
# The clients behind the five anonymised projects in the "Real results" section are left out
# on purpose, so a logo on this page never names a project the page says is anonymous.
CLIENT_LOGOS = ['clinos', 'reeply', 'patientwin', 'silverlight', 'soleapp', 'montblack',
                'digifylocal', 'pplied', 'sourcesystems', 'advisorhunt', 'socialtrust', 'clubgrub']
# Optical nudges, so a logo with small lettering reads at the same weight as a bold one.
LOGO_SCALE = {'silverlight': 1.5, 'digifylocal': 1.2, 'advisorhunt': 1.15, 'montblack': 1.1, 'clubgrub': .9, 'soleapp': .9}


def clients():
    """(file, name, width, height) for each homepage logo, read from the Clients page, plus its client count."""
    try:
        t = open(os.path.join(ROOT, 'clients.html'), encoding='utf-8').read()
    except OSError:
        return [], 0
    size = {}   # the first size a logo carries on that page is its small, optically matched one
    for n, w, h in re.findall(r'/assets/clients/([a-z0-9]+)\.webp" alt="[^"]*" width="(\d+)" height="(\d+)"', t):
        k = 1.1 * LOGO_SCALE.get(n, 1)
        size.setdefault(n, (round(int(w) * k), round(int(h) * k)))
    name = {n: html.unescape(nm) for nm, n in re.findall(r'"name": "([^"]+)", "url": "[^"]*", "description": "[^"]*", "logo": "https://imisofts\.com/assets/clients/([a-z0-9]+)\.webp"', re.sub(r'\s+', ' ', t))}
    out = [(n, name[n]) + size[n] for n in CLIENT_LOGOS
           if n in size and n in name and os.path.exists(os.path.join(ROOT, 'assets', 'clients', n + '.webp'))]
    m = re.search(r'"numberOfItems": (\d+)', t)
    return out, int(m.group(1)) if m else 0


def platforms(old):
    """The platform logos of the old page, in the order they appear there (each once)."""
    a = old.find('Powered by industry-leading platforms'); b = old.find('</section>', a)
    seen, out = set(), []
    for src, alt in re.findall(r'<img src="([^"]+)" alt="([^"]+)"', old[a:b] if a > 0 else ''):
        if alt in seen: continue
        seen.add(alt); out.append((alt, src))
    return out


def build(old, news):
    bname = {b['slug']: b['name'] for b in ND.BEATS}
    short_beat = lambda a: {'outbound-compliance': 'Compliance', 'outbound-tools': 'Outbound tools'}.get(a['beat'], bname.get(a['beat'], 'News'))
    meta = lambda a: '<span class="hv-wire-meta"><b>%s</b>%s</span>' % (esc(short_beat(a)), short(a))
    wire = news[:6]
    used = {a['slug'] for a in wire}
    cards = [a for a in news[6:40] if a.get('image')][:4]
    used |= {a['slug'] for a in cards}

    def desk_story(beats):
        for a in news:
            if a['beat'] in beats and a['slug'] not in used:
                used.add(a['slug']); return a
        return None

    h = [START]
    # ---- hero
    h.append('''
  <section class="hv-hero" aria-labelledby="hv-h1">
    <div class="hv-wrap hv-hero-grid">
      <div>
        <p class="hv-kicker">%s AI automation agency with its own daily AI newsdesk</p>
        <h1 class="hv-h1" id="hv-h1">Ship AI automation and growth systems that actually generate revenue</h1>
        <p class="hv-dek">From cold email infrastructure to AI agents that close deals, we build what scales. Businesses worldwide trust us to deliver AI automation, performance marketing, and modern web development that drives measurable outcomes. We ship in 30-90 days, not someday.</p>
        <div class="hv-cta"><a class="hv-btn" href="#contact">Get a free AI audit</a><a class="hv-btn hv-btn-ghost" href="#work">See client work</a></div>
        <dl class="hv-facts">
          <div><dt>Projects delivered</dt><dd>500+</dd></div>
          <div><dt>Clients served</dt><dd>200+</dd></div>
          <div><dt>Countries</dt><dd>30+</dd></div>
          <div><dt>Founded, Dubai and London</dt><dd>2019</dd></div>
        </dl>
      </div>
      <aside class="hv-wire" aria-labelledby="hv-wire-t">
        <div class="hv-wire-top"><h2 id="hv-wire-t">Latest from the Newsdesk</h2><p>Reported every weekday</p></div>
        <ol>
%s
        </ol>
        <p class="hv-wire-foot"><a href="/newsdesk/">All news</a><a href="#home-nl-title">Get it by email, free</a></p>
      </aside>
    </div>
  </section>
''' % (MARK, '\n'.join('          <li><a href="/blog/%s/">%s<strong>%s</strong></a></li>' % (a['slug'], meta(a), esc(a['title'])) for a in wire)))

    # ---- clients
    logos, total = clients()
    if len(logos) >= 8:
        h.append('''
  <section class="hv-trust" aria-labelledby="hv-trust-t">
    <div class="hv-wrap">
      <div class="hv-trust-top"><h2 id="hv-trust-t">Trusted by founders and brands</h2><a href="/clients">%s</a></div>
      <ul class="hv-logos">
%s
      </ul>
    </div>
  </section>
''' % ('Meet all %d clients' % total if total else 'Meet our clients',
       '\n'.join('        <li><img src="/assets/clients/%s.webp" alt="%s" width="%s" height="%s" loading="lazy" decoding="async"></li>' % (n, esc(nm), w, hh) for n, nm, w, hh in logos)))

    # ---- services
    desks = []
    for name, beats, lead, more in DESKS:
        s = desk_story(beats)
        desks.append('''        <div class="hv-desk">
          <h3>%s</h3>
          <ul>
%s
          </ul>
          <p class="hv-desk-more">%s</p>
%s        </div>''' % (
            esc(name),
            '\n'.join('            <li><a href="%s"><span class="hv-n">%s</span><span class="hv-d">%s</span></a></li>' % (u, esc(n), esc(d)) for u, n, d in lead),
            ''.join('<a href="%s">%s</a>' % (u, esc(n)) for u, n in more),
            ('          <p class="hv-desk-news"><a href="/blog/%s/"><span>From the Newsdesk, %s</span><b>%s</b></a></p>\n' % (s['slug'], esc(short_beat(s)), esc(s['title']))) if s else ''))
    h.append('''
  <section class="hv-sec" id="services" aria-labelledby="hv-svc-t">
    <div class="hv-wrap">
      <div class="hv-head">
        <h2 id="hv-svc-t">Full-stack digital execution under one roof</h2>
        <p>Stop managing multiple vendors. We handle everything from AI automation to growth marketing, and we report on the tools and rules behind it every weekday.</p>
      </div>
      <div class="hv-desks">
%s
      </div>
    </div>
  </section>
''' % '\n'.join(desks))

    # ---- platforms
    plats = platforms(old) or PLATFORMS
    h.append('''
  <section class="hv-plat" aria-labelledby="hv-plat-t">
    <div class="hv-wrap hv-plat-in">
      <h2 id="hv-plat-t">Powered by industry-leading platforms</h2>
      <ul>
%s
      </ul>
    </div>
  </section>
''' % '\n'.join('        <li><img src="%s" alt="%s" loading="lazy" width="112" height="30"></li>' % (esc(src), esc(alt)) for alt, src in plats))

    # ---- client work
    h.append('''
  <section class="hv-sec hv-sec-tint" id="work" aria-labelledby="hv-work-t">
    <div class="hv-wrap">
      <div class="hv-head">
        <h2 id="hv-work-t">Real results from businesses like yours</h2>
        <p>Five real client projects, described the way they were built. Client names are withheld, and we only show figures we can stand behind.</p>
      </div>
      <ul class="hv-work">
%s
      </ul>
      <p class="hv-note">The numbers describe what we built and delivered. They are not revenue or results claims.<span><a href="/case-studies">Read the case studies</a><a href="/clients">See our clients</a></span></p>
    </div>
  </section>
''' % '\n'.join('''        <li>
          <div><h3>%s</h3><span class="hv-where">%s</span></div>
          <p>%s</p>
          <dl>%s</dl>
        </li>''' % (esc(n), esc(w), esc(d), ''.join('<div><dt>%s</dt><dd>%s</dd></div>' % (esc(l), esc(v)) for v, l in figs)) for n, w, d, figs in WORK))

    # ---- prices
    h.append('''
  <section class="hv-sec" id="packages" aria-labelledby="hv-price-t">
    <div class="hv-wrap">
      <div class="hv-head">
        <h2 id="hv-price-t">Prices you can see before the first call</h2>
        <p>Where each service starts, as published on its own page. Anything outside these is a written quote after a free 30-minute call.</p>
      </div>
      <table class="hv-price">
        <caption>imisofts starting prices by service, in US dollars, checked 7 December 2026. <a href="/pricing" style="text-decoration:underline;color:#0F172A;font-weight:600">See full pricing</a></caption>
        <thead><tr><th scope="col">Service</th><th scope="col">What you get</th><th scope="col">Starts at</th></tr></thead>
        <tbody>
%s
        </tbody>
      </table>
    </div>
  </section>
''' % '\n'.join('          <tr><th scope="row"><a href="%s">%s</a></th><td>%s</td><td>%s <small>%s</small></td></tr>' % (u, esc(n), esc(d), esc(p), esc(per)) for u, n, d, p, per in PRICES))

    # ---- process
    h.append('''
  <section class="hv-sec hv-sec-tint" aria-labelledby="hv-how-t">
    <div class="hv-wrap">
      <div class="hv-head">
        <h2 id="hv-how-t">Ship faster than your competition</h2>
        <p>4 weeks to transform your business. No consultants, just builders who ship.</p>
      </div>
      <ol class="hv-steps">
%s
      </ol>
    </div>
  </section>
''' % '\n'.join('        <li><h3>%s</h3><span class="hv-when">%s</span><p>%s</p></li>' % (esc(n), esc(w), esc(d)) for n, w, d in STEPS))

    # ---- latest stories
    def card(a):
        img = (a.get('image') or '').replace(ND.SITE, '')
        return ('        <li><a class="hv-card" href="/blog/%s/"><img src="%s" alt="" width="1200" height="675" loading="lazy" decoding="async">%s<h3>%s</h3></a></li>'
                % (a['slug'], esc(img), meta(a), esc(a['title'])))
    h.append('''
  <section class="hv-sec" aria-label="Latest insights">
    <div class="hv-wrap">
      <div class="hv-head">
        <h2>Latest AI and automation insights</h2>
        <p>Fresh, sourced analysis on the tools and trends shaping AI automation, outbound, and growth. New articles every weekday.</p>
      </div>
      <ul class="hv-cards">
%s
      </ul>
      <p class="hv-more"><a class="hv-btn hv-btn-ghost" href="/blog/">See all articles</a><a class="hv-btn hv-btn-ghost" href="/newsdesk/">Open the Newsdesk</a><a class="hv-btn hv-btn-ghost" href="/free-seo-tools">Use the free SEO tools</a></p>
    </div>
  </section>
''' % '\n'.join(card(a) for a in cards))
    h.append('  ' + REL_JS + '\n  ' + END)
    return ''.join(h)


def _outside(page):
    """Everything this script must never change: the page without its hv-css block, its font link and the part of <main> above the band."""
    i = page.find('<style id="hv-css">')
    if i >= 0:
        j = page.find('</style>', i) + len('</style>')
        page = page[:i] + page[j:].lstrip('\n')
    page = page.replace(FONT_NEW, FONT_OLD, 1)
    return page[:page.index('<main>')].rstrip() + '\n<main>' + page[page.index(BAND):]


def rebuild(news=None, check=False):
    """Rewrite the homepage sections from the current news list. Returns True when the page is as it should be.
    Called by ops/build_newsdesk.py on every publish; any doubt leaves the homepage exactly as it is."""
    p = os.path.join(ROOT, 'index.html')
    s = open(p, encoding='utf-8').read(); orig = s
    if news is None: news = ND.load_news()
    assert len(news) >= 12, 'not enough news stories to fill the page'
    mi = s.index('<main>') + len('<main>')
    bi = s.index(BAND)
    assert mi < bi, 'newsletter band not found after <main>'
    new_main = build(s, news)
    s = s[:mi] + '\n  <div class="hv-page">\n  ' + new_main + '\n  </div>\n\n  ' + s[bi:]
    if FONT_OLD in s: s = s.replace(FONT_OLD, FONT_NEW, 1)
    if '<style id="hv-css">' in s:
        i = s.find('<style id="hv-css">'); j = s.find('</style>', i) + len('</style>')
        s = s[:i] + CSS + s[j:]
    else:
        s = s.replace('</head>', CSS + '\n</head>', 1)
    for ch in ('\u2014', '\u2013'):
        assert ch not in new_main, 'dash in the new sections'
    # the guard: head, menu, newsletter band, contact form, footer and scripts must come out untouched
    assert _outside(s) == _outside(orig), 'something outside the homepage sections would change'
    assert len(re.findall(r'<h1[\s>]', s)) == 1, 'the page must keep exactly one H1'
    for must in ('id="hv-h1"', 'id="services"', 'id="work"', 'id="packages"', '<section id="contact"', 'aria-label="Latest insights"'):
        assert s.count(must) == 1, 'missing or repeated: ' + must
    print('home v2: %d -> %d bytes, %s' % (len(orig), len(s), 'not written (--check)' if check else ('written' if s != orig else 'already current')))
    if not check and s != orig:
        open(p, 'w', encoding='utf-8').write(s)
    return True


def main():
    rebuild(check='--check' in sys.argv)


if __name__ == '__main__':
    main()
