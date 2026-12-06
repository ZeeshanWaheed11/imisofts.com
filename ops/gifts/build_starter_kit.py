#!/usr/bin/env python3
"""Build the imisofts AI gift PDF assets/guides/ai-operator-starter-kit.pdf (6 Dec 2026). HTML -> headless Chrome PDF.
Edit WORKFLOWS / PROMPTS, run, then copy the PDF from /home/claude/kit/ to assets/guides/."""
import html, os, subprocess

FONT = '/home/claude/kit/node_modules/@fontsource/inter/files/inter-latin-%d-normal.woff2'
e = html.escape

WORKFLOWS = [
    ("Inbox", "Draft replies to the emails you answer every week",
     "Most small teams answer the same ten questions again and again: prices, hours, booking, status. Let AI write the first draft and keep the send button for a person.",
     ["Gmail or Outlook", "ChatGPT, Claude or Gemini"],
     ["List your ten most common customer questions and paste your best past answer under each.",
      "Save that list as one document. It is your source of truth.",
      "When one of those emails arrives, paste it and the document into the AI tool and ask for a reply in your tone.",
      "Read it, fix anything wrong, then send it yourself.",
      "Each Friday, add any new question and answer to the document."],
     "Never let AI send customer emails on its own until you have checked a few weeks of drafts."),
    ("Leads", "Send every new lead to one list, with an instant reply",
     "Leads from a website form, an ad and a phone call often end up in three places. One automation puts them in one list and answers the person within a minute.",
     ["Your website form", "Zapier, Make or n8n", "Google Sheets or a free CRM such as HubSpot"],
     ["Pick the one place every lead should land: a sheet or your CRM.",
      "In Zapier, Make or n8n, start a flow when your form is submitted.",
      "Add a step that writes name, email, source and date to that list.",
      "Add a step that sends the person a short thank-you email with your booking link.",
      "Test it with your own email before you turn it on."],
     "Speed matters most here: a reply within minutes beats a perfect reply tomorrow."),
    ("Meetings", "Turn every call into notes and a follow-up email",
     "Meeting tools can now record, transcribe and summarise. The value is in what happens next: the follow-up that usually never gets written.",
     ["Built-in summaries in Zoom, Google Meet or Microsoft Teams, or a notetaker such as Otter.ai or Fireflies.ai", "ChatGPT, Claude or Gemini"],
     ["Turn on the meeting summary in the tool you already use. Tell everyone on the call that it is recording.",
      "After the call, copy the summary into your AI tool.",
      "Ask: \"Write a short follow-up email with the decisions, the next steps, who owns each one and the dates.\"",
      "Check names and dates, then send it the same day.",
      "Keep the summaries in one folder so you can search them later."],
     "Check local rules on recording calls and always tell people when a call is recorded."),
    ("Support", "Answer common questions on your website, from your own documents",
     "A website assistant is only as good as what it reads. Feed it your real FAQ, policies and price list, and make it hand over to a person when it is unsure.",
     ["A website chat tool with an AI option", "Your FAQ, policies and service pages"],
     ["Write or update a plain FAQ page. This is what the assistant will read.",
      "In your chat tool, turn on the AI assistant and point it only at your own pages and documents.",
      "Set a hand-over rule: anything about refunds, complaints or custom quotes goes to a person.",
      "Ask it twenty real customer questions and fix the FAQ wherever an answer is wrong.",
      "Read a sample of its chats every week."],
     "If the assistant gets something wrong, fix the source document, not just the answer."),
    ("Sales", "Write first drafts of quotes and proposals from your call notes",
     "Proposals take hours because they start from a blank page. A good template plus your call notes gets you to a solid first draft fast.",
     ["Google Docs or Word", "ChatGPT, Claude or Gemini"],
     ["Pick your best past proposal and turn it into a template with clear sections.",
      "After a sales call, paste the template and your notes into the AI tool.",
      "Ask it to fill each section using only facts from the notes, and to list anything missing.",
      "Add prices and terms yourself. Never let AI invent a price.",
      "Read it out loud once before it goes out."],
     "Keep a list of the questions the AI flagged as missing. It shows what to ask on the next call."),
    ("Marketing", "Turn one article or video into a week of posts",
     "Writing something good once and reusing it well is how small teams stay visible without a content team.",
     ["ChatGPT, Claude or Gemini", "A scheduler such as Buffer or the scheduling built into LinkedIn and Meta"],
     ["Pick one piece you already published: a blog post, a video, a client result.",
      "Ask the AI tool for five short posts from it, each with one idea and one question for readers.",
      "Edit each post so it sounds like you. Cut anything you would not say out loud.",
      "Schedule them across the week.",
      "Note which post got replies and write more like it."],
     "Only share client results you have permission to share."),
    ("Admin", "Collect receipts and invoices into one sheet",
     "Month-end goes faster when every receipt is already in a sheet with the date, supplier and amount.",
     ["A shared email address or folder for receipts", "Zapier, Make or n8n", "Google Sheets or Excel"],
     ["Create one inbox or folder where every receipt and invoice goes.",
      "Build a flow that starts when a new email or file arrives there.",
      "Add an AI step that reads the document and returns date, supplier, amount, currency and tax.",
      "Write those fields as a new row in your sheet, with a link to the original.",
      "Each week, check the rows against the originals before your accountant sees them."],
     "Keep the originals. The sheet is a helper, not your record."),
    ("Reputation", "Ask for reviews at the right moment and reply to every one",
     "Most happy customers never leave a review because nobody asked. Most reviews never get a reply because it feels like a chore.",
     ["Your CRM, booking tool or a sheet of finished jobs", "Your Google Business Profile", "ChatGPT, Claude or Gemini"],
     ["Decide the moment to ask: the day a job is finished or an order arrives.",
      "Write one short, honest review request with your review link.",
      "Send it automatically when a job is marked finished in your CRM or booking tool.",
      "For each new review, ask the AI tool for a short, specific reply, then edit and post it yourself.",
      "Read the reviews monthly for patterns: they are free customer research."],
     "Never offer anything in return for a review, and never write reviews yourself."),
    ("Reporting", "Get a plain weekly summary of your numbers",
     "Owners often look at numbers only when something goes wrong. A short weekly summary keeps you ahead.",
     ["Google Sheets or Excel", "ChatGPT, Claude or Gemini"],
     ["Pick five numbers that matter: for example leads, sales, cash in, open jobs, website visits.",
      "Keep them in one sheet, one row per week.",
      "Each Monday, paste the last eight weeks into your AI tool.",
      "Ask: \"What changed, what is unusual, and what three questions should I ask my team?\"",
      "Share the answer with your team and act on one point."],
     "AI is good at spotting changes. You decide what they mean."),
    ("Security", "Lock down the accounts your AI tools can reach",
     "Every automation connects to your email, files or CRM. That is useful, and it is also a new door into your business.",
     ["Your Google Workspace or Microsoft 365 admin", "A password manager"],
     ["Turn on two-step sign-in for every account, starting with email.",
      "List every AI tool and automation that is connected to your accounts, and remove the ones you no longer use.",
      "Give each tool the least access it needs: read only where possible.",
      "Never paste passwords, card numbers or private customer data into a chat tool.",
      "Review the list every three months."],
     "Our free checklist for Microsoft 365 and Google Workspace walks through the settings that matter most."),
]

