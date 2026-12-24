# Process and storytelling

## The daily process

| Stage | What happens | Output |
|---|---|---|
| 1. Collect | Load authorized CSV/JSON exports or an official/licensed feed. Record source and timestamp. | Raw records |
| 2. Normalize | Clean titles/numbers, join reviews by stable ID, remove duplicates. | Comparable dataset |
| 3. Score trends | Combine current rank, rank movement, and views/likes/comments growth with diminishing returns. | Trend score + reasons |
| 4. Analyze reviews | Apply a Korean/English sentiment lexicon; extract keywords, themes, and caution flags. | Reader-signal summary |
| 5. Rank editorially | Weight trend most heavily, then sentiment and review volume. | Shortlist |
| 6. Draft story angles | Turn each signal into a reader-facing reason to care. | Newsletter draft |
| 7. Human review | Verify facts, links, dates, rights, tone, and whether the recommendation is fair. | Approved issue |
| 8. Publish/send | Publish or email only after approval, through a provider the owner controls. | Live issue |

The prototype automates stages 1–6 for file inputs. Stages 7–8 are deliberately
human-gated.

## Editorial story structure

Each item follows the same scannable pattern:

1. **Hook** — the surprising movement or reader reaction.
   “Up eight places in a day is not noise; something changed.”
2. **Why it is rising** — rank movement and engagement growth, stated plainly.
3. **What readers are saying** — sentiment, recurring themes, and representative
   keywords. Paraphrase; do not copy long reviews.
4. **Who should read it** — genre, mood, and the specific pleasure on offer.
5. **Watch-outs** — small samples, polarized response, pacing complaints, or a
   falling engagement signal.

That structure turns a chart into a decision aid: not just “what is popular,”
but “why now, for whom, and with what caveat.”

## Storytelling angles to rotate

- **The jump:** a title suddenly climbs; investigate the chapter, adaptation,
  creator note, or community moment behind it.
- **The slow burn:** small daily gains compound into durable word of mouth.
- **The reader split:** fans praise the art while others resist the pacing.
- **The comfort pick:** sentiment is warm even when raw rank is modest.
- **The comeback:** engagement recovers after a weak arc.
- **The hidden gem:** strong review themes, low visibility, clear audience fit.

Automation can surface these patterns. A human editor should confirm the cause
before asserting it.

## Human review checkpoint

Before sending, check:

- Is every metric traceable to an authorized source and timestamp?
- Are titles, creators, links, and dates correct?
- Are review claims based on enough samples, and are caveats visible?
- Are quotes short, attributed, and permitted? Prefer paraphrase.
- Does any recommendation depend on a single viral post or suspicious spike?
- Would the creators and readers described recognize this as fair?

## Data ethics, copyright, and terms guardrails

- Do not scrape platforms against their terms or bypass access controls.
- Use official APIs, licensed feeds, partner data, or your own exports.
- Do not reproduce episode art, long review text, or substantial summaries that
  substitute for reading the work. Link to the original.
- Label sample, estimated, or partial data clearly. Never invent live rankings.
- Store only the review text needed for analysis, respect deletion requests,
  and avoid profiling individual readers.
- Keep credentials in secret stores. A newsletter should never require sharing
  a personal password with an agent or committing an API key.

## How Muse can operate and extend it

Muse can act as the daily operator: check that fresh authorized inputs arrived,
run the pipeline, compare today with yesterday, flag anomalies, draft the issue,
prepare social copy, and bring the editor a short approval brief. It can also
extend the prototype with a provider adapter, richer Korean NLP, chart images,
A/B subject lines, or a feedback loop from opens/clicks—provided each new data
source is authorized and each external send remains approval-gated.
