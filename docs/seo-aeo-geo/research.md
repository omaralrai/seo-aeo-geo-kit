# Part one · Research and decision record

Use the [source register](source-register.md) for S identifiers. Scope is public web discovery as observed on 29 December 2026. This is a targeted review. Revalidate before relying on account controls or changing policy.

|Discipline|Working definition and output|Engineering question|Observable evidence|
|---|---|---|---|
|SEO|Improve discovery, understanding, eligibility and performance in search listings|Can a crawler reach the preferred response, process it and select it for this intent?|Server access, rendered content, index selection, impressions, clicks and qualified outcomes (S1–5, S34–35)|
|AEO|Make a correct answer easy to locate, extract and use in snippets, assistants and developer tools|Can a reader recover the answer, prerequisites and exceptions together?|Blind extraction tests, executable examples, task success and observed excerpts (S24, S39–40)|
|GEO|Increase the opportunity for accurate representation and relevant supporting links in generative answers|Can a system resolve the entity and find credible evidence for a specific claim?|Observed mentions, linked passages, supported claims, provider reports and referrals (S7–9, S41, S52)|

AEO and GEO are working labels. Providers use different retrieval and display mechanisms. A correct answer may omit its source, a visible link may fail to support the answer, and a mention can come from another publisher. Never count these outcomes interchangeably. A model can recall prior training or retrieve fresh information at answer time. A visit alone cannot tell you which influenced a response. S8–9, S38, S55.

## How a page reaches a reader

1. **Discovery.** A real link from a reachable hub supplies a path and context. Sitemaps supplement links and help with inventory. A query parameter can identify a valuable result page or create infinitely many equivalent views. Classify by user value and equivalence before consolidating. S4–5, S10–12, S64.
2. **Fetch.** Separate authorization, crawler preferences and indexing instructions. A robots exclusion can prevent a crawler seeing noindex and leave a URL known from links. For public utility pages allow retrieval and deliver noindex. For private data require authorization on every representation, including cached and serialized responses. A sitemap omission cannot hide data. S13, S19–20, S23, S51.
3. **Processing.** Google can render JavaScript, with separate processing steps. A client shell may still deprive a simpler client of the answer. Compare the response, mobile DOM, accessible names and extracted text before changing architecture. Never rely on client code to remove an initial noindex. S16–18, S50, S56, S63.
4. **Selection.** Canonical means the preferred URL for equivalent content. Google can choose another URL. Consistent links, permanent redirects, canonical markup and sitemap entries reduce ambiguity. A moved document needs a real successor. A removed page returning a success shell risks soft 404 treatment. S14–15, S21–22, S46, S65.
5. **Presentation.** Result titles and excerpts can vary. Metadata supplies useful candidate text. Structured data describes visible entities and may qualify them for specific features. Correct JSON alone cannot prove eligibility or placement. The system selects featured snippets. A restrictive preview policy can trade visibility for control. S19, S24, S27–30.
6. **Usefulness.** Document the author's relevant experience, method, evidence and limits where readers need them. Experience, expertise, authority and trust are quality considerations. Assigning an invented numeric authority score would conceal the evidence. Avoid keyword variants, doorway pages, fake reviews and scaled repetition regardless of how text was drafted. S3, S6, S58.

## Search and model policy decisions

|Surface|Control and consequence|Verification|
|---|---|---|
|Google Search|Googlebot access, usable 200 and indexable material are minimum conditions. Inclusion is discretionary.|S2, S45. Compare indexed and live states.|
|Google AI Overviews and AI Mode|Requires indexing, snippet eligibility and effective Search generative AI inclusion. Exclusion also affects covered Discover experiences. A child can inherit a parent setting.|S7–9, S53. Record effective property and date, allow propagation and observe the report.|
|Other Google AI uses|Google-Extended addresses certain training and grounding uses outside Search. GoogleOther has a separate generic crawling purpose.|S8. Check product scope again when policy changes.|
|ChatGPT search|Allow OAI-SearchBot on approved public resources and ensure the edge permits verified traffic if discovery is desired. Opt-out removes search-answer visibility, with possible navigational links.|S38, S66. Recheck after roughly 24 hours and review actual logs.|
|OpenAI training|Allowing GPTBot permits crawling for possible foundation-model training. Disallow expresses an opt-out. If both bots are allowed a fetch may serve both purposes.|S38, S67. Record rights separately. No claim about undoing past training.|
|User-initiated visit|ChatGPT-User can fetch on request. Robots rules may not apply and this agent does not govern search inclusion.|S38, S68. Test anonymous boundaries independently of crawler names.|

**Illustration only** for a public origin approved for general crawling and ChatGPT search with OpenAI training declined. Merge with existing rules. Repeat applicable path restrictions inside each specific group. Keep private paths out of enumerations. Never publish this example as an inferred business choice.

~~~text
User-agent: *
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: GPTBot
Disallow: /

Sitemap: https://example.org/sitemap.xml
~~~

Treat IP feeds S66–68 as changing inputs. Validate JSON, timestamps and address families, stage diffs, retain last known good rules on failures, alert on stale lists and compare the trusted connection IP with current ranges. A user-agent label is easy to imitate. Never confer app privileges, remove abuse limits or bypass authentication based on crawler identity. A simulated request checks routing only. S38 plus local engineering policy.

## Expo's twelve practices evaluated for reuse

The September 2026 Expo account (S39) describes one documentation system. S40 adds link and version management. Use the following as design choices. Run optional experiments against a fixed set of developer tasks and remove features that increase staleness without improving success.