PROMPTS = [
    ("Reply draft", "Here is a customer email and our answers document. Write a reply in a friendly, direct tone, under 120 words. Use only facts from the document. If the answer is not in the document, say what is missing."),
    ("Meeting follow-up", "Here are my notes from a call. Write a follow-up email listing the decisions, the next steps, who owns each one and the dates. Keep it under 150 words."),
    ("Proposal check", "Here is our proposal template and my call notes. Fill each section using only the notes. Then list every question I still need to ask the client."),
    ("Weekly numbers", "Here are our numbers for the last eight weeks. Tell me what changed, what looks unusual, and three questions I should ask my team. Do not guess causes you cannot see in the data."),
    ("Review reply", "Write a short, specific reply to this customer review. Thank them by name, mention the detail they praised, and keep it under 60 words. No emojis."),
]


def mark(size=28):
    return ('<svg width="%d" height="%d" viewBox="28 80 172 112" aria-hidden="true"><circle cx="48" cy="170" r="18" fill="#F45407"/>'
            '<path d="M84,84 L136,84 L118,188 L66,188 Z" fill="#F45407"/><path d="M146,84 L198,84 L180,188 L128,188 Z" fill="#F45407"/></svg>') % (size * 1.55, size)


def wf_html(n, w):
    area, title, why, tools, steps, tip = w
    return ('<section class="wf"><div class="wf-head"><span class="num">%02d</span><span class="area">%s</span></div>'
            '<h2>%s</h2><p class="why">%s</p>'
            '<p class="tools"><b>You need:</b> %s</p>'
            '<ol>%s</ol><p class="tip"><b>Tip:</b> %s</p></section>'
            % (n, e(area), e(title), e(why), e('; '.join(tools)), ''.join('<li>%s</li>' % e(s) for s in steps), e(tip)))


