from __future__ import annotations

import html

from .models import ScoredWebtoon

DISCLOSURE = (
    "Data note: This issue was generated from the supplied dataset. "
    "The bundled demo uses clearly fictional sample titles and reviews, not live "
    "platform rankings. For production, use only official, licensed, or otherwise "
    "authorized data, and have a human editor review the draft before sending."
)


def _sentiment_label(score: float) -> str:
    if score >= 0.45:
        return "strongly positive"
    if score >= 0.15:
        return "mostly positive"
    if score <= -0.45:
        return "strongly negative"
    if score <= -0.15:
        return "mostly negative"
    return "mixed / neutral"


def render_markdown(items: list[ScoredWebtoon], date: str, title: str) -> str:
    lines = [
        f"# {title}",
        "",
        f"**Date:** {date}",
        "",
        "Today’s rising webtoons, why they are moving, and what readers are actually saying.",
        "",
        f"> {DISCLOSURE}",
        "",
    ]
    for index, scored in enumerate(items, start=1):
        item, review = scored.webtoon, scored.review
        heading = f"## {index}. {item.title}"
        if item.url:
            heading = f"## {index}. [{item.title}]({item.url})"
        lines += [
            heading,
            "",
            f"- **Editorial score:** {scored.editorial_score:.1f}/100 · **Trend score:** {scored.trend_score:.1f}/100",
            f"- **Genre/platform:** {item.genre or 'Unspecified'} / {item.platform or 'Unspecified'}",
        ]
        if item.summary:
            lines.append(f"- **Premise:** {item.summary}")
        lines += [
            f"- **Why it is rising:** {'; '.join(scored.trend_reasons)}.",
            f"- **Story angle:** {scored.story_angle}",
            (
                f"- **What readers are saying:** {_sentiment_label(review.sentiment_score)} "
                f"across {review.review_count} sampled reviews"
                + (f"; themes: {', '.join(review.themes)}" if review.themes else "")
                + (f"; keywords: {', '.join(review.keywords[:5])}" if review.keywords else "")
                + "."
            ),
            f"- **Who should read it:** {scored.who_should_read}",
        ]
        if review.caution_flags:
            lines.append(f"- **Watch-outs:** {' '.join(review.caution_flags)}")
        lines.append("")
    lines += [
        "---",
        "",
        "Editor’s checkpoint: verify links, dates, and any quoted review text before sending. "
        "Prefer short paraphrases over copying reviews, and credit/link the original source.",
        "",
    ]
    return "\n".join(lines)


def render_html(items: list[ScoredWebtoon], date: str, title: str) -> str:
    cards = []
    for index, scored in enumerate(items, start=1):
        item, review = scored.webtoon, scored.review
        title_html = html.escape(item.title)
        if item.url:
            title_html = f'<a href="{html.escape(item.url, quote=True)}">{title_html}</a>'
        watch = ""
        if review.caution_flags:
            watch = f"<p><strong>Watch-outs:</strong> {html.escape(' '.join(review.caution_flags))}</p>"
        cards.append(
            f"""<article>
<h2>{index}. {title_html}</h2>
<p><strong>Editorial score:</strong> {scored.editorial_score:.1f}/100 ·
<strong>Trend score:</strong> {scored.trend_score:.1f}/100</p>
<p><strong>Why it is rising:</strong> {html.escape('; '.join(scored.trend_reasons))}.</p>
<p><strong>Story angle:</strong> {html.escape(scored.story_angle)}</p>
<p><strong>What readers are saying:</strong> {html.escape(_sentiment_label(review.sentiment_score))}
across {review.review_count} sampled reviews; themes: {html.escape(', '.join(review.themes) or 'not enough signal')}.</p>
<p><strong>Who should read it:</strong> {html.escape(scored.who_should_read)}</p>
{watch}
</article>"""
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — {html.escape(date)}</title>
<style>body{{font-family:system-ui,sans-serif;line-height:1.6;max-width:760px;margin:40px auto;padding:0 20px;color:#18202b}}article{{border-top:1px solid #ddd;padding:24px 0}}.note{{background:#fff7e8;border-left:4px solid #f0a840;padding:12px 16px}}</style>
</head><body>
<h1>{html.escape(title)}</h1>
<p><strong>Date:</strong> {html.escape(date)}</p>
<p>Today’s rising webtoons, why they are moving, and what readers are actually saying.</p>
<p class="note">{html.escape(DISCLOSURE)}</p>
{''.join(cards)}
<hr><p>Editor’s checkpoint: verify links, dates, and any quoted review text before sending.</p>
</body></html>
"""
