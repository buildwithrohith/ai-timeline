<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# ai-timeline

A single-rail timeline of AI progress, 2012–2026. Built on [evilrabbit/lifeline](https://github.com/evilrabbit/lifeline) (MIT), installed as a shadcn registry so the components are ours to edit.

## The one constraint everything else follows from

`lib/lifeline-data.ts` walks `for (let year = birthYear; year <= lastYear; year++)` — **one marker per integer year**. 2012→2026 is 15 markers, and the events stack vertically inside each one. Event density is wildly uneven: Epoch AI lists 6 notable models in 2008 against 119 in 2023. Unfiltered, recent years overflow the viewport while early years render as bare ticks.

So the editorial budget is **≤5 events per year**, and every candidate must earn its slot against the other events in that same year — not against history.

## Data pipeline

```
data/raw/epoch/          gitignored — 10 Epoch AI datasets, refetch: ./scripts/fetch-epoch.sh
  └ scripts/extract-epoch.py
data/derived/            tracked — epoch-candidates.json, epoch-org-tracks.json
data/research/           tracked — 4 agent-researched lanes, every event carries a primary URL
  └ scripts/build-timeline.mjs
lib/ai-timeline.ts       the curated rail
```

Regenerate everything: `python3 scripts/extract-epoch.py && node scripts/build-timeline.mjs`

## Sourcing rules — non-negotiable

Every event on the rail carries a link to a **primary** source: the org's own announcement, an arXiv abs page, an official register, or a named-reporter story where no official statement exists. Not Wikipedia, not aggregator blogs, not a page merely restating something citable directly.

Events carry `verified: true` only when someone loaded the page and saw the claim. `verified: false` is honest and allowed; a fabricated URL is not. One invented citation discredits the whole rail.

Epoch AI data is **CC-BY 4.0** — the attribution in the footer is a licence term, not a courtesy.

## Selection rule

Selectors in `scripts/extract-epoch.py` are record-setters, not rankings: an entry survives only if it beat the previous best on a measured axis at the moment it appeared, and it carries the multiple it jumped by. That turns 3,500 models into a staircase where each step justifies itself.

Attribution is by Epoch's `Organization` column only. Matching on model-name prefixes was tried and reverted — it credited EleutherAI's GPT-NeoX to OpenAI and Waseda's BERT-RBP to Google. `lineage` is the one exception and requires org **and** family prefix together.

## Conventions

- Working docs live in `.agents/work/` and never reach origin (policy: `private`, see `.agents/blueprint.json`).
- `CLAUDE.md` is a symlink to this file. Edit this one.
- Name for grep: directories name a concept, not a role; exported symbols get 2–3 words with one domain word.
