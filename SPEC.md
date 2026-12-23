# Contract Site Quote Checker: spec

## The scene
In mid-December the contract site sends its quote package for the first-half production plan: one Rev 0 quote per planned lot. Halden has 15 days to approve each quote or ask for a revised one, and issues a PO only for an approved quote. The site manager checks every line before the POs go out.

## Decisions
- **D1 Data:** all fictional. Brand owner "Halden Consumer Health" with a portfolio of 24 contract manufacturers: "Brightwater Contract Manufacturing" (the site the tool was built against), "Northfield Pharma Services" (the first blind test) and 22 more sites in `synth/portfolio.py`. 15 OTC products, each made at 2 or more sites so prices can be benchmarked. No real company's data, names or document formats.
- **D2 What gets challenged (13 types the checker handles; the test sets plant 11 of them):** content uniformity not required for the lot; microbial test not due under the skip-lot program; extra dissolution stages quoted up front; process validation support on a commercial lot; price above Schedule A; a price increase applied before its effective date; materials handling above the agreed 5%; a retest charged for a Site-caused investigation; duplicate line; per-lot item charged more than once; line math; expedite fee with no written request; expedite fee above 25% of release testing.
- **D3 What gets asked, not challenged:** a line not in Schedule A; a test the protocol does not list; a lot that starts after the price term ends; a retest with no matching deviation. The site may have a reason the documents do not show, so the tool asks.
- **D4 Release gate:** every challenged line cites the clause or protocol section and the lot record behind it. 0 allowed charges flagged, 0 extra findings, 0 extra questions. Dollars match the answer key to the cent.
- **D5 It never:** approves, rejects or sends a quote, or contacts the site. Output is a draft for the site manager. Likely causes behind the findings stay internal; the letter asks the site to confirm the cause.
- **D6 Test set:** the development set was built alongside the tool. Every other site has its own products, prices, clause wording, package size and issue mix, and is run once after the tool is frozen and reported as is (the agent code hash is logged before the runs). All sites come from the same generator and issue types, so the blind runs check reading and rule-following on unseen documents, not new kinds of error.

## What it reads (per contract site)
- Manufacturing and Supply Agreement with Schedule A pricing, plus signed amendments
- A testing protocol per product, the process validation summary and any new process validation protocol
- Batch plan (CSV): lot, product, lot type, planned start, notes (for example the PV protocol)
- Release history (CSV): every lot since transfer, its status and whether micro was (or is scheduled to be) tested
- Change controls (CSV): approved process changes and the first lot each affects
- Deviation log (CSV): root cause and the party it is assigned to
- Expedite request log (CSV)
- One quote per lot from the site (PDF): manufacturing, packaging, materials, release testing and other charges

## How it works
1. Claude reads the agreement, amendment, protocols and PV summary into rules, quoting each rule word for word. Code finds every quote on its page and every number inside its quote; anything not found is thrown away.
2. Claude reads each quote into lines. Code matches every line to the printed row.
3. Code works out each lot's status from the records (commercial lots since the last micro test, lots since the last process change, the first lot after a change), applies the rules line by line and does all the dollar math.
4. Claude drafts a 3-bullet summary, the likely causes (internal), talking points per quote and one letter to the site's account manager asking for Rev 1 quotes. Code builds the itemized table and rejects any amount, document, section, lot, line or count that is not in the findings.
5. Score against the answer key, which the model never sees.
