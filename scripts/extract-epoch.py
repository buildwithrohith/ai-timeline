#!/usr/bin/env python3
"""
Turn Epoch AI's raw CSV dumps into a ranked pool of timeline candidates.

Epoch publishes ~1000 notable models, ~480 clusters and ~176 accelerators.
The Lifeline rail holds one marker per year (lib/lifeline-data.ts:66), so
the job here is not "list everything" — it is to find the events that moved
a frontier, and to say by how much.

Every selector below is a *record-setter* rule: an entry survives only if it
beat the previous best on some measured axis at the moment it appeared. That
gives a staircase rather than a firehose, and each step carries the multiple
it jumped by, which is the detail worth showing.

Source: Epoch AI, CC-BY 4.0. https://epoch.ai/data
Usage:  python3 scripts/extract-epoch.py
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw" / "epoch"
OUT = Path(__file__).resolve().parent.parent / "data" / "derived"

START_YEAR = 2006
END_YEAR = 2026

# Lanes double as the timeline's colour/legend axis.
CAPABILITY, BENCHMARK, COMPUTE, INSTITUTION = (
    "capability",
    "benchmark",
    "compute",
    "institution",
)


# Orgs we follow across the whole rail, mapped to every string Epoch has used
# for them. One lab's paper trail is filed under five names across twenty years
# — "Google", "Google Brain", "Google Research", "DeepMind", "Google DeepMind"
# — so the timeline collapses them back into one track.
#
# Attribution is by the Organization column ONLY. Matching on model-name
# prefixes was tried and rejected: it credited EleutherAI's GPT-NeoX-20B and
# Stanford's FlashAttention GPT-2 reimplementation to OpenAI, and Waseda's
# BERT-RBP to Google. A famous model name says who set the convention, not who
# did the work.
#
# `lineage` is the one deliberate exception, and it needs BOTH an upstream
# institution and a model-family prefix to fire. Either half alone is too
# blunt: a bare prefix credits anyone who borrowed the name, and a bare
# institution credits an entire university — declaring just "Tsinghua" pulled
# Princeton's SimCSE and Microsoft's R-FCN onto Zhipu's track. The conjunction
# is narrow enough to only catch the spinout's own product line.
TRACKED_ORGS: dict[str, dict] = {
    "openai": {"label": "OpenAI", "orgs": ["OpenAI"]},
    "google": {"label": "Google DeepMind", "orgs": ["Google", "Google Brain", "Google Research", "DeepMind", "Google DeepMind"]},
    # Muse Spark is Meta's flagship LLM (ai.meta.com, 2026-04-08), not a lab
    # of its own — it rides Meta's track next to Llama and the FAIR papers.
    "meta": {"label": "Meta AI", "orgs": ["Meta AI", "Facebook", "Facebook AI Research"]},
    "anthropic": {"label": "Anthropic", "orgs": ["Anthropic"]},
    "deepseek": {"label": "DeepSeek", "orgs": ["DeepSeek"]},
    "moonshot": {"label": "Moonshot (Kimi)", "orgs": ["Moonshot"]},
    # Zhipu is the Tsinghua KEG spinout; GLM-130B and CogView are its lineage,
    # filed by Epoch under the university that produced them.
    "zhipu": {
        "label": "Z.ai (Zhipu)",
        "orgs": ["Z.ai (Zhipu AI)", "Zhipu AI"],
        "lineage": {"orgs": ["Tsinghua University"], "prefixes": ["GLM", "ChatGLM", "CogView", "CogVideo"]},
    },
    "minimax": {"label": "MiniMax", "orgs": ["MiniMax"]},
    "alibaba": {"label": "Alibaba (Qwen)", "orgs": ["Alibaba"]},
    "bytedance": {"label": "ByteDance", "orgs": ["ByteDance"]},
    "midjourney": {"label": "Midjourney", "orgs": ["Midjourney"]},
    "xai": {"label": "xAI", "orgs": ["xAI"]},
    "mistral": {"label": "Mistral AI", "orgs": ["Mistral AI"]},
    "nvidia": {"label": "NVIDIA", "orgs": ["NVIDIA"]},
    # Zero Epoch rows by design: SSI has published no model, and I-JEPA/V-JEPA
    # sit below Epoch's compute/SOTA/citation bar. Declared anyway so the gap
    # is visible in the output instead of silently absent.
    "ssi": {"label": "Safe Superintelligence", "orgs": ["Safe Superintelligence", "SSI"]},
}


@dataclass
class Candidate:
    """Free-text fields are collapsed to one line in __post_init__."""

    date: str  # ISO yyyy-mm-dd
    year: int
    lane: str
    title: str
    org: str
    # Why it made the cut, in the units of whichever frontier it moved.
    metric: str
    # Multiple over the previous record holder, when there was one.
    jump: float | None = None
    link: str = ""
    source: str = ""
    notes: str = ""
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        for f in ("title", "org", "metric", "link", "notes"):
            setattr(self, f, clean(getattr(self, f)))


def rows(rel: str) -> list[dict]:
    path = RAW / rel
    if not path.exists():
        sys.exit(f"missing {path} — run the download step first")
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def clean(value: str | None) -> str:
    """Epoch's CSVs carry multi-line abstracts and stray newlines inside
    quoted cells — 'GPT-3.5 (davinci-002)\\n' among them. Collapse to one
    line so titles don't break the rail's layout."""
    return " ".join((value or "").split())


def num(value: str | None) -> float | None:
    """CSV floats arrive as '' for unknown and '1.2e25' for known."""
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def year_of(date: str | None) -> int | None:
    if not date or len(date) < 4 or not date[:4].isdigit():
        return None
    y = int(date[:4])
    return y if START_YEAR <= y <= END_YEAR else None


def si(flop: float) -> str:
    """1.2e25 -> '1.2e25 FLOP'. Plain exponent beats fake SI here: nobody
    reads 'yottaFLOP' and the exponent is the whole story."""
    return f"{flop:.1e}".replace("e+", "e")


def staircase(
    entries: list[tuple[str, float, dict]],
) -> list[tuple[str, float, dict, float | None]]:
    """Walk entries in date order, keeping only new all-time maxima.

    Returns (date, value, row, multiple-over-previous-record).
    """
    best = 0.0
    out = []
    for date, value, row in sorted(entries, key=lambda e: e[0]):
        if value <= best:
            continue
        out.append((date, value, row, (value / best) if best else None))
        best = value
    return out


# --------------------------------------------------------------------------
# capability — the training-compute frontier
# --------------------------------------------------------------------------
def capability_frontier() -> list[Candidate]:
    entries = []
    for r in rows("ai_models/frontier_ai_models.csv"):
        date, flop = r.get("Publication date"), num(r.get("Training compute (FLOP)"))
        if flop and year_of(date):
            entries.append((date, flop, r))

    out = []
    for date, flop, r, jump in staircase(entries):
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=CAPABILITY,
                title=r["Model"],
                org=r.get("Organization", ""),
                metric=f"{si(flop)} training compute",
                jump=round(jump, 1) if jump else None,
                link=r.get("Link", ""),
                source="epoch:frontier_ai_models",
                notes=(r.get("Notability criteria notes") or "")[:400],
                tags=["compute-record"],
            )
        )
    return out


def capability_historic() -> list[Candidate]:
    """Epoch's own editorial flag. Small, hand-curated, high signal."""
    out = []
    for r in rows("ai_models/notable_ai_models.csv"):
        if "Historical significance" not in (r.get("Notability criteria") or ""):
            continue
        date = r.get("Publication date")
        if not year_of(date):
            continue
        flop = num(r.get("Training compute (FLOP)"))
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=CAPABILITY,
                title=r["Model"],
                org=r.get("Organization", ""),
                metric=f"{si(flop)} training compute" if flop else "historically significant",
                link=r.get("Link", ""),
                source="epoch:notable_ai_models",
                notes=(r.get("Notability criteria notes") or "")[:400],
                tags=["historical-significance"],
            )
        )
    return out


