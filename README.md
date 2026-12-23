# Contract Site Quote Checker

**Live demo:** https://kevhox1.github.io/contract-site-quote-checker/

Halden Consumer Health makes its products at 24 contract manufacturers. Each one sends a quote package: one quote per planned lot, covering conversion, packaging, materials, release testing and other charges. The site manager checks every line against the supply agreement, Schedule A and the product's testing protocol, then approves each quote or asks for a revised one before the POs go out. This tool does that check on every line, cites the clause and lot record behind each correction, and drafts the talking points and one letter to each site. The portfolio view ranks the sites, shows each site's error pattern, and benchmarks prices for the same product across sites.

**All data here is fictional.** Halden Consumer Health, all 24 contract sites and every document, price and person are made up.

## Results
| Site | Role | Overcharges caught (exact $) | Allowed charges wrongly flagged | Other wrong findings | Questions found | Unneeded questions | Run time | Cost |
|---|---|---|---|---|---|---|---|---|
| Brightwater Contract Manufacturing | used while building | 16 of 16 (16 exact) | 0 of 9 | 0 | 3 of 3 | 0 | 113 s | $0.97 |
| Northfield Pharma Services | unseen, run once | 16 of 16 (16 exact) | 0 of 9 | 0 | 3 of 3 | 0 | 139 s | $1.08 |
| Ashcombe Pharma Manufacturing | unseen, run once | 15 of 15 (15 exact) | 0 of 9 | 0 | 1 of 1 | 0 | 133 s | $0.83 |
| Corlett Contract Solutions | unseen, run once | 14 of 14 (14 exact) | 0 of 9 | 0 | 2 of 2 | 0 | 98 s | $0.71 |
| Redfern Health Products | unseen, run once | 5 of 5 (5 exact) | 0 of 7 | 0 | 2 of 2 | 0 | 95 s | $0.59 |
| Tamarack Tablet Works | unseen, run once | 6 of 6 (6 exact) | 0 of 8 | 0 | 3 of 3 | 0 | 102 s | $0.68 |
| Kestrel Point Manufacturing | unseen, run once | 3 of 3 (3 exact) | 0 of 9 | 0 | 2 of 2 | 0 | 112 s | $0.58 |
| Pellston Labs | unseen, run once | 9 of 9 (9 exact) | 0 of 9 | 0 | 3 of 3 | 0 | 98 s | $0.70 |
| Oxbow River Pharma | unseen, run once | 8 of 8 (8 exact) | 0 of 9 | 0 | 2 of 2 | 0 | 137 s | $0.79 |
| Silverbirch Contract Pharma | unseen, run once | 15 of 15 (15 exact) | 0 of 8 | 0 | 3 of 3 | 0 | 146 s | $0.88 |
| Quillan Manufacturing Group | unseen, run once | 13 of 13 (13 exact) | 0 of 9 | 0 | 3 of 3 | 0 | 115 s | $0.87 |
| Elsmere Pharmaceutical Services | unseen, run once | 6 of 6 (6 exact) | 1 of 7 | 0 | 3 of 3 | 1 | 118 s | $0.74 |
| Juniper Hollow Labs | unseen, run once | 2 of 2 (2 exact) | 0 of 7 | 0 | 2 of 2 | 0 | 94 s | $0.59 |
| Vantorre Pharma | unseen, run once | 8 of 8 (8 exact) | 0 of 7 | 0 | 2 of 2 | 0 | 176 s | $0.82 |
| Westgate Tableting | unseen, run once | 5 of 5 (5 exact) | 1 of 8 | 0 | 2 of 2 | 1 | 131 s | $0.80 |
| Harrowgate Health Manufacturing | unseen, run once | 10 of 10 (10 exact) | 0 of 9 | 0 | 2 of 2 | 0 | 125 s | $0.78 |
| Caldera Peak Pharma | unseen, run once | 11 of 11 (11 exact) | 0 of 8 | 0 | 3 of 3 | 0 | 125 s | $0.86 |
| Fenwick Solid Dose | unseen, run once | 3 of 3 (3 exact) | 1 of 8 | 0 | 1 of 1 | 1 | 94 s | $0.58 |
| Bramblewood Pharma | unseen, run once | 10 of 10 (10 exact) | 0 of 9 | 0 | 2 of 2 | 0 | 110 s | $0.77 |
| Glenhaven Contract Labs | unseen, run once | 11 of 11 (11 exact) | 1 of 9 | 0 | 3 of 3 | 1 | 113 s | $0.79 |
| Coralline Pharma Services | unseen, run once | 15 of 15 (15 exact) | 0 of 9 | 0 | 1 of 1 | 0 | 139 s | $0.87 |
| Thistledown Manufacturing | unseen, run once | 12 of 12 (12 exact) | 1 of 9 | 0 | 1 of 1 | 1 | 120 s | $0.80 |
| Alder Creek Pharma | unseen, run once | 10 of 11 (10 exact) | 0 of 9 | 0 | 3 of 3 | 1 | 104 s | $0.78 |
| Sablewood Pharma | unseen, run once | 12 of 12 (12 exact) | 0 of 9 | 0 | 1 of 1 | 0 | 130 s | $0.87 |
| **All 23 unseen sites** | run once each | **219 of 220 (219 exact)** | 5 of 194 | 0 | 50 of 50 | 6 | 48 min | $18.73 |

The portfolio has 24 fictional contract sites and 408 quotes. Sites differ in products (2 to 4 of 15), prices, package size, clause wording and how many errors they make. Brightwater was built alongside the checker. The other 23 sites were each run once after the checker was frozen, with no changes after; 17 of 23 passed every check.

**Weak spot found:** investigation and retest lines. All 6 unneeded questions and the 1 missed overcharge were retest lines the checker sent to a person instead of deciding, either because it could not match the printed line or because the deviation log named the cause differently from the clause ("Halden-supplied material" against "a material Halden supplied"). It held them instead of guessing; it never challenged an allowed charge. The next fix matches retest lines on the deviation number.

Every site comes from the same generator and issue types, so the unseen sites test reading and rule-following on new documents, not new kinds of error.

## How it works
1. Claude reads the agreement, amendment, protocols and process validation summary into rules, quoting each rule word for word. Code finds every quote on its page and every number inside it; anything it can't find is thrown away.
2. Claude reads each quote into lines. Code matches every line to the printed row.
3. Code works out each lot's status from the records (commercial lots since the last micro test, lots since the last change control and whether it needs revalidation, the deviation behind a retest, written expedite requests), applies the rules line by line and does all the dollar math.
4. Claude drafts a 3-bullet summary, likely causes (internal), talking points per quote and one letter to the site's account manager. Code builds the itemized table and rejects any amount, document, section, lot, line or count that isn't in the findings.
5. A score compares the output to an answer key the model never sees.

The tool never approves, rejects or sends anything. Its output is a draft for the site manager.

## Repo
- `index.html`, `app/`: the static demo. It replays saved runs, so it needs no API key.
- `agent/`: the checker (Python, Anthropic SDK). `python -m agent.run --set dev`
- `synth/generate.py`, `synth/portfolio.py`: build the fictional data rooms and answer keys for all 24 sites.
- `data/<set>/`: agreement, protocols, quotes (PDF) and logs (CSV). `eval/`: answer keys.
- `SPEC.md`: decisions, inputs and the release gate.

Built by Kevin Hoxha with AI coding tools: Kevin wrote the spec, the rules and the test design, directed the coding agents and reviewed every result.
