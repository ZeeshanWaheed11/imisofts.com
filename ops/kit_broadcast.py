#!/usr/bin/env python3
"""imisofts AI newsletter: put a built edition into Kit and SCHEDULE it for its send time.

Added 2026-12-06 as draft only. Since 2026-12-07 it schedules (owner decision of 7 Dec 2026, 13:32 PKT:
"They should go automatically of course"). Reads issue.json and issue.html written by
ops/newsletter_issue.py and calls the Kit API v4
(https://developers.kit.com/api-reference/broadcasts/create-a-broadcast and update-a-broadcast).

How it behaves:
  * Each edition is scheduled for 7:00 a.m. US Eastern on its send date (Tuesday and Thursday). Kit
    sends it to all subscribers at that time. Scheduling needs public true and send_at (Kit docs).
  * One broadcast per edition. It is found again by its description ("issue-2026-12-15") and updated in
    place while it is a draft or scheduled, so the editor's later changes still go out. Once Kit has
    started sending (or the edition was sent or cancelled), it is left alone.
  * If the send time is less than 20 minutes away or already past, a new edition is saved as a DRAFT
    only, so a late rebuild never sends at the wrong time, and an edition already scheduled is left
    exactly as it is.
  * Kill switch: --draft-only (the workflow passes it when the repository variable NEWSLETTER_MODE is
    "draft"). Then nothing is scheduled.
  * The key comes from the KIT_API_KEY environment variable (a GitHub secret). It is never printed.
    With no key the script says so and exits 0, so the workflow still passes.

Run:  KIT_API_KEY=... python3 ops/kit_broadcast.py newsletter-issue
      python3 ops/kit_broadcast.py newsletter-issue --dry-run     (prints what it would do, no call)
      KIT_API_KEY=... python3 ops/kit_broadcast.py --sent-check   (archive: copy built editions Kit reports
                                                                    as completed into content/newsletter/sent/)
"""
import argparse, datetime, json, os, re, sys, urllib.error, urllib.request
from zoneinfo import ZoneInfo

API = os.environ.get('KIT_API_BASE', 'https://api.kit.com/v4')
SEND_HOUR_ET = 7                                   # 7:00 a.m. US Eastern on the send date
MIN_LEAD = datetime.timedelta(minutes=20)          # closer than this to the send time: draft only
EDITABLE = ('draft', 'scheduled')                  # Kit statuses we may still change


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


def send_time(send_date):
    """7:00 a.m. America/New_York on the send date, as an aware UTC datetime."""
    d = datetime.datetime.strptime(send_date, '%Y-%m-%d')
    return d.replace(hour=SEND_HOUR_ET, tzinfo=ZoneInfo('America/New_York')).astimezone(datetime.timezone.utc)


def iso(t):
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('issue_dir', nargs='?')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--draft-only', action='store_true', help='save a draft, never schedule (kill switch)')
    ap.add_argument('--sent-check', action='store_true')
    ap.add_argument('--now', help='ISO time to treat as now (tests only)')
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
        raise SystemExit('the edition has no unsubscribe link: refusing to save it in Kit')
    now = (datetime.datetime.fromisoformat(a.now.replace('Z', '+00:00')) if a.now
           else datetime.datetime.now(datetime.timezone.utc))
    when = send_time(issue['send_date'])
    schedule = not a.draft_only and when - now >= MIN_LEAD
    why_draft = ('draft-only mode' if a.draft_only else
                 'the send time %s UTC is less than 20 minutes away or past' % iso(when)) if not schedule else ''
    body = {'subject': issue['subject'], 'preview_text': issue['preview'], 'description': issue['campaign'],
            'content': content, 'public': schedule, 'published_at': iso(when),
            'send_at': iso(when) if schedule else None}
    action = 'schedule for %s UTC (7:00 a.m. US Eastern, %s)' % (iso(when), issue['send_date']) if schedule \
        else 'save as a draft only (%s)' % why_draft
    if a.dry_run:
        print('dry run: would %s the edition "%s" (%s), %d characters of HTML' % (action, body['subject'], body['description'], len(content)))
        return 0
    key = (os.environ.get('KIT_API_KEY') or '').strip()
    if not key:
        print('KIT_API_KEY is not set: the edition was built, nothing was saved in Kit')
        return 0
    old = find_existing(key, issue['campaign'])
    if old and (old.get('status') or 'draft') not in EDITABLE:
        print('Kit already holds this edition with status "%s" (broadcast %s): left alone' % (old.get('status'), old.get('id')))
        return 0
    if old and old.get('status') == 'scheduled' and not schedule and not a.draft_only:
        print('Kit edition %s is already scheduled and its send time is near or past: left as it is' % old.get('id'))
        return 0
    if old:
        status, data = call('PUT', '/broadcasts/%s' % old['id'], key, body)
        verb = 'updated'
    else:
        status, data = call('POST', '/broadcasts', key, body)
        verb = 'created'
    if status not in (200, 201):
        raise SystemExit('Kit broadcast not %s: HTTP %s %s' % (verb, status, data.get('errors')))
    b = data.get('broadcast') or {}
    if schedule and not b.get('send_at'):
        raise SystemExit('Kit %s broadcast %s but it has no send time: check it in Kit now' % (verb, b.get('id')))
    if not schedule and b.get('send_at'):
        raise SystemExit('Kit broadcast %s has a send time although a draft was asked for: check it in Kit now' % b.get('id'))
    if schedule:
        print('Kit broadcast %s %s and SCHEDULED for %s (7:00 a.m. US Eastern): subject "%s".' % (b.get('id'), verb, b.get('send_at'), b.get('subject')))
    else:
        print('Kit draft %s %s (%s): subject "%s". Nothing was scheduled.' % (b.get('id'), verb, why_draft, b.get('subject')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