def page(inner, n):
    return ('<div class="page"><div class="body">%s</div><div class="foot"><span>AI Operator Starter Kit</span>'
            '<span>imisofts.com</span><span>%d</span></div></div>' % (inner, n))


fonts = ''.join("@font-face{font-family:Inter;font-weight:%d;src:url('file://%s') format('woff2')}" % (w, FONT % w) for w in (400, 500, 600, 700, 800))
css = fonts + '''
@page{size:Letter;margin:0}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,sans-serif;color:#0F172A;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.page{width:8.5in;height:11in;position:relative;page-break-after:always;overflow:hidden}
.body{padding:0.75in 0.8in 0.6in}
.foot{position:absolute;left:0.8in;right:0.8in;bottom:0.42in;display:flex;justify-content:space-between;font-size:8.5pt;color:#64748B;border-top:1px solid #E2E8F0;padding-top:8px}
.cover{background:#FCFCFA;height:11in;padding:1in 0.9in;position:relative}
.cover .brand{display:flex;align-items:center;gap:10px;font-weight:700;font-size:15pt}
.cover .kick{margin:1.6in 0 0;font-size:11pt;font-weight:700;color:#C2410C;letter-spacing:.04em}
.cover h1{font-size:44pt;line-height:1.05;font-weight:800;letter-spacing:-.02em;margin:10px 0 18px}
.cover .sub{font-size:15pt;line-height:1.5;color:#334155;max-width:5.6in;margin:0}
.cover .bar{position:absolute;left:0.9in;right:0.9in;bottom:1in;border-top:3px solid #F45407;padding-top:14px;font-size:10.5pt;color:#475569;line-height:1.6}
h1.p{font-size:24pt;font-weight:800;letter-spacing:-.01em;margin:0 0 10px}
p,li{font-size:10.5pt;line-height:1.6;color:#334155}
.lead{font-size:12pt;color:#334155}
.rules li{margin:0 0 8px}
.box{border:1px solid #E2E8F0;border-left:5px solid #F45407;border-radius:10px;padding:14px 18px;margin:16px 0;background:#FFF7ED}
.wf{border-top:1px solid #E2E8F0;padding:22px 0 6px}
.wf:first-child{border-top:0;padding-top:0}
.wf-head{display:flex;align-items:center;gap:10px}
.num{font-size:10pt;font-weight:800;color:#fff;background:#F45407;border-radius:6px;padding:2px 7px}
.area{font-size:9.5pt;font-weight:700;color:#C2410C;letter-spacing:.05em;text-transform:uppercase}
.wf h2{font-size:17pt;line-height:1.25;margin:10px 0 6px;font-weight:700}
.why{margin:0 0 8px;font-size:11.5pt}
.tools{margin:0 0 6px;font-size:11pt}
.wf ol{margin:4px 0 6px;padding-left:20px}
.wf ol li{margin:0 0 5px;font-size:11pt;line-height:1.5}
.tip{font-size:10.5pt;color:#475569;margin:0 0 10px}
.prompt{border:1px solid #E2E8F0;border-radius:10px;padding:10px 16px;margin:0 0 9px}
.prompt b{display:block;font-size:10pt;color:#C2410C;margin-bottom:4px}
.prompt p{margin:0;font-size:10.5pt}
.cta{background:#0F172A;color:#F8FAFC;border-radius:14px;padding:22px 26px;margin-top:16px}
.cta h2{color:#fff;font-size:18pt;margin:0 0 8px}
.cta p{color:#CBD5E1;margin:0 0 8px}
.cta a{color:#FDBA74;font-weight:600;text-decoration:none}
a{color:#C2410C}
'''