def capability_cited(top_n: int = 2) -> list[Candidate]:
    """The most-cited paper of each year — the field's own vote."""
    by_year: dict[int, list[tuple[float, dict]]] = {}
    for r in rows("ai_models/notable_ai_models.csv"):
        y, cites = year_of(r.get("Publication date")), num(r.get("Citations"))
        if y and cites:
            by_year.setdefault(y, []).append((cites, r))

    out = []
    for y, items in by_year.items():
        for cites, r in sorted(items, key=lambda i: -i[0])[:top_n]:
            out.append(
                Candidate(
                    date=r["Publication date"],
                    year=y,
                    lane=CAPABILITY,
                    title=r["Model"],
                    org=r.get("Organization", ""),
                    metric=f"{int(cites):,} citations",
                    link=r.get("Link", ""),
                    source="epoch:notable_ai_models",
                    notes=(r.get("Abstract") or "")[:300],
                    tags=["most-cited"],
                )
            )
    return out


# --------------------------------------------------------------------------
# benchmark — Epoch Capabilities Index record-setters
# --------------------------------------------------------------------------
def benchmark_frontier() -> list[Candidate]:
    entries = []
    for r in rows("benchmark_data/epoch_capabilities_index.csv"):
        date, eci = r.get("Release date"), num(r.get("ECI Score"))
        if eci and year_of(date):
            entries.append((date, eci, r))

    out = []
    for date, eci, r, jump in staircase(entries):
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=BENCHMARK,
                title=r.get("Display name") or r.get("Model name") or r["Model version"],
                org=r.get("Organization", ""),
                metric=f"ECI {eci:.1f}",
                jump=round(jump, 3) if jump else None,
                source="epoch:epoch_capabilities_index",
                notes=(r.get("Description") or "")[:300],
                tags=["eci-record"],
            )
        )
    return out


