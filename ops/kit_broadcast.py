#!/usr/bin/env python3
"""imisofts AI newsletter: put a built issue into Kit as a DRAFT broadcast. It cannot send.

Added 2026-12-06. Reads issue.json and issue.html written by ops/newsletter_issue.py and calls the
Kit API v4 (https://developers.kit.com/api-reference/broadcasts/create-a-broadcast).

Safety, on purpose:
  * It never sets send_at and always sets public to false, so Kit stores a draft. Sending or
    scheduling is done by a person inside Kit. There is no flag in this file that sends.
  * One draft per issue. The draft is found again by its description ("issue-2026-12-15") and
    updated in place, so a rebuild never leaves two drafts.
  * If that issue is already scheduled, sending or sent in Kit, it is left alone.
  * The key comes from the KIT_API_KEY environment variable (a GitHub secret). It is never printed.
    With no key the script says so and exits 0, so the workflow still passes.

Run:  KIT_API_KEY=... python3 ops/kit_broadcast.py newsletter-issue
      python3 ops/kit_broadcast.py newsletter-issue --dry-run     (prints what it would send, no call)
      KIT_API_KEY=... python3 ops/kit_broadcast.py --sent-check   (archive: copy built editions Kit reports
                                                                    as completed into content/newsletter/sent/)
"""
import argparse, json, os, re, sys, urllib.error, urllib.request

API = os.environ.get('KIT_API_BASE', 'https://api.kit.com/v4')


def call(method, path, key, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode('utf-8') if body is not None else None,
                                 headers={'X-Kit-Api-Key': key, 'Content-Type': 'application/json', 'Accept': 'application/json',
                                          'User-Agent': 'imisofts-newsletter/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode('utf-8') or '{}')
        except ValueError:
            detail = {}
        return e.code, detail


def find_existing(key, campaign):
    """The broadcast whose description is this issue's id, whatever its status. Looks at the newest 300."""
    after, seen = None, 0
    while seen < 300:
        q = '/broadcasts?slim=true&per_page=100' + ('&after=%s' % after if after else '')
        status, data = call('GET', q, key)
        if status != 200:
            raise SystemExit('Kit list broadcasts failed: HTTP %s %s' % (status, data.get('errors')))
        rows = data.get('broadcasts') or []
        for b in rows:
            if (b.get('description') or '').strip() == campaign:
                return b
        seen += len(rows)
        page = data.get('pagination') or {}
        if not rows or not page.get('has_next_page'):
            break
        after = page.get('end_cursor')
    return None


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sent_check(key):
    """For each edition Kit reports as completed, copy content/newsletter/built/<date>.json to sent/.
    Read only on Kit's side. Returns the dates newly marked sent."""
    built = os.path.join(ROOT, 'content', 'newsletter', 'built')
    sent = os.path.join(ROOT, 'content', 'newsletter', 'sent')
    waiting = {f[:-5] for f in os.listdir(built) if f.endswith('.json')} if os.path.isdir(built) else set()
    waiting -= {f[:-5] for f in os.listdir(sent) if f.endswith('.json')} if os.path.isdir(sent) else set()
    if not waiting:
        return []
    marked, after, seen = [], None, 0
    while seen < 300:
        status, data = call('GET', '/broadcasts?per_page=100' + ('&after=%s' % after if after else ''), key)
        if status != 200:
            raise SystemExit('Kit list broadcasts failed: HTTP %s %s' % (status, data.get('errors')))
        rows = data.get('broadcasts') or []
        for b in rows:
            m = re.fullmatch(r'issue-(\d{4}-\d{2}-\d{2})', (b.get('description') or '').strip())
            if m and m.group(1) in waiting and b.get('status') == 'completed':
                os.makedirs(sent, exist_ok=True)
                i = json.load(open(os.path.join(built, m.group(1) + '.json'), encoding='utf-8'))
                i['sent_at'] = b.get('send_at') or b.get('published_at')
                json.dump(i, open(os.path.join(sent, m.group(1) + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                marked.append(m.group(1)); waiting.discard(m.group(1))
        seen += len(rows)
        page = data.get('pagination') or {}
        if not rows or not page.get('has_next_page') or not waiting:
            break
        after = page.get('end_cursor')
    return marked


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('issue_dir', nargs='?')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--sent-check', action='store_true')
    a = ap.parse_args(argv)
    if a.sent_check:
        key = (os.environ.get('KIT_API_KEY') or '').strip()
        if not key:
            print('KIT_API_KEY is not set: sent editions are not checked'); return 0
        marked = sent_check(key)
        print('editions marked sent: %s' % (', '.join(marked) or 'none'))
        return 0
    if not a.issue_dir:
        ap.error('issue_dir is required')
    issue = json.load(open(os.path.join(a.issue_dir, 'issue.json'), encoding='utf-8'))
    content = open(os.path.join(a.issue_dir, 'issue.html'), encoding='utf-8').read()
    if '{{ unsubscribe_url }}' not in content:
        raise SystemExit('the issue has no unsubscribe link: refusing to create the draft')
    body = {'subject': issue['subject'], 'preview_text': issue['preview'], 'description': issue['campaign'],
            'content': content, 'public': False, 'send_at': None}
    assert body['public'] is False and body['send_at'] is None      # a draft, always
    if a.dry_run:
        print('dry run: would save a Kit draft "%s" (%s), %d characters of HTML' % (body['subject'], body['description'], len(content)))
        return 0
    key = (os.environ.get('KIT_API_KEY') or '').strip()
    if not key:
        print('KIT_API_KEY is not set: the issue was built, no Kit draft was created')
        return 0
    old = find_existing(key, issue['campaign'])
    if old and (old.get('status') or 'draft') != 'draft':
        print('Kit already holds this issue with status "%s" (broadcast %s): left alone' % (old.get('status'), old.get('id')))
        return 0
    if old:
        status, data = call('PUT', '/broadcasts/%s' % old['id'], key, body)
        verb = 'updated'
    else:
        status, data = call('POST', '/broadcasts', key, body)
        verb = 'created'
    if status not in (200, 201):
        raise SystemExit('Kit draft not %s: HTTP %s %s' % (verb, status, data.get('errors')))
    b = data.get('broadcast') or {}
    if b.get('send_at') or (b.get('status') or 'draft') != 'draft':
        raise SystemExit('Kit returned a broadcast that is not a draft (status %s, send_at %s): check it in Kit now' % (b.get('status'), b.get('send_at')))
    print('Kit draft %s: broadcast %s, subject "%s". Nothing was sent.' % (verb, b.get('id'), b.get('subject')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
