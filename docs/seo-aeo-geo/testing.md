# Part one · Testing and release specification

## Local harness

Run inside a disposable environment on a trusted project. Install from tools/requirements.txt in an isolated Python environment. Use a reviewed lockfile and approved dependencies for production CI. From repository root run

~~~sh
python -m pip install -r tools/requirements.txt
python -m playwright install chromium
python tools/selftest.py
python tools/discovery.py audit discovery-profile.json
python tools/discovery.py gate discovery-report.json
~~~

The first three steps prepare and exercise synthetic routes. The final two require project inputs. Generate discovery-profile.json from the actual route inventory and a separately reviewed policy, using tools/profile.example.json as the shape. Never run the sample against example.org. Start the production build locally on a loopback port and set origin without trailing slash. Use anonymous, synthetic, safe GET endpoints only. Isolate the runner with no credentials and restricted egress. Never accept an untrusted external target from a PR.

### Choose the scope

For one trusted page use the README command. It follows at most five redirects and reads up to 8 MB per response. No browser, crawling or profile is required. The README lists its checks. It also requests robots.txt, and `--links` requests up to 50 same-site links and images, and up to 50 language versions on the same site. A missing description or canonical link is a note. A noindex result, a blocked search crawler or a refused request on an unknown URL is advisory. HTTPS is not checked on local addresses. The tool cannot infer business intent.

For an inventory use the checkout with the browser dependencies. Run `python tools/discovery.py audit discovery-profile.json --json audit.json --html audit.html`. Exit 0 means no component errors, 1 means errors, 2 means invalid input or command. Inspect findings, checks and coverage in JSON. An issue seen in both the HTML source and the rendered page is one finding with two stages. `summary` separates a finished scan, passing checks and full compliance, which the tool never claims. Profile mistakes are listed together before any request is made. Unavailable responses or browser contexts limit dependent checks. A checked ID identifies a component only.

### Generate a profile

`python tools/discovery.py init https://example.com/ --crawl 25` writes discovery-profile.json and never replaces an existing file. It records current behavior, including mistakes. Confirm each entry, add private routes that nothing links to, plant the canary and add only facts you have verified. Pages whose text needs JavaScript, and pages with noindex, go under other.

### Answers and claims

Question headings and `summary` questions need visible text of their own. The checks flag missing answers, answers of a word or two and answers that point elsewhere. Question words, phrases such as "as mentioned above" and claims are recognized in English and Modern Standard Arabic, with or without diacritics and with either kind of digits. Other languages rely on question marks, currency symbols and percent signs. Common phrases such as "the best part" are not listed as claims. A phrase that could also be a claim is listed. FAQ and price markup is compared with page text. When approved wording appears with another number, D25 gets an advisory. Results list up to 20 claims per page for review. None of this shows that an answer is good or true.

### Language versions

For D20 the checks read hreflang links in the HTML. Each address must be complete, load without a redirect and link back, and the page must list itself. An x-default address may redirect. Versions on another site, or that were not opened, are reported as unknown. Language codes, hreflang in headers or sitemaps, and the quality of a translation need a separate review.

### Profile fields

Start with tools/profile.example.json. Use only trusted targets including redirect destinations. Keep reports private. Browser routing is a test convenience, never an isolation boundary.

- origin is HTTPS without trailing slash, or HTTP loopback. public maps paths to stable visible text. seeds lists real entry pages. other lists additional internal 200 destinations. moves maps an old path to [status, public path]. errors maps missing paths to 404 or 410.
- private maps paths to 401, 403, 404 or 410, or an exact login response such as `{ "status": 302, "login": "/login" }`. Links to those paths are allowed. Denial checks inspect the first response and synthetic canary only. Test the login destination and cross-tenant behavior separately.
- robots lists the approved rules. The audit compares permissions, so comments, blank lines and order do not matter. crawlers maps a crawler to true or false, such as `{"OAI-SearchBot": true, "GPTBot": false}`, and tests it on every public page. Googlebot is expected to have access unless you set it to false. sitemap supports plain same-origin urlsets or sitemap indexes, up to 100 files in total, matching the public inventory exactly. Validate compressed, cross-host and larger maps separately.
- Only add trusted script, font, media, style and image origins to asset_origins. Cross-origin APIs remain blocked. The browser uses Chromium at 390 pixels, with a fresh context per URL. Test desktop, delayed rendering and real edge behavior separately.
- Set require_description to true for a stricter local policy. canonical optionally maps paths to absolute preferred targets. snippet_targets lists paths requiring preview access. Validate canonical target eligibility separately.
- answers checks required phrases between the named heading and the next heading. facts checks approved phrases against source text and browser body text. Both match exact wording, ignoring line breaks and inline tags. Text hidden from readers does not count, except inside details elements. Off-screen or transparent text is not detected. A nearby negation in English or Arabic, such as "never for", adds an advisory. forbidden lists claims that must not appear, such as `{"/": ["free forever"]}`. None of this can judge meaning, validate truth or predict citations. Review D22 and D25 manually as well.

Example fields to merge into the sample after adapting them to the test product

