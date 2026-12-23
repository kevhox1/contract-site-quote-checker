# Contract Site Quote Checker

**Live demo:** https://kevhox1.github.io/contract-site-quote-checker/

A contract manufacturer sends a quote package: one quote per planned lot, covering conversion, packaging, materials, release testing and other charges. The site manager checks every line against the supply agreement, Schedule A and the product's testing protocol, then approves each quote or asks for a revised one before the POs go out. This tool does that check on every line, cites the clause and lot record behind each correction, and drafts the talking points and one letter to the site.

**All data here is fictional.** Halden Consumer Health, Brightwater Contract Manufacturing, Northfield Pharma Services and every document, price and person are made up.

## Results
| Sample | Role | Overcharges caught (exact $) | Allowed charges wrongly flagged | Other wrong findings | Questions found | Run time | Cost |
|---|---|---|---|---|---|---|---|
| Brightwater Contract Manufacturing | used while building | 16 of 16 (16 exact) | 0 of 9 | 0 | 3 of 3 | 113 s | $0.97 |
| Northfield Pharma Services | unseen, run once | 16 of 16 (16 exact) | 0 of 9 | 0 | 3 of 3 | 139 s | $1.08 |

Each sample is a 24-quote package with 16 planted overcharges across 11 types, 9 charges that look wrong but are allowed, and 3 open questions. The Northfield package has a different site, products, prices, clause wording and placement of issues; it was run once, after the checker was frozen, and is reported as it came out. Both packages come from the same generator, so the blind test checks reading and rule-following on unseen documents, not new kinds of error.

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
- `synth/generate.py`: builds the fictional data rooms and answer keys.
- `data/<set>/`: agreement, protocols, quotes (PDF) and logs (CSV). `eval/`: answer keys.
- `SPEC.md`: decisions, inputs and the release gate.

Built by Kevin Hoxha with AI coding tools: Kevin wrote the spec, the rules and the test design, directed the coding agents and reviewed every result.
