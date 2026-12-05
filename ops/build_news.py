#!/usr/bin/env python3
"""
imisofts news publishing pipeline.
Input:  content/news/<slug>.json  (one file per article: metadata + HTML body)
Output: blog/<slug>/index.html (built from the live template) + updated
        sitemap.xml, news-sitemap.xml, feed.xml, blog/posts-index.json, blog/index.html

Run from repo root:  python3 ops/build_news.py
Idempotent: only builds articles whose page is missing or whose source is newer,
and only adds index entries that are not already present.
"""
import json, re, os, glob, sys, datetime, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, 'blog', 'signal-based-outbound-news-june-2026', 'index.html')
CONTENT_DIR = os.path.join(ROOT, 'content', 'news')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import publish_time as PT   # 2026-11-14: real publish time for new articles (see ops/publish_time.py)
import news_template as NT   # 2026-11-14: news template 2 for new news articles (see ops/news_template.py)
import article_v2 as V2   # 2026-12-05: phone-first design for NEW articles only (see ops/article_v2.py)

def _pubdate(m):
    """RSS pubDate: the real publish moment for new articles, the typed date and time for old ones."""
    return PT.rfc822(m['_pub']) if m.get('_pub') else _rfc822(m['date'], m.get('time','09:00'))

def _lastmod(m):
    """Sitemap lastmod: full timestamp for new articles, bare date for old ones."""
    return PT.iso(m['_pub']) if m.get('_pub') else m['date']

def _sk(m):
    """Sort key: date, then the real publish time for new articles (the typed time for old ones)."""
    return (m['date'], PT.hm(m['_pub']) if m.get('_pub') else m.get('time',''))

def esc(t): return (t or '').replace('&','&amp;')

def submit_indexnow(urls):
    """Best-effort IndexNow ping so Bing (and ChatGPT retrieval) pick up new/updated pages fast. Never breaks the build."""
    _q = os.environ.get("INDEXNOW_QUEUE")
    if _q:  # proposed 2026-11-06: queue now, submit after the deploy is live (ops/indexnow_after_deploy.py)
        _prev = json.load(open(_q)) if os.path.exists(_q) else []
        json.dump(list(dict.fromkeys(_prev + list(urls))), open(_q, "w"))
        print("indexnow: queued %d url(s) for after the deploy" % len(urls))
        return
    import urllib.request
    KEY="8f91c62405dc13875a9db237c23b51f6"
    urls=list(dict.fromkeys(urls))
    try:
        payload=json.dumps({"host":"imisofts.com","key":KEY,"keyLocation":f"https://imisofts.com/{KEY}.txt","urlList":urls}).encode()
        req=urllib.request.Request("https://api.indexnow.org/indexnow",data=payload,headers={"Content-Type":"application/json; charset=utf-8"},method="POST")
        with urllib.request.urlopen(req,timeout=20) as r:
            print("indexnow: submitted %d url(s), HTTP %s"%(len(urls), getattr(r,"status",r.getcode())))
    except Exception as e:
        print("indexnow: skipped (%s)"%e)

def _rfc822(date_iso, hm='09:00'):
    """RSS 2.0 pubDate (RFC 822) from the spec's YYYY-MM-DD and optional HH:MM, site time UTC+4. Added 2026-09-26."""
    import datetime as _d, email.utils as _eu
    try:
        h, m = [int(x) for x in str(hm or '09:00').split(':')[:2]]
    except Exception:
        h, m = 9, 0
    dt = _d.datetime.fromisoformat(str(date_iso)[:10]).replace(hour=h, minute=m, tzinfo=_d.timezone(_d.timedelta(hours=4)))
    return _eu.format_datetime(dt)

def _bump_channel(feed, rfc):
    """Set the channel lastBuildDate and pubDate (header only, before the first <item>). Added 2026-09-26."""
    i = feed.find('<item>')
    head, tail = (feed[:i], feed[i:]) if i > 0 else (feed, '')
    head = re.sub(r'<lastBuildDate>[^<]*</lastBuildDate>', '<lastBuildDate>%s</lastBuildDate>' % rfc, head, count=1)
    head = re.sub(r'<pubDate>[^<]*</pubDate>', '<pubDate>%s</pubDate>' % rfc, head, count=1)
    return head + tail

