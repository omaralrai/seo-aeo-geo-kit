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

- public maps every scoped canonical HTML path to literal visible text inside a single main landmark. seeds contains real entry paths. other holds directly linked same-origin 200 resources excluded from that graph. moves maps legacy paths to status and public path. errors and private map probes to exact denied or gone statuses. Plant a unique harmless canary in protected test records.
- robots is the expected ordered file by line. Compare it to a separately reviewed policy. This checks drift only. sitemap is a single plain XML urlset containing exactly this public set. Set null if inapplicable. Supply a separate validator for indexes, gzip, other formats, other hosts or partial lists.
- The supplied **strict profile** expects UTF-8 HTML, initial and hydrated answers, head description, HTML self-canonical, snippet eligibility, same-origin browser resources and no horizontal overflow at 390 pixels. Adapt assertions with fixtures for approved alternatives, including login redirects, client rendering, external asset hosts, delayed hydration, localized pages or optional descriptions. A mismatch is a test finding. Determine actual policy before changing a product.
- Browser checks sample a mobile-width Chromium context. Full mobile emulation, all CDN dependencies and real Google rendering are outside this test. Link traversal checks rendered internal paths against an explicit set. JSON parsing checks syntax only. The test checks common directives conservatively and cannot interpret all bot-specific combinations.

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

### Gate operation

Copy audit-template.json to an artifact named discovery-report.json. Supply exact commit, environment, inventory reference and scope_review evidence. Fill every ID according to standards.md. Example result values follow.

~~~json
{
  "D04":{"state":"PASS","evidence":"build-742/routes.json#public"},
  "D20":{"state":"NA","reason":"Only English is published in this build"},
  "D24":{"state":"UNKNOWN","ticket":"DOC-25"},
  "D18":{"state":"WAIVED","reason":"Temporary regression on guides","owner":"Web lead","approval":"approval-record-id","mitigation":"Defer embeds","expires":"2026-01-01"}
}
~~~

The expired waiver deliberately fails. Generate evidence in the candidate pipeline. Never commit a file claiming its own future commit hash. The supplied workflow fails closed until adapted. Add project-specific build, server readiness, supplemental tests and evidence assembly at the marked line. Bind reports to the current workflow SHA, reviewed manifest digest and environment in a trusted job. Upload redacted artifacts even on failure. Keep secrets out of PR jobs. Require the resulting status in branch and deployment protection. Rerun against the deployed origin in a protected job and retain distinct evidence. YAML alone cannot configure repository permissions. Exit zero means only that the implemented checks passed.

A release lead or existing policy authorizes exceptions. Record URL scope in reason, review ticket, mitigation, owner, expiry and rollback conditions. Validate the decision outside the editable report. Expired or missing approvals block. Reject bare checkmarks, placeholder text and stale evidence even if structurally accepted. Re-run the gate after fixes and on exception expiry.
