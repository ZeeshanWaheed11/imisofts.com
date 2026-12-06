#!/usr/bin/env python3
"""Mark one imisofts AI edition as sent, by hand (added 2026-12-06).

Use it only after the edition really went out from Kit. Copies the issue.json that the newsletter
workflow built for that date (content/newsletter/built/<date>.json, or a path you give, such as
the issue.json from the run's artifact) to content/newsletter/sent/<date>.json. Committing that
file publishes the edition's web page through .github/workflows/newsletter-archive.yml.
Once the KIT_API_KEY secret exists the Monday and Wednesday workflow does this by itself.

Run from the repo root:
  python3 ops/newsletter_mark_sent.py 2026-12-15
  python3 ops/newsletter_mark_sent.py 2026-12-15 --from /path/to/issue.json
"""
import argparse, datetime, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ap = argparse.ArgumentParser()
ap.add_argument('date')
ap.add_argument('--from', dest='src')
a = ap.parse_args()
datetime.date.fromisoformat(a.date)
src = a.src or os.path.join(ROOT, 'content', 'newsletter', 'built', a.date + '.json')
i = json.load(open(src, encoding='utf-8'))
if i.get('send_date') != a.date or not i.get('big_story'):
    sys.exit('that file is not the built edition of %s' % a.date)
i.setdefault('sent_at', a.date)
out = os.path.join(ROOT, 'content', 'newsletter', 'sent', a.date + '.json')
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(i, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('marked sent:', os.path.relpath(out, ROOT))
