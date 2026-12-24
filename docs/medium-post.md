# I Asked Muse to Build a Webtoon Newsletter Automation. Here's the Working Result.

*It researches rising webtoons, analyzes reader reviews, drafts the issue, and publishes it to a website — with a human making the final call.*

This story was written with the assistance of Muse.

Not a Medium member? This story is free to read here: https://medium.nkcroft.com/i-didnt-just-find-another-chatbot-i-found-an-ai-i-can-actually-delegate-to-1468d4ab402f

Most AI demos end at a chat window. I wanted to see what happens when you delegate something with moving parts: a daily newsletter that researches which webtoons are rising, analyzes what readers are saying about them, and turns that into a briefing worth reading.

So I asked Muse — Meta's personal AI agent, which I named 쪼꼬미 ("tiny one") — to design the process, write the program, test it, put it on GitHub, and publish the result as a website. This post is about what it actually built.

**See the result:** https://naturalkei.github.io/webtoon-newsletter-automation/
**Read the code:** https://github.com/naturalkei/webtoon-newsletter-automation

## What the automation produces

Every morning, the system prepares a draft issue of *Rising Webtoons Daily*. For each of the top five rising titles, it answers the five questions a good recommendation should answer:

1. **What's the hook?** A one-line premise and a story angle written from the data.
2. **Why is it rising?** Rank movement plus growth in views, likes, and comments — for example, "up 8 places, comments up 107%."
3. **What are readers saying?** Sentiment, recurring themes, and keywords extracted from Korean and English reviews.
4. **Who should read it?** A reader match based on genre and the themes reviewers praise most.
5. **What should readers watch out for?** Caution flags for small review samples, negative clusters, and polarized reactions — so chart movement doesn't automatically become hype.

The same pipeline renders the issue three ways: a Markdown newsletter, an HTML email draft, and the public website above. The website rebuilds and redeploys itself through GitHub Pages on every code push and once a day on schedule.

[workflow.gif]
*Animated illustration created with Muse, recreating the automation workflow. It is not a screen recording and does not show live platform data.*

## How it works

1. **Collect** — authorized CSV/JSON exports or an official/licensed feed through a small adapter interface.
2. **Normalize** — clean titles and metrics (it understands `1.2m`, `130만`, and `1,300,000`), remove duplicates.
3. **Score the trend** — rank movement combined with engagement growth, so a title climbing fast with surging comments outranks a static #1.
4. **Analyze reviews** — a transparent Korean/English lexicon scores sentiment and surfaces themes like "emotional payoff," "binge-worthy pacing," or "pacing concerns."
5. **Rank editorially** — trend score blended with reader response, plus a drafted story angle per title.
6. **Render** — newsletter Markdown/HTML and the GitHub Pages site from the same ranked data.
7. **Stop for human review** — nothing is emailed or published as "today's issue" without a person approving it. The daily GitHub Actions workflow uploads the draft as an artifact for review; it does not send email on its own.

## The honest constraints

Two guardrails shaped the build, and I think they're the most interesting part:

**No fake live data.** The demo runs on clearly fictional sample titles and reviews, labeled as such on the website, in the sample issue, and in the code. The prototype does not claim live Naver or Kakao rankings, and it contains no platform scraper. Production use means plugging in an official API, a licensed feed, or your own exports — the adapter interface is where that goes.

**Automation gathers; a human decides.** Review analysis is a lexicon baseline, not advanced Korean NLP, and the system says so. It flags its own weak spots — small samples, polarized response — instead of smoothing them over. Sending email stays off until the data source, template, and approval process are ready.

## What Muse actually did

Muse planned the editorial process and storytelling structure, wrote the standard-library-only Python pipeline, created the sample data, wrote and ran the tests (5 passing), generated the sample issue, set up the daily workflow, built the website and its automatic GitHub Pages deployment, and drafted this post. When GitHub's connected app couldn't create the repository or push every file type, it switched to a branch-and-pull-request flow so I only had to approve once.

That's the difference I keep coming back to. A chatbot would have described this newsletter. An agent built it, tested it, shipped it to a public repo and a live site, and left the final editorial decision to me.

## Try it or adapt it

Clone the repository, run the sample pipeline, and you'll get the same issue the website shows. Swap the sample CSV/JSON for your own authorized data — webtoons, books, music, products — and the scoring, review analysis, and rendering carry over. The process and storytelling notes are in the repo's docs.

If you'd like to try Muse, you can join here: https://muse.ai/join
My invite code is E50W10.
