"""Real-work buzz ranking from collected mentions.

A work is carded only when (1) today's verified mentions actually name it,
and (2) author, publisher, and platform are all verified in the registry.
Buzz score = mention count, source diversity, trust, cross-channel presence.
This is a buzz ranking from collected mentions, not a platform chart.
"""
from __future__ import annotations

import json
from pathlib import Path

from .editorial import is_attributable


class _Work:
    pass


def load_registry(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("works", [])


def buzz_ranking(mentions, registry, top_n=5):
    cards = []
    for work in registry:
        probe = _Work()
        probe.creator = work.get("creator", "")
        probe.publisher = work.get("publisher", "")
        probe.platform = work.get("platform", "")
        if not is_attributable(probe):
            continue
        aliases = [a.lower() for a in work.get("aliases", [work["title"]])]
        hits = [m for m in mentions
                if any(a in f"{m.get('title','')} {m.get('summary','')} {m.get('text','')}".lower()
                       for a in aliases)]
        if not hits:
            continue
        sources = {m.get("image_credit") or m.get("author", "") for m in hits}
        channels = {m.get("platform", "") for m in hits}
        trusts = [float((m.get("verification") or {}).get("trust_score") or 0) for m in hits]
        avg_trust = sum(trusts) / len(trusts) if trusts else 0
        score = round(min(100, len(hits) * 18 + len(sources) * 10
                          + len(channels) * 12 + avg_trust * 0.3), 1)
        cards.append({**work, "mentions": hits, "mention_count": len(hits),
                      "source_count": len(sources), "channels": sorted(channels),
                      "avg_trust": round(avg_trust, 1), "buzz_score": score})
    cards.sort(key=lambda c: -c["buzz_score"])
    return cards[:top_n]
