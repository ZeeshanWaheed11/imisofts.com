#!/usr/bin/env python3
"""imisofts AI newsletter signup, on every page of imisofts.com.

Added 2026-12-05 (Sprint 1 of the imisofts AI plan, stories S3.1, S3.2, S3.6, S3.7).

Scope (5 Dec 2026, 21:50, Zeeshan: "If you think pilot article is good and didn't disturbed the
current rankings then do it for all ... following the same sign up box position like forbes, rundown"):
every blog article (/blog/<slug>/), the newsdesk and /newsletter/. Only the footer block, the CSS and
the script are added; the article text, title, description, headings and schema are never touched.

Placement, copied from The Rundown's story pages (checked 5 Dec 2026):
  - phones and tablets (under 1200px): one card right after the article, then the footer box;
  - desktop (1200px and up, where the blog sidebar shows): the card sits in the sticky right
    sidebar, under the table of contents (plain HTML, so nothing moves on load), then the footer box.
  No pop-up: Google treats pop-ups that cover the article on phones as intrusive.

What it does, on every allowed .html file that has the site footer:
  1. Footer box. One marked block in the footer, placed just before the
     "Partners and platforms" row (or before the footer brand block if a page has
     no partners row). Rewritten from FOOTER_BLOCK on every run.
  2. CSS. One marked <style id="imi-nl-css"> in <head>.
  3. Script. One small inline script inside the footer block. It
       - sends every form.imi-nl to Kit with fetch and shows the result in place,
       - drops bot signups (hidden honeypot field, or a submit within 1.5 s of load),
       - sends the GA4 event newsletter_signup with nl_spot (footer, article, page,
         newsdesk, home),
       - on /blog/<slug>/ pages where the sidebar is hidden (phones, tablets, pages without a
         sidebar) adds the article box once at the end of the article. Builders copy the footer
         from a live template page, and the publish workflows run this file after every build.
     With JavaScript off the forms still post to Kit, which redirects to
     /newsletter/welcome/.

Additive and idempotent: run it again and nothing changes. Nothing else is touched.
Kit forms (all auto-confirm, so the welcome email goes out on signup):
  footer 10287717, article 10287730, /newsletter page 10287732, newsdesk 10287735,
  homepage 10287737.

Run from the repo root:  python3 ops/inject_newsletter.py
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = "https://app.kit.com/forms/%d/subscriptions"
FORMS = {"footer": 10287717, "article": 10287730, "page": 10287732, "newsdesk": 10287735, "home": 10287737}

NL_START = "<!-- footer-newsletter:start -->"
NL_END = "<!-- footer-newsletter:end -->"
CSS_OPEN = '<style id="imi-nl-css">'
FP_START = "<!-- footer-partners:start -->"
SKIP_DIRS = {".git", ".github", "node_modules", "ops", "content", "assets", "data", "functions"}

CSS = (CSS_OPEN +
    # shared parts (2026-12-05 v2: calmer card, 16px field so phones do not zoom, stacks itself when narrow)
    ".imi-nl-sr{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}"
    ".imi-nl-hp{position:absolute!important;left:-9999px!important;width:1px!important;height:1px!important;opacity:0!important}"
    ".imi-nl{margin:0}"
    ".imi-nl-row{display:flex;gap:8px;margin:0}"
    ".imi-nl-input{flex:1 1 auto;min-width:0;height:50px;margin:0;padding:0 14px;border-radius:8px;border:1px solid #cbd5e1;"
    "background:#fff;color:#0f172a;font-family:inherit;font-size:16px;line-height:1.2;box-sizing:border-box;-webkit-appearance:none;appearance:none}"
    ".imi-nl-input::placeholder{color:#94a3b8}"
    ".imi-nl-input:focus{outline:2px solid #0f172a;outline-offset:1px;border-color:#0f172a}"
    ".imi-nl-input[aria-invalid=true]{border-color:#b91c1c}"
    ".imi-nl-btn{flex:0 0 auto;height:50px;margin:0;padding:0 22px;border:0;border-radius:8px;background:#D24704;color:#fff;"
    "font-family:inherit;font-weight:600;font-size:16px;line-height:1;cursor:pointer;white-space:nowrap;box-sizing:border-box;-webkit-tap-highlight-color:transparent}"
    ".imi-nl-btn:hover{background:#B53C03}.imi-nl-btn:active{transform:translateY(1px)}.imi-nl-btn:focus-visible{outline:2px solid #0f172a;outline-offset:2px}"
    ".imi-nl-btn[disabled]{opacity:.7;cursor:wait}"
    ".imi-nl .imi-nl-note{font-size:13px;line-height:1.5;margin:10px 0 0;color:#64748b}"
    ".imi-nl .imi-nl-note.is-ok{color:#15803d;font-weight:600;font-size:15px;margin-top:4px}"
    ".imi-nl .imi-nl-note.is-ok::before{content:'';display:inline-block;width:6px;height:11px;margin:0 10px 2px 2px;border:solid currentColor;border-width:0 2px 2px 0;transform:rotate(45deg)}"
    ".imi-nl .imi-nl-note.is-err{color:#b91c1c}"
    ".imi-nl-card .imi-nl-kicker,.imi-nl-foot .imi-nl-kicker{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;color:#0f172a;margin:0 0 10px;line-height:1.3}"
    ".imi-nl-mark{width:21px;height:14px;flex:none;fill:#F45407}"
    ".imi-nl-card .imi-nl-title,.imi-nl-foot .imi-nl-title{font-size:22px;line-height:1.25;font-weight:700;letter-spacing:-.01em;color:#0f172a;margin:0 0 8px}"
    ".imi-nl-card .imi-nl-sub,.imi-nl-foot .imi-nl-sub{font-size:15px;line-height:1.55;color:#475569;margin:0 0 14px}"
    ".imi-nl-card .imi-nl-points{list-style:none;margin:0 0 18px;padding:0}"
    ".imi-nl-card .imi-nl-points li{position:relative;padding:0 0 0 26px;margin:0 0 7px;font-size:14.5px;line-height:1.45;color:#334155}"
    ".imi-nl-card .imi-nl-points li::before{content:'';position:absolute;left:4px;top:3px;width:5px;height:10px;border:solid #0f172a;border-width:0 2px 2px 0;transform:rotate(45deg)}"
    # light card (article end, /newsletter, newsdesk)
    ".imi-nl-card{container-type:inline-size;margin:40px 0 8px;padding:26px;border:1px solid #e2e8f0;border-radius:12px;"
    "background:#fff;text-align:left;box-sizing:border-box;box-shadow:0 1px 2px rgba(15,23,42,.04)}"
    "@container (max-width:440px){.imi-nl-card .imi-nl-row{flex-direction:column}.imi-nl-card .imi-nl-btn{width:100%}}"
    # sidebar variant (desktop): compact, sits under the table of contents like The Rundown's sidebar card
    ".imi-nl-card.is-side{margin:0 0 24px;padding:20px;box-shadow:none;background:#fff}"
    ".imi-nl-card.is-side .imi-nl-title{font-size:18px;line-height:1.3;margin:0 0 6px}"
    ".imi-nl-card.is-side .imi-nl-sub{font-size:14px;line-height:1.5;margin:0 0 12px}"
    ".imi-nl-card.is-side .imi-nl-row{flex-direction:column}.imi-nl-card.is-side .imi-nl-btn{width:100%;height:46px}"
    ".imi-nl-card.is-side .imi-nl-input{height:46px}.imi-nl-card.is-side .imi-nl-note{font-size:12px}"
    # footer card (dark footer)
    ".imi-nl-foot{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);gap:20px 48px;align-items:center;"
    "padding:32px;margin:0 0 48px;border:1px solid rgba(255,255,255,.12);border-radius:14px;background:rgba(255,255,255,.03)}"
    ".imi-nl-foot .imi-nl-kicker{color:#e2e8f0}.imi-nl-foot .imi-nl-title{color:#fff}.imi-nl-foot .imi-nl-sub{color:#a1a1aa;margin:0}"
    ".imi-nl-foot .imi-nl-input{border-color:#3f3f46}.imi-nl-foot .imi-nl-input:focus{outline-color:#fff;border-color:#fff}.imi-nl-foot .imi-nl-note{color:#8a8a8a}"
    ".imi-nl-foot .imi-nl-btn:focus-visible{outline-color:#fff}"
    ".imi-nl-foot .imi-nl-note.is-ok{color:#4ade80}.imi-nl-foot .imi-nl-note.is-err{color:#fca5a5}"
    "@media (max-width:768px){.imi-nl-foot{grid-template-columns:1fr;padding:22px;gap:16px}.imi-nl-foot .imi-nl-row{flex-direction:column}"
    ".imi-nl-foot .imi-nl-btn{width:100%}.imi-nl-card{padding:20px;margin-top:32px}.imi-nl-card .imi-nl-title{font-size:20px}}"
    "</style>")


MARK = ('<svg class="imi-nl-mark" viewBox="28 80 172 112" aria-hidden="true" focusable="false">'
        '<circle cx="48" cy="170" r="18"/><path d="M84,84 L136,84 L118,188 L66,188 Z"/><path d="M146,84 L198,84 L180,188 L128,188 Z"/></svg>')
KICKER = '<p class="imi-nl-kicker">' + MARK + 'imisofts AI newsletter</p>'
POINTS = ('What changed in AI this week, and why it matters', 'One security threat to watch, and the fix',
          'One move you can make today')


def form_html(spot, ident, track=None):
    """The signup form itself. Plain HTML, so it also works with JavaScript off (Kit then checks the address).
    spot picks the Kit form; track (default: spot) is the nl_spot label sent to GA4."""
    return ('<form class="imi-nl" action="%s" method="post" data-spot="%s" novalidate>'
            '<label class="imi-nl-sr" for="imi-nl-email-%s">Email address</label>'
            '<div class="imi-nl-row">'
            '<input id="imi-nl-email-%s" class="imi-nl-input" type="email" name="email_address" placeholder="Enter your email" '
            'autocomplete="email" inputmode="email" autocapitalize="off" spellcheck="false" enterkeyhint="send" required>'
            '<input class="imi-nl-hp" type="text" name="imi_hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
            '<button class="imi-nl-btn" type="submit">Subscribe free</button>'
            '</div>'
            '<p class="imi-nl-note" aria-live="polite">Free. No spam. Unsubscribe in one click.</p>'
            '</form>') % (KIT % FORMS[spot], track or spot, ident, ident)


def card_html(spot, ident, title, sub, extra_class="", points=False, track=None):
    """A light signup card (article end, /newsletter page, newsdesk)."""
    pts = ('<ul class="imi-nl-points">%s</ul>' % ''.join('<li>%s</li>' % p for p in POINTS)) if points else ''
    return ('<div class="imi-nl-card%s" id="newsletter-%s">%s'
            '<p class="imi-nl-title">%s</p><p class="imi-nl-sub">%s</p>%s%s</div>'
            ) % ((" " + extra_class) if extra_class else "", ident, KICKER, title, sub, pts, form_html(spot, ident, track))


ARTICLE_CARD = card_html("article", "article", "Found this useful? Get the next one first.",
                         "Twice a week, the AI and security news that matters to your business, plus one move you can make today. "
                         "Five minutes to read.")

# Desktop sidebar card (The Rundown's story-page layout). Plain HTML inside the blog sidebar, under
# the table of contents, so it is in place from the first paint (no layout shift) and works without
# JavaScript. The sidebar is hidden under 1200px, and there the script puts ARTICLE_CARD after the article.
SIDE_START = "<!-- sidebar-newsletter:start -->"
SIDE_END = "<!-- sidebar-newsletter:end -->"
SIDE_CARD = (SIDE_START + card_html("article", "side", "Get the next one first.",
             "Twice a week: the AI and security news that matters to your business. Five minutes to read.",
             extra_class="is-side", track="sidebar") + SIDE_END)


def add_side(html, report):
    """Keep exactly one SIDE_CARD in the blog sidebar, right after its table of contents."""
    a = html.find('<aside class="blog-sidebar"')
    if a == -1:
        return html
    e = html.find("</aside>", a)
    if e == -1:
        return html
    s = html.find(SIDE_START, a, e)
    if s != -1:
        x = html.find(SIDE_END, s) + len(SIDE_END)
        if html[s:x] != SIDE_CARD:
            html = html[:s] + SIDE_CARD + html[x:]
            report["side"] = report.get("side", 0) + 1
        return html
    t = html.find('<nav class="toc"', a, e)
    if t != -1:
        at = html.find("</nav>", t, e)
        if at == -1:
            return html
        at += len("</nav>")
    else:
        at = html.find(">", a) + 1
    html = html[:at] + SIDE_CARD + html[at:]
    report["side"] = report.get("side", 0) + 1
    return html


SCRIPT = ('<script id="imi-nl-js">(function(){'
    'if(window.__imiNL)return;window.__imiNL=1;var t0=Date.now();'
    'var ART=' + repr(ARTICLE_CARD).replace("</", "<\\/") + ';'
    'function q(){window.dataLayer=window.dataLayer||[];window.dataLayer.push(arguments);}'
    'function track(s){try{(window.gtag||q)("event","newsletter_signup",{nl_spot:s});}catch(e){}}'
    'function bind(f){if(f.__b)return;f.__b=1;f.addEventListener("submit",function(e){e.preventDefault();'
    'var n=f.querySelector(".imi-nl-note"),b=f.querySelector(".imi-nl-btn"),m=f.querySelector("input[type=email]"),h=f.querySelector(".imi-nl-hp");'
    'function ok(){var r=f.querySelector(".imi-nl-row");if(r)r.style.display="none";n.textContent="You\'re in. Check your inbox for your welcome email.";n.className="imi-nl-note is-ok";m.removeAttribute("aria-invalid");}'
    'if((h&&h.value)||Date.now()-t0<1500){ok();return;}'
    'var v=(m.value||"").trim();if(!v||!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]{2,}$/.test(v)){n.textContent=v?"That email address looks incomplete. Please check it.":"Enter your email address to subscribe.";n.className="imi-nl-note is-err";m.setAttribute("aria-invalid","true");m.focus();return;}'
    'var o=b.textContent;b.disabled=true;b.textContent="Subscribing...";var d=new FormData();d.append("email_address",v);'
    'fetch(f.action,{method:"POST",body:d,headers:{Accept:"application/json"}})'
    # 2026-12-06: Kit answers 200 with {"status":"quarantined","url":...} when its bot check wants a
    # human check first (seen in testing after several signups from one browser). Before, the page said
    # "You're in" and nothing arrived. Now the visitor goes to Kit's own one-step security check, which
    # subscribes them and then redirects to /newsletter/welcome/.
    '.then(function(r){if(!r.ok)throw new Error(r.status);return r.json().catch(function(){return {};});})'
    '.then(function(j){if(j&&j.status==="quarantined"&&typeof j.url==="string"&&j.url.indexOf("https://app.kit.com/")===0){'
    'n.textContent="One more step: a quick security check, then you are subscribed.";n.className="imi-nl-note is-ok";window.location.assign(j.url);return;}'
    'ok();track(f.getAttribute("data-spot")||"");})'
    '.catch(function(){b.disabled=false;b.textContent=o;n.textContent="That did not go through. Please try again in a moment.";n.className="imi-nl-note is-err";});'
    '});}'
    # Where the article card goes (The Rundown's layout). Desktop: the sidebar card is already in the
    # page, so nothing is added. Phones and tablets (sidebar hidden): one card right after the article.
    'var mq=window.matchMedia?window.matchMedia("(min-width:1200px)"):null;'
    'function art(){return document.querySelector("article.article-content")||document.querySelector("article.blog-content")||document.querySelector("article.article-container");}'
    'function place(){var sd=document.getElementById("newsletter-side"),s=document.querySelector("aside.blog-sidebar"),c=document.getElementById("newsletter-article");'
    'if(sd&&s&&window.getComputedStyle(s).display!=="none"){if(c)c.style.display="none";return;}'
    'if(!c){var a=art();if(!a||!/^\\/blog\\/[^\\/]+\\/?$/.test(location.pathname))return;'
    'var w=document.createElement("div");w.innerHTML=ART;c=w.firstChild;a.appendChild(c);}'
    'c.style.display="";[].forEach.call(c.querySelectorAll("form.imi-nl"),bind);}'
    'function init(){place();[].forEach.call(document.querySelectorAll("form.imi-nl"),bind);}'
    'init();if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);'
    'if(mq){if(mq.addEventListener)mq.addEventListener("change",place);else if(mq.addListener)mq.addListener(place);}'
    '})();</script>')


def footer_block(ind):
    i2, i3 = ind + "  ", ind + "    "
    return (NL_START + "\n" +
            ind + '<div class="imi-nl-foot" id="newsletter-signup">\n' +
            i2 + '<div class="imi-nl-copy">\n' +
            i3 + KICKER + '\n' +
            i3 + '<p class="imi-nl-title">Stay ahead of AI in 5 minutes, twice a week</p>\n' +
            i3 + '<p class="imi-nl-sub">The AI and security news that matters to your business, plus one move you can make today. Free.</p>\n' +
            i2 + '</div>\n' +
            i2 + form_html("footer", "footer") + "\n" +
            ind + '</div>\n' +
            ind + SCRIPT + "\n" +
            ind + NL_END)


def add_newsletter(html, report):
    fi = html.find("<footer")
    if fi == -1:
        return html
    fe = html.find("</footer>", fi)
    if fe == -1:
        return html
    s = html.find(NL_START, fi, fe)
    if s != -1:
        ls = html.rfind("\n", 0, s)
        ind = re.match(r"[ \t]*", html[ls + 1:s]).group(0)
        e = html.find(NL_END, s)
        if e == -1:
            return html
        new = footer_block(ind)
        if html[s:e + len(NL_END)] != new:
            html = html[:s] + new + html[e + len(NL_END):]
            report["footer"] += 1
    else:
        a = html.find(FP_START, fi, fe)
        if a == -1:
            a = html.find("<!-- Footer Brand + Newsletter -->", fi, fe)
        if a == -1:
            a = html.find('<div class="footer-top">', fi, fe)
        if a == -1:
            report["no_anchor"].append(1)
            return html
        ls = html.rfind("\n", 0, a)
        ind = re.match(r"[ \t]*", html[ls + 1:a]).group(0)
        html = html[:a] + footer_block(ind) + "\n\n" + ind + html[a:]
        report["footer"] += 1
    c = html.find(CSS_OPEN)
    if c != -1:
        ce = html.find("</style>", c) + len("</style>")
        if html[c:ce] != CSS:
            html = html[:c] + CSS + html[ce:]
            report["css"] += 1
    else:
        h = html.find("</head>")
        if h != -1:
            html = html[:h] + CSS + "\n" + html[h:]
            report["css"] += 1
    return add_side(html, report)


# Pages that carry the box. 5 Dec 2026: started with the newsdesk, /newsletter/ and NEW articles,
# then one existing article as a pilot, then (21:50, Zeeshan's go-ahead) every blog article.
ALLOWED_DIRS = ("newsdesk", "newsletter")
V2_MARK = 'data-article-design="v2"'


def allowed(path, html):
    """Newsdesk, /newsletter/, every /blog/<slug>/ article page, and any page built with the
    phone-first design. 5 Dec 2026: opened to every blog article after the one-article pilot
    (a2p-10dlc-campaign-rejected) passed. The blog index and other pages stay as they are."""
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    if rel.split("/", 1)[0] in ALLOWED_DIRS:
        return True
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "blog" and parts[2] == "index.html":
        return True
    return V2_MARK in html


def inject_file(path):
    """Add the box to one page if it is allowed. Used by ops/article_v2.py. Returns True if changed."""
    html = open(path, encoding="utf-8").read()
    if 'class="footer"' not in html or not allowed(path, html):
        return False
    report = {"files": 0, "changed": 0, "footer": 0, "css": 0, "no_anchor": []}
    new = add_newsletter(html, report)
    if new != html:
        open(path, "w", encoding="utf-8").write(new)
        return True
    return False


def main():
    report = {"files": 0, "changed": 0, "footer": 0, "css": 0, "no_anchor": []}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                html = open(p, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            if 'class="footer"' not in html or not allowed(p, html):
                continue
            report["files"] += 1
            new = add_newsletter(html, report)
            if new != html:
                open(p, "w", encoding="utf-8").write(new)
                report["changed"] += 1
    print("newsletter: %d pages with the site footer, %d changed (footer %d, css %d), %d with no anchor"
          % (report["files"], report["changed"], report["footer"], report["css"], len(report["no_anchor"])))


if __name__ == "__main__":
    sys.exit(main())
