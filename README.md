# A short history of AI

Every year from AlexNet to now on a single rail, one marker per year, each line linked to a primary source.

Built on [evilrabbit/lifeline](https://github.com/evilrabbit/lifeline) (MIT), installed as a shadcn registry so the components live in this repo and are editable.

```bash
pnpm install
pnpm dev
```

## Where the events come from

Two kinds of source, merged by `scripts/build-timeline.mjs` into `lib/ai-timeline.ts`.

**Quantitative spine.** Ten public datasets from [Epoch AI](https://epoch.ai/data): ~3,500 models, 722 capability-index scores, 482 GPU clusters, 176 accelerators, plus companies, chips and data centers. `scripts/extract-epoch.py` reduces these to record-setters only. An entry survives just when it beat the previous all-time best on a measured axis at the moment it appeared, and it carries the multiple it jumped by. That turns a firehose into a staircase:

```
2012-09  AlexNet         Toronto    4.7e17 FLOP
2016-01  AlphaGo Lee     DeepMind   1.9e21 FLOP   x5.0
2020-05  GPT-3 175B      OpenAI     3.1e23 FLOP   x2.8
2023-03  GPT-4           OpenAI     2.1e25 FLOP   x7.7
2025-07  Grok 4          xAI        5.0e26 FLOP   x1.3
```

**Everything Epoch cannot see.** Epoch catalogues models, so ChatGPT appears nowhere in 27,000 rows, and neither does policy, nor a paper whose contribution was an idea rather than a checkpoint. Four research agents filled those lanes into `data/research/`: products and adoption, policy and institutions, foundational papers, and the 2025 to 2026 frontier.

## Sourcing rules

Every event links to a **primary** source: the organisation's own announcement, an arXiv abstract page, an official register, or a named-reporter story where no official statement exists. Never Wikipedia, never an aggregator, never a page merely restating something citable directly.

Events carry `verified: true` only when someone loaded the page and saw the claim. `verified: false` is honest and allowed. A fabricated URL is not, and any event with no citation at all is dropped rather than shown weakly.

## Regenerate

```bash
./scripts/fetch-epoch.sh          # re-pull the 10 Epoch datasets (data/raw is gitignored)
python3 scripts/extract-epoch.py  # -> data/derived/*.json
node scripts/build-timeline.mjs   # -> lib/ai-timeline.ts
```

## The constraint that shapes everything

`lib/lifeline-data.ts` walks one marker per integer year and stacks that year's events vertically inside it. Density is wildly uneven, six notable models in 2008 against 119 in 2023, so the budget is at most six events per year and at most three from any one lane. Candidates compete only against their own year, never against history.

## Licence

Code MIT. Epoch AI data is CC BY 4.0, so the attribution in the site footer is a licence term rather than a courtesy.
