# Part one · Applying the standard

[rules.json](rules.json) is authoritative. Every object includes a condition, owner, priority, required action, procedure, observable test, failure response, exceptions and evidence keys resolved in [the register](source-register.md). A source supports the rationale. Project tests and gate severity are local decisions.

**Evidence.** OFFICIAL REQUIREMENT describes an eligibility or policy condition in the named service only. OFFICIAL RECOMMENDATION is provider guidance. ESTABLISHED ENGINEERING PRACTICE is a local control derived from the cited risks. EMPIRICALLY SUPPORTED is confined to a study's population and metric. EXPERIMENTAL needs an explicit consumer or hypothesis. UNVERIFIED cannot justify release claims. A recommendation can become a local gate without becoming a ranking factor.

**Scope resolution.** Create an inventory with host, environment, path pattern, concrete fixture, template, user state, language, source record, intended index status, preferred URL, expected status, inbound parent, required answer, evidence owner and change trigger. Map by intent, including pages produced at runtime. Evaluate every applicable rule on every matching row. Aggregate by worst result and link to per-row evidence. Record NA only when the condition is false across the release or a listed exception genuinely applies.

|Condition|Applies when|
|---|---|
|all|Every build, even a private application|
|public / utility / private / preview|Intended search destination / anonymously usable but excluded / restricted data or shell / nonproduction host|
|move / sitemap / schema|URL or domain change / published or planned sitemap / any structured markup or targeted feature|
|locale / media / commerce|Localized equivalent pages / meaningful assets / offer or inventory|
|answers / docs / markdown|Task or fact retrieval / versioned instructions / optional alternative delivery|
|claims / content / research|Public assertions / published content cohort / original findings|
|ai / policy / approval|AI visibility or restriction objective / unresolved rights decision / material claim needing authority|
|measurement|Live or planned observation, including access gaps|

**Release contract.** Critical stops rollout. High blocks readiness under this default policy. Medium and Low failures or unknowns require tickets with owner and due date. Scope omissions block. PASS requires dated evidence for this revision and environment. NA needs a rationale. WAIVED requires a dated authorized decision, affected URLs, reason, mitigation, responsible owner and UTC expiry. D01, D02, D25, D27, D30 and D34 cannot be waived in the supplied gate. Withhold unverified material or remove the risky feature and retest. Human rows are triggered only by unresolved decisions.

The evidence checker validates scope, recorded states, rule-specific files and SHA-256 digests. The verification field on each rule distinguishes partial automation, agent review and human responsibility. Every partially automated rule still needs review. Protect the release job and evidence store. Verify artifact integrity, approver authority and scope outside the JSON checker. Never let an agent self-authorize. A staging pass cannot be copied to production. Index selection, rankings, snippets, generative links and field data remain observations. Do not gate on positive outcomes outside the site's control.