pages = []
pages.append('<div class="page"><div class="cover"><div class="brand">%s<span>imisofts</span></div>'
             '<p class="kick">FREE GUIDE FROM THE IMISOFTS AI NEWSLETTER</p>'
             '<h1>AI Operator<br>Starter Kit</h1>'
             '<p class="sub">Ten AI workflows a small business can set up this week, with the tools to use and the steps to follow.</p>'
             '<div class="bar">By Zeeshan Waheed, Founder and CEO, imisofts<br>Edition 1, December 2026</div></div></div>' % mark(30))
intro = ('<h1 class="p">How to use this kit</h1>'
         '<p class="lead">You do not need a big budget or a developer to get real value from AI. You need one clear job, the tools you already pay for, and a person who checks the work.</p>'
         '<p>Each workflow in this kit has the same shape: why it is worth doing, what you need, five steps and one tip. Pick the one that would save you the most time this month, set it up, and run it for two weeks before you add the next.</p>'
         '<div class="box"><p style="margin:0"><b>The one rule:</b> AI writes the first draft. A person checks it before it reaches a customer, a supplier or your books.</p></div>'
         '<h2 style="font-size:15pt;margin:22px 0 8px">Before you start</h2>'
         '<ol class="rules">'
         '<li><b>Start with one workflow.</b> Ten half-built automations help nobody.</li>'
         '<li><b>Use business plans for business data.</b> Check what each AI tool does with what you paste in, and turn off training on your data where the tool allows it.</li>'
         '<li><b>Keep private data out.</b> No passwords, card numbers or sensitive customer records in chat tools.</li>'
         '<li><b>Write it down.</b> One page per workflow: what it does, who owns it, how to switch it off.</li>'
         '<li><b>Measure it.</b> Note how long the job took before and after. Keep what saves time, drop what does not.</li>'
         '</ol>'
         '<h2 style="font-size:15pt;margin:22px 0 8px">The ten workflows</h2>'
         '<ol>%s</ol>') % ''.join('<li>%s</li>' % e(w[1]) for w in WORKFLOWS)
pages.append(page(intro, 2))
n = 3
for i in range(0, len(WORKFLOWS), 2):
    pages.append(page(wf_html(i + 1, WORKFLOWS[i]) + (wf_html(i + 2, WORKFLOWS[i + 1]) if i + 1 < len(WORKFLOWS) else ''), n)); n += 1
prompts = ('<h1 class="p">Five prompts to copy</h1><p class="lead">Paste these into ChatGPT, Claude or Gemini and add your own text where it says so.</p>'
           + ''.join('<div class="prompt"><b>%s</b><p>%s</p></div>' % (e(t), e(p)) for t, p in PROMPTS)
           + '<div class="cta"><h2>Want it built for you?</h2>'
           '<p>imisofts builds custom AI agents and automations for small and mid-size businesses, and runs security risk assessments.</p>'
           '<p><a href="https://imisofts.com/ai-automation?utm_source=starter-kit&amp;utm_medium=pdf&amp;utm_campaign=gift">imisofts.com/ai-automation</a></p>'
           '<p style="margin:0">Free checklist: <a href="https://imisofts.com/blog/microsoft-365-google-workspace-security-checklist/?utm_source=starter-kit&amp;utm_medium=pdf&amp;utm_campaign=gift">Microsoft 365 and Google Workspace security</a></p></div>'
           '<p style="margin-top:14px">Two short emails a week from imisofts AI keep you current on the AI and security news that matters to your business. Hit reply on any edition and tell me what you set up.</p>'
           '<p style="margin:0">Zeeshan</p>')
pages.append(page(prompts, n))

doc = '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>AI Operator Starter Kit | imisofts</title><style>%s</style></head><body>%s</body></html>' % (css, ''.join(pages))
for d in (chr(0x2012), chr(0x2013), chr(0x2014), chr(0x2015)):
    assert d not in doc, 'dash found'
open('/home/claude/kit/kit.html', 'w').write(doc)
out = '/home/claude/kit/ai-operator-starter-kit.pdf'
subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer',
                '--print-to-pdf=' + out, 'file:///home/claude/kit/kit.html'], check=True, capture_output=True)
print(out, os.path.getsize(out))
