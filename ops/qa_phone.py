#!/usr/bin/env python3
"""Phone quality gate. Added 2026-12-05.

Opens pages in the real iPhone browser engine (WebKit, iPhone 13 profile) and in Android
Chrome (Pixel 7 profile), with the site served from this checkout, and checks what a reader
on a phone actually gets. It never changes a page.

Hard faults (the run fails):
  - the page scrolls sideways;
  - a button or link shows the phone's own default blue text (the 5 Dec FAQ bug);
  - an opened FAQ answer is cut off;
  - a picture from this site does not load;
  - not exactly one <h1>;
  - structured data (JSON-LD) that does not parse.
Warnings (reported, the run passes):
  - article text smaller than 16px;
  - buttons shorter than 40px;
  - paragraphs longer than 90 words.
Saves a first-screen and a full-page screenshot of every page for each phone.

Usage:
  python3 ops/qa_phone.py blog/some-slug/index.html newsdesk/index.html ...
  python3 ops/qa_phone.py --changed BASE_SHA     # every page changed since BASE_SHA
  python3 ops/qa_phone.py --worktree             # article pages built but not committed yet
Screenshots go to qa-shots/, a summary to qa-shots/summary.md (and the GitHub step summary).
"""
import asyncio, functools, http.server, json, os, subprocess, sys, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'qa-shots')
PORT = 8765
IOS_BLUE = {'rgb(0, 122, 255)', 'rgb(0, 0, 238)'}   # iOS button blue, default link blue
IOS_UA = ("document.addEventListener('DOMContentLoaded',function(){var s=document.createElement('style');"
          "s.textContent=':where(button){color:rgb(0,122,255);font-size:17px;font-weight:400}';"
          "document.head.insertBefore(s,document.head.firstChild);});")

CHECK = r"""async () => {
  const vw = document.documentElement.clientWidth, r = {hard: [], warn: []};
  const over = document.documentElement.scrollWidth - vw;
  if (over > 1) r.hard.push('page scrolls sideways by ' + over + 'px');
  const h1 = document.querySelectorAll('h1').length;
  if (h1 !== 1) r.hard.push(h1 + ' h1 headings (need exactly 1)');
  document.querySelectorAll('script[type="application/ld+json"]').forEach((s, i) => {
    try { JSON.parse(s.textContent); } catch (e) { r.hard.push('structured data block ' + (i + 1) + ' does not parse'); }
  });
  const blue = new Set();
  // every piece of visible text inside a button or link, checked where the text actually sits
  document.querySelectorAll('button, a, summary').forEach(ctl => {
    [ctl, ...ctl.querySelectorAll('*')].forEach(e => {
      if (e.closest('svg') || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;   // svg text is painted by fill, not color
      const b = e.getBoundingClientRect(); if (!b.width || !b.height) return;
      if (%IOS% .includes(getComputedStyle(e).color)) blue.add((ctl.className || ctl.tagName).toString().slice(0, 40));
    });
  });
  if (blue.size) r.hard.push('default blue text on: ' + [...blue].slice(0, 5).join(', '));
  for (const img of document.images) {
    if (!img.src.startsWith(location.origin)) continue;
    img.loading = 'eager';
    if (!img.complete) await new Promise(ok => { img.onload = img.onerror = ok; setTimeout(ok, 4000); });
    if (!img.naturalWidth) r.hard.push('picture does not load: ' + img.src.replace(location.origin, ''));
  }
  const items = [...document.querySelectorAll('.faq-item')];
  for (const it of items) {
    const q = it.querySelector('.faq-question'), a = it.querySelector('.faq-answer'), inner = it.querySelector('.faq-answer-inner');
    if (!q || !a || !inner) continue;
    if (!it.classList.contains('active')) q.click();
    await new Promise(ok => setTimeout(ok, 450));
    if (inner.scrollHeight - a.clientHeight > 2) r.hard.push('FAQ answer cut off: "' + q.textContent.trim().slice(0, 50) + '"');
    if (it.classList.contains('active')) q.click();
  }
  const ps = [...document.querySelectorAll('.article-content p')].filter(p => p.textContent.trim().length > 60);
  const small = ps.filter(p => parseFloat(getComputedStyle(p).fontSize) < 16).length;
  if (small) r.warn.push(small + ' paragraphs below 16px');
  const longp = ps.filter(p => p.textContent.trim().split(/\s+/).length > 90).length;
  if (longp) r.warn.push(longp + ' paragraphs over 90 words');
  const tiny = [...document.querySelectorAll('button')].filter(b => { const x = b.getBoundingClientRect(); return x.width && x.height && x.height < 40; }).length;
  if (tiny) r.warn.push(tiny + ' buttons shorter than 40px');
  return r;
}""".replace('%IOS%', json.dumps(sorted(IOS_BLUE)))