import datetime as _dtmod
def human_date(iso):
    return _dtmod.date.fromisoformat(iso[:10]).strftime('%B %-d, %Y')

def fix_chrome(s, date_iso):
    """Heal the visible byline date and the client-count claim. Idempotent."""
    _pt=PT.parse(date_iso)   # 2026-11-14: a page with a full publish stamp shows its date AND time
    if _pt:
        s=re.sub(r'<time datetime="[^"]*">[^<]*</time>', lambda m: PT.time_tag(_pt), s, count=1)
    else:
        dp=date_iso[:10]
        s=re.sub(r'<time datetime="[^"]*">[^<]*</time>', '<time datetime="%s">%s</time>'%(dp, human_date(dp)), s, count=1)
    s=s.replace('Join 500+ businesses','Join 200+ businesses')
    s=s.replace('#F45407;">500+</div>','#F45407;">200+</div>')
    return s

def faq_items_html(faqs):
    out=''
    for q,a in faqs:
        out+=f'<div class="faq-item"><button class="faq-question">{q}<span>+</span></button><div class="faq-answer"><div class="faq-answer-inner"><p>{a}</p></div></div></div>'
    return out

def cta_html(h2):
    return (f'<div class="blog-cta-banner"><h2>{h2}</h2>'
            f'<p>We design, build, and run it for you, integrated with the tools you already use. Free audit in 24 hours.</p>'
            f'<a href="/free-audit" class="cta-btn">Get Your Free Audit <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3"></path></svg></a></div>')