# --------------------------------------------------------------------------
# compute — accelerators and clusters
# --------------------------------------------------------------------------
def hardware_frontier() -> list[Candidate]:
    col = "Tensor-FP16/BF16 performance (FLOP/s)"
    entries = []
    for r in rows("ml_hardware/ml_hardware.csv"):
        date, perf = r.get("Release date"), num(r.get(col))
        if perf and year_of(date):
            entries.append((date, perf, r))

    out = []
    for date, perf, r, jump in staircase(entries):
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=COMPUTE,
                title=r["Hardware name"],
                org=r.get("Manufacturer", ""),
                metric=f"{si(perf)} FLOP/s (FP16)",
                jump=round(jump, 1) if jump else None,
                source="epoch:ml_hardware",
                notes=(r.get("Notes") or "")[:300],
                tags=["hardware-record"],
            )
        )
    return out


def cluster_frontier() -> list[Candidate]:
    entries = []
    for r in rows("gpu_clusters.csv"):
        date, h100 = r.get("First Operational Date"), num(r.get("H100 equivalents"))
        if h100 and year_of(date):
            entries.append((date, h100, r))

    out = []
    for date, h100, r, jump in staircase(entries):
        mw = num(r.get("Power Capacity (MW)"))
        metric = f"{int(h100):,} H100-equivalents"
        if mw:
            metric += f", {mw:,.0f} MW"
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=COMPUTE,
                title=r["Name"],
                org=r.get("Owner", ""),
                metric=metric,
                jump=round(jump, 1) if jump else None,
                source="epoch:gpu_clusters",
                notes=(r.get("Note") or "")[:300],
                tags=["cluster-record"],
            )
        )
    return out


# --------------------------------------------------------------------------
# institution — foundings and the rounds that funded the frontier
# --------------------------------------------------------------------------
def foundings() -> list[Candidate]:
    out = []
    for r in rows("ai_companies/ai_companies.csv"):
        date = r.get("Founding date")
        if not year_of(date):
            continue
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=INSTITUTION,
                title=f"{r['Name']} founded",
                org=r["Name"],
                metric=r.get("Company type", "") or "founded",
                source="epoch:ai_companies",
                tags=["founding"],
            )
        )
    return out


def mega_rounds(floor_usd: float = 1e9) -> list[Candidate]:
    out = []
    for r in rows("ai_companies/ai_companies_funding_rounds.csv"):
        date, equity = r.get("Close date"), num(r.get("Funding (equity)"))
        if not (equity and equity >= floor_usd and year_of(date)):
            continue
        valuation = num(r.get("Valuation (post-money)"))
        metric = f"${equity / 1e9:.1f}B raised"
        if valuation:
            metric += f" at ${valuation / 1e9:.0f}B"
        out.append(
            Candidate(
                date=date,
                year=int(date[:4]),
                lane=INSTITUTION,
                title=f"{r.get('Company', '')} — {r.get('Type', 'round')}",
                org=r.get("Company", ""),
                metric=metric,
                link=r.get("Source 1", ""),
                source="epoch:ai_companies_funding_rounds",
                notes=(r.get("Notes") or "")[:300],
                tags=["funding"],
            )
        )
    return out


def org_of(row: dict) -> tuple[str, str] | None:
    """Which tracked lab shipped this row, and how confident that is.

    Returns (org_key, "direct" | "lineage"), or None. Direct means Epoch itself
    named the lab; lineage means the row is credited to a declared upstream
    institution and is being folded in deliberately.
    """
    orgs = {clean(o) for o in (row.get("Organization") or "").split(",")} - {""}
    if not orgs:
        return None
    for key, spec in TRACKED_ORGS.items():
        if orgs & set(spec["orgs"]):
            return key, "direct"
    model = clean(row.get("Model"))
    for key, spec in TRACKED_ORGS.items():
        lin = spec.get("lineage")
        if not lin:
            continue
        if orgs & set(lin["orgs"]) and any(model.startswith(p) for p in lin["prefixes"]):
            return key, "lineage"
    return None