def worktree_pages():
    """Article pages built in this run and not committed yet (used inside the publish workflows)."""
    out = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=all', '--', 'blog'], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return sorted({l[3:].strip() for l in out.splitlines() if l[3:].strip().endswith('/index.html')
                   and l[3:].strip().count('/') == 2})


def changed_pages(base):
    out = subprocess.run(['git', 'diff', '--name-only', base, 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout
    return [p for p in out.split() if p.endswith('index.html') and os.path.exists(os.path.join(ROOT, p))
            and (p.startswith('blog/') or p.startswith('newsdesk/') or p.startswith('newsletter/'))]


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


async def run(pages):
    from playwright.async_api import async_playwright
    os.makedirs(OUT, exist_ok=True)
    results = []
    async with async_playwright() as p:
        for name, engine, dev in (('iPhone', p.webkit, 'iPhone 13'), ('Android', p.chromium, 'Pixel 7')):
            b = await engine.launch()
            ctx = await b.new_context(**p.devices[dev])
            if name == 'iPhone':
                # WebKit on Linux does not load iOS's own control styles, so add them back at the
                # lowest priority: any rule the site sets wins, an unstyled button shows iOS blue.
                await ctx.add_init_script(IOS_UA)
            pg = await ctx.new_page()
            for path in pages:
                url = 'http://127.0.0.1:%d/%s' % (PORT, path[:-len('index.html')])
                slug = path.replace('/index.html', '').replace('/', '_') or 'home'
                try:
                    await pg.goto(url, wait_until='load', timeout=45000)
                    await pg.wait_for_timeout(600)
                    await pg.screenshot(path=os.path.join(OUT, '%s_%s_first-screen.png' % (slug, name)))
                    res = await pg.evaluate(CHECK)
                except Exception as ex:
                    res = {'hard': ['page did not load (%s)' % str(ex)[:120]], 'warn': []}
                try:   # full page in parts: an image may not be taller than 32,767 pixels
                    await pg.evaluate('scrollTo(0,0)')
                    w, h, dpr = await pg.evaluate('[document.documentElement.clientWidth, document.documentElement.scrollHeight, devicePixelRatio]')
                    step = int(30000 / dpr)
                    for k, y in enumerate(range(0, h, step)):
                        await pg.screenshot(path=os.path.join(OUT, '%s_%s_full-%d.png' % (slug, name, k + 1)), full_page=True,
                                            clip={'x': 0, 'y': y, 'width': w, 'height': min(step, h - y)})
                except Exception as ex:
                    res['warn'].append('screenshot skipped (%s)' % str(ex)[:80])
                results.append((path, name, res))
            await b.close()
    return results


def main(argv):
    if argv[:1] == ['--worktree']:
        pages = worktree_pages()
    elif argv[:1] == ['--changed']:
        pages = changed_pages(argv[1]) if len(argv) > 1 else []
    else:
        pages = [a for a in argv if a.endswith('index.html')]
    if not pages:
        print('qa_phone: no pages to check'); return 0
    srv = serve()
    try:
        results = asyncio.run(run(pages))
    finally:
        srv.shutdown()
    lines = ['## Phone check: %d page(s), real iPhone engine and Android Chrome' % len(pages), '']
    failed = 0
    for path, dev, r in results:
        mark = 'FAIL' if r['hard'] else 'pass'
        failed += bool(r['hard'])
        lines.append('- **%s** %s on %s%s%s' % (mark, path, dev,
                     (': ' + '; '.join(r['hard'])) if r['hard'] else '',
                     (' (warnings: ' + '; '.join(r['warn']) + ')') if r['warn'] else ''))
    lines += ['', 'Screenshots: qa-shots artifact.' if os.environ.get('GITHUB_ACTIONS') else 'Screenshots: %s' % OUT]
    text = '\n'.join(lines)
    print(text)
    open(os.path.join(OUT, 'summary.md'), 'w').write(text + '\n')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a').write(text + '\n')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