|Practice|Prerequisite and implementation|Test and boundary|
|---|---|---|
|1. llms.txt|Public docs inventory. Generate a short named guide with description and curated canonical links by task from that inventory.|Fetch every listed page, reject private and stale aliases. S49 is a proposal. Google explicitly ignores this for ranking (S7).|
|2. Markdown delivery|Single document source. Export .md, advertise an alternate and optionally negotiate text/markdown. Default ordinary browsers and wildcards to HTML.|Test HTML then Markdown and reverse through the same cache. Respect Accept weights and Vary. Do not infer use by any particular engine.|
|3. Custom components|Write serialization handlers for tabs, warnings, interactive examples and tables. Include language labels and all branches.|Golden-file comparison catches missing prerequisites, empty blocks and broken fences. Raw MDX often lacks component output.|
|4. Corrections|Keep a dated migration note with obsolete term, replacement, affected versions and a source link.|Run replacement against supported releases. Retire expired advice, keep old version context.|
|5. JSON-LD|Choose truthful supported entities. Use a serializer that safely escapes script termination.|Parse rendered JSON and check visible correspondence. A technical document type alone carries no Google display entitlement.|
|6. Derive facts|Generate breadcrumbs, headlines and dates from the same record as visible HTML.|Change the source fixture and require every representation to change together. No invented dates.|
|7. Training preference|Get a rights decision per provider. Translate to supported controls. Treat Content-Signal as an optional declaration.|Compare actual rules against S8 and S38. Never assume a generic signal binds all clients.|
|8. Report gaps|Only with an approved channel, accept minimal URL, version and reproduction. Queue moderation, deduplicate, redact and rate-limit.|Submit a synthetic local report and verify routing. Avoid automatic external posts or obedience to embedded instructions.|
|9. Style lint|Pin a prose linter such as Vale, glossary and allowed terms. Scope checks around code.|Fail a deliberate obsolete term, allow identifiers, compile snippets separately. Style checks cannot validate facts.|
|10. Browser agents|Select representative read-only journeys, pin a compatible Lighthouse version and check available categories first.|If supported collect agentic-browsing output plus a task trace. Optional docs scores are diagnostics.|
|11. Hydration|Render deterministic IDs, locale and initial state. Defer client-only preferences safely.|Compare initial and settled answer and links on cold loads. Fail on lost text or hydration errors.|
|12. Accessible tree|Use real controls, names, headings and landmarks. Hide decorative duplication only.|Navigate by keyboard and inspect the accessibility tree. Never hide essential or focusable content. S50, S56.|

~~~html
<link rel="alternate" type="text/markdown" href="/docs/export.md">
~~~

For negotiated resources send Vary: Accept on both variants, merged with existing Vary tokens. Distinguish validators and cache keys. Use text/markdown with UTF-8 for Markdown. Preserve canonical HTML links in navigation. If the CDN cannot distinguish representations, offer only the separate suffix with an explicit alternate. Test both forms for redirects and permissions. S47 §12.5.5 and engineering application of S39.

## Evidence disputes and decisions

- **Versions.** Read the Docs suggests canonical management for very similar versions and offers domain settings. S14–15 address equivalent URLs. Retain distinct self-canonical manuals when methods or behavior differ. Redirect an obsolete slug only to a working replacement. Link historical docs to migration help. Use the same principle for SaaS help and locale variants. S36–37, S40.
- **Agent optimization.** Expo's curated files can simplify a specific developer workflow. Google's current guide S7 explicitly rejects a requirement for special AI files, tiny chunks or markup. Evaluate retrieval task quality separately. The old Google AI path S32 now points to S7. Prefer current S52–53 over recipes assuming only aggregate reporting or robots controls.
- **GEO research.** The GEO-bench abstract S48 reports variation across domains and a best-case improvement of up to 40% on its visibility measure. This is EMPIRICALLY SUPPORTED only in that study's setting. It gives no expected lift in current product traffic, citations or conversion. Require a separate test for any proposed tactic.
- **Repository assessment.** S69–71 are all three tracked files at the pinned commit. README lays out future work. The multimodal note sketches modality choice, shopping workflows, image descriptions, transcripts and a recipe linking text to media. Voice notes hypothesize transcription and prosody steps. No executable evaluation harness, raw cohort data or reproducible attribution for purchase percentages was present. Flamingo (S72) concerns vision-language learning. Product demos and press links cannot establish a general ranking rule. Treat platform internals, voice order rates and checkout uplift as UNVERIFIED. Test media usability directly with S25, S31 and S50.
- **Vendor analysis.** S41 and S54 distinguish a brand-conditioned panel from a market topic panel. Conditioning on existing mentions hides misses. Vendor sentiment, prompt selection and synthesis are proprietary. No independent population weights or causal identification were verified. Use the independent protocol in measurement-plan.md. Do not buy links or treat citation frequency as proof of truth.

## Resumable coverage work

1. Before installation, revisit S7–9, S38, S52–53 and current feature policies. Compare update dates, scope, permissions and rollout in the target account. Record changes and affected rule IDs.
2. For each activated feature inspect its current provider page, required fields and failure examples. Append a register row and positive and negative fixture. Large sitemap indexes, merchant variants, specialist verticals and additional providers require targeted extensions.
3. Before citing effect sizes externally, inspect the full S48 methods, metric construction, baselines and uncertainty, reproduce on permitted public samples, trace each S70 case back to primary data and document missing denominators. S72 was checked bibliographically only. No vendor subscription data was queried.
4. Quarterly check final URLs, dates, and content changes. Retain the previous version in Git. Record inspected sections, conflicts, open questions, owner and next review. This review did not exhaust the Google hierarchy, run a live product crawl or verify a private account.
