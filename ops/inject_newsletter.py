#!/usr/bin/env python3
"""imisofts AI newsletter signup, on every page of imisofts.com.

Added 2026-12-05 (Sprint 1 of the imisofts AI plan, stories S3.1, S3.2, S3.6, S3.7).

What it does, on every .html file that has the site footer:
  1. Footer box. One marked block in the footer, placed just before the
     "Partners and platforms" row (or before the footer brand block if a page has
     no partners row). Rewritten from FOOTER_BLOCK on every run.
  2. CSS. One marked <style id="imi-nl-css"> in <head>.
  3. Script. One small inline script inside the footer block. It
       - sends every form.imi-nl to Kit with fetch and shows the result in place,
       - drops bot signups (hidden honeypot field, or a submit within 1.5 s of load),
       - sends the GA4 event newsletter_signup with nl_spot (footer, article, page,
         newsdesk, home),
       - adds the article box once, at the end of article.article-content, on
         /blog/<slug>/ pages. Builders copy the footer from a live template page,
         so the box survives every rebuild without touching the builders.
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
    ".imi-nl-sr{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}"
    ".imi-nl-hp{position:absolute!important;left:-9999px!important;width:1px!important;height:1px!important;opacity:0!important}"
    ".imi-nl{margin:0}"
    ".imi-nl-row{display:flex;gap:10px;margin:0}"
    ".imi-nl-input{flex:1 1 auto;min-width:0;height:48px;margin:0;padding:0 14px;border-radius:10px;border:1px solid #d4d4d8;"
    "background:#fff;color:#0f172a;font-family:inherit;font-size:15px;line-height:1.2;box-sizing:border-box}"
    ".imi-nl-input::placeholder{color:#94a3b8}"
    ".imi-nl-input:focus{outline:2px solid #F45407;outline-offset:2px;border-color:#F45407}"
    ".imi-nl-btn{flex:0 0 auto;height:48px;margin:0;padding:0 22px;border:0;border-radius:10px;background:#F45407;color:#fff;"
    "font-family:inherit;font-weight:600;font-size:15px;line-height:1;cursor:pointer;white-space:nowrap;box-sizing:border-box}"
    ".imi-nl-btn:hover{background:#d94a05}.imi-nl-btn:focus-visible{outline:2px solid #0f172a;outline-offset:2px}"
    ".imi-nl-btn[disabled]{opacity:.7;cursor:wait}"
    ".imi-nl-note{font-size:12.5px;line-height:1.5;margin:8px 0 0;min-height:19px;color:#64748b}"
    ".imi-nl-note.is-ok{color:#15803d;font-weight:600;font-size:14px}.imi-nl-note.is-err{color:#b91c1c}"
    ".imi-nl-eyebrow{display:block;font-size:12px;font-weight:600;letter-spacing:1.2px;text-transform:uppercase;color:#F45407;margin:0 0 8px}"
    ".imi-nl-title{font-size:21px;line-height:1.3;font-weight:700;color:#0f172a;margin:0 0 6px}"
    ".imi-nl-sub{font-size:14.5px;line-height:1.6;color:#475569;margin:0 0 16px}"
    # footer variant (dark footer)
    ".imi-nl-foot{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:20px 48px;align-items:center;"
    "padding:32px;margin:0 0 48px;border:1px solid rgba(244,84,7,.35);border-radius:16px;background:rgba(255,255,255,.03)}"
    ".imi-nl-foot .imi-nl-title{color:#fff}.imi-nl-foot .imi-nl-sub{color:#9a9a9a;margin:0}"
    ".imi-nl-foot .imi-nl-input{border-color:#3f3f46}.imi-nl-foot .imi-nl-note{color:#8a8a8a}"
    ".imi-nl-foot .imi-nl-btn:focus-visible{outline-color:#fff}"
    ".imi-nl-foot .imi-nl-note.is-ok{color:#4ade80}.imi-nl-foot .imi-nl-note.is-err{color:#fca5a5}"
    # light card variant (article end, /newsletter, newsdesk)
    ".imi-nl-card{margin:40px 0 8px;padding:28px;border:1px solid #e2e8f0;border-top:4px solid #F45407;border-radius:16px;"
    "background:#fff;text-align:left;box-sizing:border-box}"
    ".imi-nl-card .imi-nl-input{background:#f8fafc;border-color:#cbd5e1}"
    ".imi-nl-hero{max-width:600px;margin:28px auto 0}"
    "@media (max-width:768px){.imi-nl-foot{grid-template-columns:1fr;padding:22px}.imi-nl-row{flex-direction:column}"
    ".imi-nl-btn{width:100%}.imi-nl-card{padding:22px}.imi-nl-title{font-size:19px}}"
    "</style>")


def form_html(spot, ident):
    """The signup form itself. Plain HTML, so it also works with JavaScript off."""
    return ('<form class="imi-nl" action="%s" method="post" data-spot="%s">'
            '<label class="imi-nl-sr" for="imi-nl-email-%s">Email address</label>'
            '<div class="imi-nl-row">'
            '<input id="imi-nl-email-%s" class="imi-nl-input" type="email" name="email_address" placeholder="you@company.com" autocomplete="email" required>'
            '<input class="imi-nl-hp" type="text" name="imi_hp" tabindex="-1" autocomplete="off" aria-hidden="true">'
            '<button class="imi-nl-btn" type="submit">Join free</button>'
            '</div>'
            '<p class="imi-nl-note" aria-live="polite">No spam. One click to unsubscribe.</p>'
            '</form>') % (KIT % FORMS[spot], spot, ident, ident)


def card_html(spot, ident, title, sub, extra_class=""):
    """A light signup card (article end, /newsletter page, newsdesk)."""
    return ('<div class="imi-nl-card%s" id="newsletter-%s">'
            '<p class="imi-nl-title">%s</p><p class="imi-nl-sub">%s</p>%s</div>'
            ) % ((" " + extra_class) if extra_class else "", ident, title, sub, form_html(spot, ident))


ARTICLE_CARD = card_html("article", "article", "Liked this? Get the next one first.",
                         "imisofts AI: the AI, security and growth stories that matter, plus one thing to do today. Twice a week, free.")

SCRIPT = ('<script id="imi-nl-js">(function(){'
    'if(window.__imiNL)return;window.__imiNL=1;var t0=Date.now();'
    'var ART=' + repr(ARTICLE_CARD).replace("</", "<\\/") + ';'
    'function q(){window.dataLayer=window.dataLayer||[];window.dataLayer.push(arguments);}'
    'function track(s){try{(window.gtag||q)("event","newsletter_signup",{nl_spot:s});}catch(e){}}'
    'function bind(f){if(f.__b)return;f.__b=1;f.addEventListener("submit",function(e){e.preventDefault();'
    'var n=f.querySelector(".imi-nl-note"),b=f.querySelector(".imi-nl-btn"),m=f.querySelector("input[type=email]"),h=f.querySelector(".imi-nl-hp");'
    'function ok(){var r=f.querySelector(".imi-nl-row");if(r)r.style.display="none";n.textContent="You\'re in. Your welcome email is on its way, check your inbox.";n.className="imi-nl-note is-ok";}'
    'if((h&&h.value)||Date.now()-t0<1500){ok();return;}'
    'var v=(m.value||"").trim();if(!v||!m.checkValidity()){n.textContent="Enter a valid email address.";n.className="imi-nl-note is-err";m.focus();return;}'
    'var o=b.textContent;b.disabled=true;b.textContent="Joining...";var d=new FormData();d.append("email_address",v);'
    'fetch(f.action,{method:"POST",body:d,headers:{Accept:"application/json"}})'
    '.then(function(r){if(!r.ok)throw new Error(r.status);ok();track(f.getAttribute("data-spot")||"");})'
    '.catch(function(){b.disabled=false;b.textContent=o;n.textContent="That did not go through. Try again, or email growth@imisofts.com.";n.className="imi-nl-note is-err";});'
    '});}'
    'function init(){var a=document.querySelector("article.article-content");'
    'if(a&&/^\\/blog\\/[^\\/]+\\/?$/.test(location.pathname)&&!document.getElementById("newsletter-article")){'
    'var w=document.createElement("div");w.innerHTML=ART;a.appendChild(w.firstChild);}'
    '[].forEach.call(document.querySelectorAll("form.imi-nl"),bind);}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();'
    '})();</script>')


def footer_block(ind):
    i2, i3 = ind + "  ", ind + "    "
    return (NL_START + "\n" +
            ind + '<div class="imi-nl-foot" id="newsletter-signup">\n' +
            i2 + '<div class="imi-nl-copy">\n' +
            i3 + '<span class="imi-nl-eyebrow">imisofts AI</span>\n' +
            i3 + '<p class="imi-nl-title">Stay ahead of AI in 5 minutes, twice a week</p>\n' +
            i3 + '<p class="imi-nl-sub">AI, security and growth news for people who run a business. Free.</p>\n' +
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
    return html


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
            if 'class="footer"' not in html:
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