def org_tracks() -> dict[str, dict]:
    """Every tracked lab's dated model output, newest last.

    This is the second axis of the timeline: the compute staircase says what
    the frontier did, these say who was standing on it at the time.
    """
    # all_ai_models is the superset and the only file with a lab's non-frontier
    # output — V-JEPA and Midjourney V7 appear here and in neither of the other
    # two. The compute/ECI staircases above deliberately read the narrower
    # files; a track is meant to show everything a lab shipped, so it reads all.
    pool = (
        rows("ai_models/all_ai_models.csv")
        + rows("ai_models/notable_ai_models.csv")
        + rows("ai_models/large_scale_ai_models.csv")
    )

    seen: set[tuple[str, str]] = set()
    tracks: dict[str, list[dict]] = {k: [] for k in TRACKED_ORGS}
    for r in pool:
        date, model = r.get("Publication date"), clean(r.get("Model"))
        if not (year_of(date) and model) or (model, date) in seen:
            continue
        seen.add((model, date))
        match = org_of(r)
        if not match:
            continue
        key, attribution = match
        tracks[key].append(
            {
                "date": date,
                "year": int(date[:4]),
                "model": model,
                "org": clean(r.get("Organization")),
                "attribution": attribution,
                "compute_flop": num(r.get("Training compute (FLOP)")),
                "citations": num(r.get("Citations")),
                "link": clean(r.get("Link")),
                "reference": clean(r.get("Reference")),
                "accessibility": clean(r.get("Model accessibility")),
                "notability": clean(r.get("Notability criteria")),
            }
        )

    out = {}
    for key, spec in TRACKED_ORGS.items():
        items = sorted(tracks[key], key=lambda i: i["date"])
        years = sorted({i["year"] for i in items})
        out[key] = {
            "label": spec["label"],
            "count": len(items),
            "first": items[0]["date"] if items else None,
            "last": items[-1]["date"] if items else None,
            "years_active": years,
            # An org with no rows is a finding, not an error — Epoch's bar is
            # compute/SOTA/citations, so a lab that ships nothing public (SSI)
            # or below that bar (I-JEPA, V-JEPA) is genuinely absent and needs
            # a non-Epoch source before it can appear on the rail.
            "needs_external_source": not items,
            "models": items,
        }
    return out


def main() -> None:
    groups = {
        "capability_compute_frontier": capability_frontier(),
        "capability_historic": capability_historic(),
        "capability_most_cited": capability_cited(),
        "benchmark_eci_frontier": benchmark_frontier(),
        "compute_hardware_frontier": hardware_frontier(),
        "compute_cluster_frontier": cluster_frontier(),
        "institution_foundings": foundings(),
        "institution_mega_rounds": mega_rounds(),
    }

    # Dedup across selectors: the same model can top compute *and* citations.
    # Keep the first sighting and union its tags, so a row that won on two
    # axes reads as stronger rather than appearing twice.
    merged: dict[tuple[str, str], Candidate] = {}
    for group, items in groups.items():
        for c in items:
            key = (c.title.lower().strip(), c.lane)
            if key in merged:
                for tag in c.tags:
                    if tag not in merged[key].tags:
                        merged[key].tags.append(tag)
                continue
            merged[key] = c

    candidates = sorted(merged.values(), key=lambda c: c.date)
    by_year: dict[int, int] = {}
    for c in candidates:
        by_year[c.year] = by_year.get(c.year, 0) + 1

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "epoch-candidates.json").write_text(
        json.dumps(
            {
                "source": "Epoch AI (CC-BY 4.0) — https://epoch.ai/data",
                "generated_by": "scripts/extract-epoch.py",
                "counts": {g: len(i) for g, i in groups.items()},
                "count_after_dedup": len(candidates),
                "by_year": dict(sorted(by_year.items())),
                "candidates": [asdict(c) for c in candidates],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    tracks = org_tracks()
    (OUT / "epoch-org-tracks.json").write_text(
        json.dumps(
            {
                "source": "Epoch AI (CC-BY 4.0) — https://epoch.ai/data",
                "generated_by": "scripts/extract-epoch.py",
                "tracks": tracks,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    for group, items in groups.items():
        print(f"{len(items):4d}  {group}")
    print(f"{len(candidates):4d}  after dedup\n")

    print("tracked orgs:")
    for t in sorted(tracks.values(), key=lambda t: -t["count"]):
        span = f"{t['first'][:7]}..{t['last'][:7]}" if t["first"] else "—"
        gap = "   << NO EPOCH ROWS — needs external source" if t["needs_external_source"] else ""
        print(f"  {t['label']:24s} {t['count']:4d}  {span}{gap}")

    print("\nper year:")
    for y in range(START_YEAR, END_YEAR + 1):
        n = by_year.get(y, 0)
        print(f"  {y}  {'█' * n} {n}")


if __name__ == "__main__":
    main()
