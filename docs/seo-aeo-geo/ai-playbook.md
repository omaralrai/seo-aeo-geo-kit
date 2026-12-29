# Part one · Agent operating procedure

## A. Discover demand and scope

Read repository instructions, status and existing diffs before editing. Inventory manifests, router definitions, dynamic params, CMS content models, static output, middleware, headers, edge rules, infrastructure and previous reports. Trace one URL end to end per template. Include downloads, alternate hosts, feeds, shared documents, errors, preview deploys and deleted records. Keep identifiers synthetic. Write the inventory from standards.md and a plan with rule ID, file, risk, test and rollback. Preserve existing work.

Use permitted query reports, support themes, onsite searches, product vocabulary and public competitor material. Strip personal data. Group questions by decision, language, audience and outcome. Rank first by user harm and commercial relevance, then verified demand, then effort. Mark guessed demand as a hypothesis. For each cluster assign one primary page, evidence needed, parent, related task and conversion. Merge equivalent intents. Split only where the answer or audience materially differs.

Example for a hypothetical export tool. A buyer asking whether CSV is included needs the plan table. A developer asking how to download CSV needs a versioned guide with tested request and error. Link between the two, derive limits from one record and keep the export file private. Measure qualified signups and successful example runs separately.

## B. Choose architecture

|Observed condition|Preferred first option|Prove before accepting|
|---|---|---|
|Stable landing pages and manuals|Static generation, invalidate affected paths on publish|Build time, freshness after edit, deleted content purge|
|Rapidly changing stock or prices|Server rendering or bounded revalidation with event invalidation|Cold latency, stale window, inventory parity and cache separation|
|Public interactive tool|Stable accessible introduction and examples plus client interaction|Task works by keyboard, instructions survive hydration|
|Existing client-rendered product|Keep architecture if intended clients reliably receive content|Compare response, rendered DOM, live provider inspection and no-click states. Add targeted pre-rendering if needed|
|Private dashboard|Render according to product needs, authorize data at origin|Anonymous and wrong-role denial, no data in boot payload or shared cache|

Record operational cost, complexity and regression risks before changing frameworks. A subdomain may be justified by ownership, isolation or deployment constraints. Check its own TLS, robots, sitemap scope, Search Console coverage and navigation. Preserve inbound links on moves. Avoid special bot copies (S17–18).

## C. Implement one model for every representation

Define a typed page record with visibility, stable ID, locale, slug, title, summary, primary answer, evidence references, last meaningful change, alternatives and allowed structured entities. Validate origin against deployment config, never an arbitrary request Host. Resolve visibility before reading protected data. Use the public subset for navigation and sitemaps. Generate canonical and alternate URLs through one encoder. Encode JSON safely for its HTML context.

~~~html
<html lang="en"><head>
<title>Export records as CSV | Example</title>
<meta name="description" content="Export selected records as CSV and check the column order.">
<link rel="canonical" href="https://example.org/docs/export">
</head><body><main>
<h1>Export records as CSV</h1>
<p>Select records, choose Export, then choose CSV.</p>
<a href="/docs/columns">Check CSV column order</a>
</main></body></html>
~~~

Illustration only. Require a real task run before adopting copy. Use permanent routes for pagination and document versions. Preserve necessary query context on redirect without forwarding sensitive tokens. Test unknown slugs. Send noindex on fetchable excluded utilities, including a header for non-HTML when appropriate. Do not force canonicalization between materially different pages. Review hreflang sets after every localization change. Serve responsive images with reserved dimensions. Avoid lazy loading the critical hero. Limit third-party scripts and mitigate layout shifts. S10–31, S36–37, S63–65.

## D. Engineer content

Use a fact ledger with claim ID, exact value, unit, effective date, locale, product version, evidence URL or internal record, approval status, last check and expiry. Block expired commercial assertions. AI may draft from verified records, reproduce behavior and calculate results. It cannot invent personal experience, confidential facts, endorsements or rights.

|Page|Build and connect|Acceptance test and escalation boundary|
|---|---|---|
|Landing|Audience, concrete outcome, example and next action linked to feature and pricing|Cold reader can identify fit and limitation. Escalate disputed positioning.|
|Feature|Show input, output, prerequisites, limits and relevant guide|Run the demonstrated flow on supported plan. Withhold roadmap claims.|
|Pricing|Show currency, interval, seats, limits, taxes where applicable and cancellation source|Recalculate sample total against billing fixtures per region. Hold disputed terms.|
|Comparison|Define alternatives, versions, criteria, test date, limitations and primary links|Repeat symmetric tests and check pricing dates. Escalate contested public claims.|
|Help center|Task-based hubs with searchable labels and support fallback|Traverse from hub to resolution with keyboard. Fix orphan articles.|
|Documentation|Version selector, quickstart, expected output, troubleshooting and migrations|Run from a clean environment. Validate links in each supported release.|
|Knowledge base|Symptom, environment, cause, reversible steps and verification|Reproduce on fixture, check recovery and scrub personal data.|
|Article|Original question, conclusion, method, evidence, author and correction history|Trace claims and calculations. Request real author experience only if essential.|
|API|Method, path, scope, request, response, limits, errors and version|Validate against contract and disposable sandbox. No live credentials or destructive examples.|
|About|Brand, legal operator, product relationships and verified support path|Cross-check approved records and organization markup. Hold unverified affiliations.|
|Company information|Consistent public names, contact, service regions, policy links and dated facts|Check profiles and permission for disclosures. Escalate legal ambiguity.|

Put a direct answer next to its conditions. For a troubleshooting question, state the failing version before the fix. For a comparison, include a case where the alternative wins. Give tables meaningful headers and examples expected outputs. Use question headings where people actually ask questions. Never enforce word counts or fabricate FAQs. S3, S6–9, S39–40, S57–58.

## E–H. Verify, release, observe and repeat

Follow testing.md before deployment. Use implementation-checklist.md for sequencing and measurement-plan.md after launch. On failure, reproduce on the same revision, isolate the smallest implicated layer, correct it within authority and rerun both the failed case and the existing regression suite. Record command, timestamp, manifest digest, environment, exit result and redacted artifact location. Mark inaccessible checks UNKNOWN. Continue unrelated tests.

Stop only the affected action for unavailable privileges, exposure risk, legal obligations, destructive production work, conflicting claims or unknown facts. Use the handoff in human-actions.md after exhausting available records. Do not send outreach, spend money, change rights or publish externally without authority. Resume from the recorded dependency and verify its effect. Report changes, failures, unknowns, exceptions, residual risks and the next observation date.