~~~json
{
  "asset_origins": ["https://static.example.org"],
  "private": {"/account": {"status": 302, "login": "/login"}},
  "answers": {"/docs": [{"heading":"Export data","terms":["CSV","paid plans"]}]},
  "facts": {"/": {"plan availability":"Exports require a paid plan"}},
  "forbidden": {"/": ["free forever"]},
  "crawlers": {"OAI-SearchBot": true, "GPTBot": false},
  "snippet_targets": ["/docs"]
}
~~~

## Required supplemental verification

|Where and rules|Procedure and expected evidence|Failure action|
|---|---|---|
|Build D01, D09, D12|Diff router patterns against generated inventory. Crawl raw and rendered anchor graphs, check fragments by target ID and record redirect edges. Check external references separately where permitted.|Fail unknown templates, repair missing links. Treat remote refusal as unknown.|
|Build D19–25, D27, D31–32|Validate JSON-LD feature fields and visible values, locale self and return edges, alt intent, price fixtures, claim expiry, docs compilation, link and snippet runs.|Hold affected cohort. Save validator logs and example outputs.|
|Browser D14–18, D22|Test mobile and desktop, cold and warm caches, JS disabled and hydrated, console, accessibility tree and keyboard. Record screenshots and answer diffs. Compare median of three fixed lab runs to approved baseline.|Investigate lost content, failed tasks or budget regression. Define numerical lab tolerances per project before comparison.|
|Protected staging D02–03|Test synthetic accounts A and B. Warm as A, retry as B and anonymous across HTML, JSON, downloads, feeds, alternate formats and cached responses. Inspect serialized state and logs for synthetic token.|Any leak stops deployment. Restrict access, purge affected caches under authority and retest. Never save actual user payloads.|
|Candidate D04–13, D26|Run audit against a production-like build. Evaluate effective bot/path matches with a provider-compatible parser, including wildcard, longest matching group and CDN redirects. Check Link headers, multiple X-Robots-Tag values, host and slash variants and sitemap membership.|Restore expected policy. Simulated agents do not verify provider visits.|
|Live D03–08, D17, D19, D26|Probe real edge anonymously, compare TLS, redirects and policies to candidate. Inspect representative public pages in URL Inspection and Rich Results Test where relevant. Save observed canonical and processing dates separately from live test.|Roll back unsafe or widespread blocking changes under approved runbook. Reinspect after propagation.|
|External D28–29|Read field metrics, Search Console, approved analytics and prompt observations when available.|Record missing access, sampling or lag. No invented results.|

### Evidence validation

Copy audit-template.json to an artifact named discovery-report.json. Supply exact commit, environment, inventory reference and scope_review evidence. Fill every ID according to standards.md. Example result values follow.

~~~json
{
  "D04":{"state":"PASS","evidence":{"file":"evidence/D04.json","sha256":"REPLACE_WITH_FILE_DIGEST"}},
  "D20":{"state":"NA","reason":"Only English is published in this build"},
  "D24":{"state":"UNKNOWN","ticket":"DOC-25"},
  "D18":{"state":"WAIVED","reason":"Temporary regression on guides","owner":"Web lead","approval":"approval-record-id","mitigation":"Defer embeds","expires":"2026-01-01"}
}
~~~

Each PASS must reference a JSON file below the report directory. Include rule, state, full commit, environment, inventory, review_type (AI or Human matching the rule owner), reviewer, utc, procedure and observed result. utc needs a time zone and cannot be in the future. Two rules cannot share the same procedure and observed text. Bind one record per rule to the same candidate. Example payload

~~~json
{"rule":"D04","state":"PASS","commit":"REPLACE_WITH_FULL_SHA","environment":"staging","inventory":"routes-v3","review_type":"AI","reviewer":"build-742","utc":"2026-12-29T10:00:00Z","procedure":"Anonymous GET and rendered answer comparison","observed":"All 12 public routes returned HTML 200 with the expected text. See protected job 742."}
~~~

Compute the digest after saving the evidence, for example with `python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('evidence/D04.json').read_bytes()).hexdigest())"`. The checker rejects missing, altered and mismatched files. It cannot establish honesty, prove review identity or validate authorization. Use a trusted pipeline to enforce those. A component scan cannot generate a blanket PASS.

The expired waiver deliberately fails. Generate evidence in the candidate pipeline. Never commit a file claiming its own future commit hash. The supplied workflow fails closed until adapted. Add project-specific build, server readiness, supplemental tests and evidence assembly at the marked line. Bind reports to the current workflow SHA, reviewed manifest digest and environment in a trusted job. Upload redacted artifacts even on failure. Keep secrets out of PR jobs. Require the resulting status in branch and deployment protection. Rerun against the deployed origin in a protected job and retain distinct evidence. YAML alone cannot configure repository permissions. Exit zero means only that the implemented checks passed.

A release lead or existing policy authorizes exceptions. Record URL scope in reason, review ticket, mitigation, owner, expiry and rollback conditions. Validate the decision outside the editable report. Expired or missing approvals block. Reject bare checkmarks, placeholder text and stale evidence even if structurally accepted. Re-run the gate after fixes and on exception expiry.