def build_article(meta, tpl):
    slug=meta['slug']; URL=f'https://imisofts.com/blog/{slug}/'
    T=meta['title']; TH=esc(T); DESC=meta['desc']; DATE=meta['date']; KW=meta.get('keywords','')
    PUB=meta.get('_pub'); DP=PT.iso(PUB) if PUB else DATE   # full stamp for new articles, bare date for old ones
    faqs=[(q,a) for q,a in meta['faqs']]
    s=tpl
    s=s.replace('https://imisofts.com/blog/signal-based-outbound-news-june-2026/',URL)
    s=re.sub(r'<title>[^<]*</title>',f'<title>{TH}</title>',s,count=1)
    for pat,val in [('description',DESC),('og:description',DESC),('twitter:description',DESC)]:
        s=re.sub(r'(<meta (?:property|name)="'+pat+r'" content=")[^"]*(")',lambda m:m.group(1)+DESC+m.group(2),s,count=1)
    for pat in ['og:title','twitter:title']:
        s=re.sub(r'(<meta (?:property|name)="'+pat+r'" content=")[^"]*(")',lambda m:m.group(1)+TH+m.group(2),s,count=1)
    news=json.dumps({"@context":"https://schema.org","@type":"NewsArticle","headline":T,"description":DESC,"url":URL,"mainEntityOfPage":URL,"datePublished":DP,"dateModified":DP,"author":{"@type":"Person","name":"Zeeshan Waheed","url":"https://imisofts.com/author/zeeshan-waheed/"},"publisher":{"@type":"Organization","name":"imisofts","url":"https://imisofts.com","logo":{"@type":"ImageObject","url":"https://imisofts.com/og-image.jpg"}},"image":"https://imisofts.com/og-image.jpg","articleSection":"Industry News","keywords":KW},indent=1)
    crumb=json.dumps({"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"Home","item":"https://imisofts.com/"},{"@type":"ListItem","position":2,"name":"Blog","item":"https://imisofts.com/blog/"},{"@type":"ListItem","position":3,"name":"Industry News","item":"https://imisofts.com/blog/?cat=industry-news"},{"@type":"ListItem","position":4,"name":T,"item":URL}]},indent=1)
    faqsch=json.dumps({"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]},indent=1)
    def repl(m):
        try: o=json.loads(m.group(1))
        except: return m.group(0)
        t=o.get('@type')
        nb={'NewsArticle':news,'BreadcrumbList':crumb,'FAQPage':faqsch}.get(t)
        return '<script type="application/ld+json">\n'+nb+'\n</script>' if nb else m.group(0)
    s=re.sub(r'<script type="application/ld\+json">(.*?)</script>',repl,s,flags=re.S)
    s=re.sub(r'<span class="current">[^<]*</span>',f'<span class="current">{TH}</span>',s,count=1)
    s=re.sub(r'<h1>[^<]*</h1>',f'<h1>{TH}</h1>',s,count=1)
    faq_section=f'<section class="faq-section" id="faq">\n<h2>Frequently Asked Questions</h2>\n{faq_items_html(faqs)}\n</section>'
    _text=(PT.fix_dateline(meta['body'],PUB) if PUB else meta['body'])
    if meta.get('_tpl2'): body=_text+'\n'+NT.after_body(meta, ROOT)+'\n'+faq_section   # new articles: related coverage and the About box
    else: body=_text+'\n'+cta_html(meta.get('cta','Want this built for your business?'))+'\n'+faq_section
    i=s.find('<article class="article-content">'); j=s.find('</article>')
    s=s[:i]+'<article class="article-content">\n'+body+'\n'+s[j:]
    # ---- images (2026-09-26): only specs that carry an "image" block get a hero (+ optional chart).
    # Older specs have no block, so previously published pages are byte-for-byte unchanged by this step.
    try:
        import render_images
        _imgs=render_images.ensure_images(meta, ROOT)
        if _imgs: s=render_images.apply_images_to_html(s, meta, _imgs); print('images: %s'%_imgs['hero_webp'])
        if _imgs and _imgs.get('style')=='v2': meta['_imgs']=_imgs   # 2026-11-18: blog card picture for image system 2
    except Exception as _ie:
        print('images skipped for %s: %s'%(slug,_ie))
    # ---- key numbers (2026-09-26): only specs that carry a "key_numbers" block get the dated table.
    try:
        import key_numbers
        _s2=key_numbers.apply(s, meta)
        if _s2!=s: s=_s2; print('key numbers: %d rows'%len(key_numbers.spec_block(meta)['rows']))
    except Exception as _ke:
        print('key numbers skipped for %s: %s'%(slug,_ke))
    s=fix_chrome(s, DP)
    if PUB: s=PT.og_times(s, PUB)
    if meta.get('_tpl2'): s=NT.finish(s, meta)
    s=re.sub(r'(\d+)\s*min read', '%d min read'%meta.get('read_time',6), s, count=1)
    # validate
    mainpart=s[s.find('<article'):s.find('</article>')]
    assert mainpart.count(chr(8212))==0, f'{slug}: em-dash in body'
    assert s.count('<main')==1 and s.count('</main>')==1, f'{slug}: main tag issue'
    nfaq=mainpart.count('class="faq-item"')
    assert nfaq==len(faqs), f'{slug}: faq count mismatch {nfaq} vs {len(faqs)}'
    # ---- offer box (2026-11-27): NEW articles only; every slug that existed on 2026-11-27 is listed in
    # ops/offer_box_existing.txt and builds exactly as before.
    try:
        import offer_box; s=offer_box.apply(s, meta)
    except Exception as _oe:
        print('offer box skipped for %s: %s'%(slug,_oe))
    _probs=[]
    try:
        import fix_articles; s=fix_articles.process(s)[0]; _probs=fix_articles.validate_article(s)
    except Exception as _e:
        print('post-process skipped:', _e); _probs=[]
    if _probs:
        raise AssertionError("%s failed QA: %s" % (slug, "; ".join(_probs)))
    return s

def main():
    if not os.path.exists(TEMPLATE):
        print('ERROR: template missing', TEMPLATE); return 1
    tpl=open(TEMPLATE,encoding='utf-8').read()
    # Heal byline dates + client-count claim across ALL existing NewsArticle pages (self-healing backfill)
    for _hf in glob.glob(os.path.join(ROOT,'blog','*','index.html')):
        try: _h=open(_hf,encoding='utf-8').read()
        except: continue
        if '"NewsArticle"' not in _h: continue
        _m=re.search(r'"datePublished"\s*:\s*"([^"]+)"',_h)
        if not _m: continue
        _nh=fix_chrome(_h,_m.group(1))
        if _nh!=_h:
            open(_hf,'w',encoding='utf-8').write(_nh); print('healed byline:',_hf)
    metas=[]; changed_slugs=[]   # slugs whose HTML actually differs after this run (IndexNow only for these)
    for f in sorted(glob.glob(os.path.join(CONTENT_DIR,'*.json'))):
        meta=json.load(open(f,encoding='utf-8'))
        out=os.path.join(ROOT,'blog',meta['slug'],'index.html')
        _st=PT.resolve(out)   # now for a new article, the stored stamp on a rebuild, None for pages built before 2026-11-14
        if _st: meta['_pub']=_st; meta['date']=PT.date(_st)
        meta['_tpl2']=bool(_st) and NT.wants(out)   # template 2 only for articles first built with it
        meta['_upd']=NT.update_stamps(meta, out) if meta['_tpl2'] else []   # Updated and Correction notes (template 2 only)
        if (not os.path.exists(out)) or (os.path.getmtime(f) > os.path.getmtime(out)):
            try:
                _html=build_article(meta,tpl)
                _html=V2.apply_if_new(meta['slug'],_html,meta)   # existing articles are never changed
            except Exception as _qe:
                print('QA BLOCK %s: %s'%(meta.get('slug','?'), _qe)); continue
            os.makedirs(os.path.dirname(out),exist_ok=True)
            _prev=open(out,encoding='utf-8').read() if os.path.exists(out) else None
            open(out,'w',encoding='utf-8').write(_html)
            print('built blog/%s/index.html'%meta['slug'])
            if _html!=_prev: changed_slugs.append(meta['slug'])
        metas.append(meta)
    if not metas:
        print('no content files'); return 0
    # ---- posts-index.json ----
    pj=os.path.join(ROOT,'blog','posts-index.json')
    d=json.load(open(pj,encoding='utf-8')); posts=d if isinstance(d,list) else d['posts']
    have={p.get('slug') for p in posts}
    for meta in sorted(metas,key=_sk, reverse=True):
        if meta['slug'] in have: continue
        kw=meta.get('keywords','')
        posts.insert(0,{"number":0,"filename":f"000-{meta['slug']}.txt","title":meta['title'],"meta_description":meta['desc'],"url_slug":f"/blog/{meta['slug']}","primary_keyword":kw.split(',')[0].strip(),"secondary_keywords":", ".join(k.strip() for k in kw.split(',')[1:]),"category":"Industry News","word_count_target":meta.get('word_count',900),"schema_type":"NewsArticle","author":"Zeeshan Waheed","date":meta['date'],"slug":meta['slug'],"word_count":meta.get('word_count',900),"read_time":meta.get('read_time',6),"has_faq":True,"category_normalized":"industry-news",**({"thumb":meta['_imgs']['cover_webp']} if (meta.get('_imgs') or {}).get('cover_webp') else {})})
    json.dump(posts if isinstance(d,list) else {**d,'posts':posts}, open(pj,'w',encoding='utf-8'), indent=2, ensure_ascii=False)
    # ---- sitemap.xml ----
    sm=open(os.path.join(ROOT,'sitemap.xml')).read()
    add=''
    for meta in metas:
        u=f'https://imisofts.com/blog/{meta["slug"]}/'
        if u not in sm: add+=f'<url>\n<loc>{u}</loc>\n<lastmod>{_lastmod(meta)}</lastmod>\n<changefreq>monthly</changefreq>\n<priority>0.7</priority>\n</url>\n'
    if add: sm=sm.replace('</urlset>',add+'</urlset>'); open(os.path.join(ROOT,'sitemap.xml'),'w').write(sm)
    try: NT.sitemap_lastmods(ROOT, metas)   # 2026-11-14: a story with an Updated note carries that time as lastmod
    except Exception as _se: print('sitemap lastmod for updates skipped (%s)' % _se)
    # ---- news-sitemap.xml: merge existing fresh entries + new specs, keep only <48h of newest ----
    def dt(m):
        if m.get('_pub'): return PT.naive(m['_pub'])   # the real publish moment, in site time
        return datetime.datetime.fromisoformat(m['date']+'T'+m.get('time','09:00')+':00')
    entries={}  # loc -> (datetime, title)
    nsp=os.path.join(ROOT,'news-sitemap.xml')
    if os.path.exists(nsp):
        old_ns=open(nsp).read()
        for blk in re.findall(r'<url>.*?</url>', old_ns, re.S):
            loc=re.search(r'<loc>(.*?)</loc>',blk); pd=re.search(r'<news:publication_date>(.*?)</news:publication_date>',blk); ti=re.search(r'<news:title>(.*?)</news:title>',blk)
            if loc and pd:
                try: d=datetime.datetime.fromisoformat(pd.group(1).replace('Z','+00:00')).replace(tzinfo=None)
                except: continue
                entries[loc.group(1)]=(d, ti.group(1) if ti else '')
    for m in metas:
        u=f'https://imisofts.com/blog/{m["slug"]}/'
        entries[u]=(dt(m), esc(m['title']))
    newest=max(d for d,_ in entries.values()) if entries else datetime.datetime.now()
    fresh={u:(d,t) for u,(d,t) in entries.items() if (newest-d).total_seconds()<=48*3600}
    nsurls=''
    for u,(d,t) in sorted(fresh.items(), key=lambda kv: kv[1][0], reverse=True):
        nsurls+=f'<url>\n<loc>{u}</loc>\n<news:news><news:publication><news:name>imisofts</news:name><news:language>en</news:language></news:publication>\n<news:publication_date>{d.isoformat()}+04:00</news:publication_date>\n<news:title>{t}</news:title></news:news>\n</url>\n'
    open(nsp,'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'+nsurls+'</urlset>\n')
    fresh_count=len(fresh)
    # ---- feed.xml ----
    f=open(os.path.join(ROOT,'feed.xml')).read(); m0=re.search(r'<item>.*?</item>',f,re.S)
    if m0:
        items=''
        for meta in sorted(metas,key=_sk, reverse=True):
            u=f'https://imisofts.com/blog/{meta["slug"]}/'
            if u in f: continue
            items+=f'<item>\n<title>{esc(meta["title"])}</title>\n<link>{u}</link>\n<guid isPermaLink="true">{u}</guid>\n<pubDate>{_pubdate(meta)}</pubDate>\n<description>{esc(meta["desc"])}</description>\n</item>\n'
        if items:
            f=f.replace(m0.group(0),items+m0.group(0),1)
            _nm=sorted(metas,key=_sk, reverse=True)[0]
            f=_bump_channel(f, _pubdate(_nm))
            open(os.path.join(ROOT,'feed.xml'),'w').write(f)
    # ---- blog/index.html cards ----
    subprocess.run([sys.executable, os.path.join(ROOT,'ops','sync_blog_index.py')], check=False)
    print('indexes updated; news-sitemap has %d fresh url(s)'%fresh_count)
    # ---- newsdesk section (2026-11-14): /newsdesk/, beat pages, editorial pages, news-only feed.
    # Inside try/except on purpose: a problem there must never block an article from publishing.
    try:
        import build_newsdesk
        build_newsdesk.main()
    except Exception as e:
        print('newsdesk: skipped (%s)' % e)
    # ---- IndexNow auto-submit (best-effort; pings Bing -> ChatGPT retrieval) ----
    # 2026-09-26: only pages whose HTML changed in this run. Re-submitting all spec URLs every
    # day is what IndexNow asks publishers not to do, and it dilutes the signal for the new ones.
    if changed_slugs:
        inurls=[f'https://imisofts.com/blog/{s}/' for s in changed_slugs]+['https://imisofts.com/','https://imisofts.com/blog/']
        submit_indexnow(inurls)
    else:
        print('indexnow: nothing changed, no submission')
    return 0

if __name__=='__main__':
    sys.exit(main())
