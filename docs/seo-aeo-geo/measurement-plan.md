# Part one · Measure outcomes and uncertainty

## Set the baseline before release

Define the primary event with the product team’s existing records, for example first successful export within seven days of an organic signup. Document event version, denominator, deduplication, consent scope, exclusions and reporting lag. Test with synthetic sessions and filter them from actual outcomes. Keep aggregated data. Do not store private prompts, personal identifiers or sensitive URL parameters.

|Cadence and owner|Signal and scope|Response|
|---|---|---|
|AI per deploy and daily|Status, TLS, noindex, canonicals, robots hash, sitemap count, error rates and public canary text per host|Immediate alert on exposure or sitewide exclusion. Compare last good release before rollback.|
|AI weekly|Submitted eligible URLs versus selected indexed URLs where observable, exclusion reasons, clicks, impressions and CTR by country, device, intent and template|Inspect lost pages plus unaffected controls. Separate intended exclusions from regressions.|
|AI weekly|Qualified conversions divided by eligible sessions with mature observation window, by landing page and referral|Check consent, attribution, redirects and event changes before judging content.|
|AI monthly|Field p75 LCP ≤2.5 s, INP ≤200 ms and CLS ≤0.1 by device where sufficient data exist (S42)|Compare similar templates and trace slow assets, long tasks or shifts. Use lab diagnostics separately.|
|AI monthly and after major changes|Prompt panel, answer correctness, referral sessions, missed intents and competitor sources|Prioritize harmful errors, then missing factual coverage and accessibility.|
|AI each release and quarterly|Docs builds, sample task outcomes, stale claims, audit exceptions, source register and provider changes|Regenerate, retest, retire expired claims and document changes.|

Default comparison uses the latest complete 28 days versus the preceding 28 and year-over-year if available. Annotate launches, outages, seasonality, market shifts and report changes. Example local alert for triage only — weekly clicks down over 25% against the prior four comparable weeks with at least 100 baseline clicks. Tune to variation and volume. Small cohorts need counts and longer windows. Never use a threshold as a ranking claim.

## Diagnose in order

1. Confirm report freshness and comparable filters. Distinguish Search Console impressions and clicks from analytics sessions and conversions. Attribution, consent and session grouping can break one-to-one comparison. S33–35.
2. If impressions fell, segment page versus query losses. Inspect representative old and new URLs, last crawl, status, rendered content, blocked dependencies, noindex, selected canonical and sitemap. Compare live test to indexed snapshot. A successful live test does not establish inclusion. Check server logs, manual actions and security issues if authorized. S15, S34, S45, S65.
3. If impressions hold but CTR falls, compare query mix, device, displayed title and competing result formats. CTR = clicks / impressions. If clicks hold but conversions fall, reproduce the landing journey and event delivery. Report unknown for zero denominators.
4. For Google use the dedicated Search generative AI performance report if available. Record click and impression trends by page, device and country across AI Overviews and AI Mode. Do not add overlapping reports together or infer prompt-level data. Missing report can reflect insufficient impressions. The UK googsrc=ai-uk case is geographically scoped. Preserve legitimate attribution while canonicalizing tracking variants. S52, S59.
5. For incorrect answers save the exact public claim, cited passage, date and context. Verify original facts, correct owned sources first, check stale redirects and third-party discrepancies, then use provider feedback where authorized. Recheck on a schedule. S9.

## Repeatable independent GEO panel

Use the SISTRIX sequence S41 and S54 with or without its product. Start with brand variants and sentiment, examine a topic panel independent of the brand, map source and content gaps, compare positioning with actual co-mentioned competitors and identify relevant external publications. Vendor AI Check, Prompt Research and Deep Dives are optional. A topic panel must include misses.

1. Freeze a versioned question set stratified by market, task and buying stage. Example strata include “How do I export records?”, “Which tools support scheduled exports?” and “Does [brand] include export on Starter?” Keep branded prompts separate. Derive weights from defensible demand data or use equal weights and label them.
2. Where allowed, run three fresh sessions per prompt and surface on separate occasions under comparable conditions. Record UTC time, provider, model if shown, retrieval mode, language, country, session state, exact wording, run ID, success, answer, observed links, competitors and date checked. Preserve missing runs separately. Obey access, rate and contractual limits.
3. Resolve ambiguous names. Score mention, recommendation, owned URL link, external corroboration and sentiment separately. Label each factual assertion supported, contradicted or unclear after opening the cited passage. Recheck disputed labels with a second independent pass. Escalate only proprietary unknowns.
4. Report observed mention rate and owned-link rate over valid responses, missing runs over attempts, and supported claims over reviewed claims. Example with 30 attempts, 27 valid responses, 9 mentions and 3 owned links gives 33.3% mentions and 11.1% linked responses with 10% missing. Show repeated-run variation by prompt and surface. Competitors can overlap.
5. Compare cited formats and missing evidence. If neutral sources consistently explain a prerequisite better, add verified instructions and retest. Prepare a factual correction or research pitch for relevant editors. Never fabricate endorsement or trade payment for ranking links. Obtain sending authority first.
6. Record runs in the sheet from `citations-template`, then score them with the `citations` command. It keeps branded prompts and surfaces apart and shows the denominators. Label claims yourself after opening the cited pages.
7. Log a hypothesis, target page group, comparison group, primary outcome, dates and stopping rule before changes. Keep a holdout where practical. Compare changes against the holdout and document model updates and sampling limits. A changing panel, personalized answers or a small uncontrolled before/after comparison supports observation only.
