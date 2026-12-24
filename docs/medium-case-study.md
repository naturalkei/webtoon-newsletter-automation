# Medium case study section (draft)

## A More Useful Test: Can Muse Build the Automation, Not Just Describe It?

Recommendations are easy. Workflows are the real test.

So I asked Muse to build a small automation I could actually inspect: a daily
newsletter that researches rising webtoons, analyzes reader reviews, and turns
the results into a readable briefing.

The result is a working Python prototype, built and tested with clearly
fictional sample data. It does not claim live Naver or Kakao rankings, and it
does not scrape platforms against their terms. That constraint is part of the
point: a useful agent should build the system while respecting where the data
is allowed to come from.

Here is the workflow:

1. **Collect** authorized CSV/JSON exports or an official/licensed feed.
2. **Normalize** titles, metrics, and reviews; remove duplicates.
3. **Score the trend** using rank movement plus growth in views, likes, and
   comments.
4. **Analyze reviews** in Korean and English for sentiment, recurring themes,
   keywords, and warning signs such as polarized response.
5. **Rank editorially** and draft a story angle for each title.
6. **Render the newsletter** in Markdown and HTML.
7. **Stop for human review** before anything is published or emailed.

Each recommendation answers five questions: What is the hook? Why is it rising?
What are readers saying? Who should read it? And what should readers watch out
for?

That last question matters. The prototype flags small review samples, negative
clusters, and polarized reactions instead of turning every chart movement into
hype. Automation gathers the signal; a person still decides what deserves a
reader’s attention.

The repository also includes tests, sample inputs, a generated sample issue,
and a GitHub Actions workflow that can prepare a fresh draft every morning and
upload it for review. It intentionally does not send email on its own. Sending
should begin only after the data source, template, and approval process are
ready.

This is the version of AI assistance I find most convincing: not a chatbot
pretending to know today’s chart, but an agent that can design the process,
write the code, test it with honest sample data, document the guardrails, and
leave the final editorial decision to a human.

Repository: https://github.com/naturalkei/webtoon-newsletter-automation

![Workflow illustration](../assets/workflow.svg)

*Illustration created with Muse, recreating the automation workflow.
It is not a screen recording and does not show live platform data.*
