# SEO, AEO & GEO Kit

Free, open-source tools and guidance for developers who want public content to be discoverable, answers to be accurate and private application data to stay private. Use it in personal, community or commercial projects under the [MIT license](LICENSE).

**[Read the overview and copy the agent prompt](OVERVIEW.md)** · [Browse the sources](docs/seo-aeo-geo/source-register.md) · [Contribute](CONTRIBUTING.md)

| Goal | What the kit helps you check |
|---|---|
| Search engine optimization (SEO) | Can a crawler reach and interpret the intended public URL? |
| Answer engine optimization (AEO) | Can a reader extract a correct answer with its prerequisites and limits? |
| Generative engine optimization (GEO) | Can readers verify claims and measure mentions and supporting links separately? |

For example, an export guide should be easy to find, its sample should run, and the exported customer file should remain inaccessible to anonymous visitors. This kit translates decisions like these into 34 rules with evidence, owners and failure responses. It cannot guarantee rankings, recommendations or citations.

## Check one page

With pipx and Git installed, run this command on a trusted public URL. It installs from GitHub, with no profile, account or Chromium required.

~~~sh
pipx run --spec git+https://github.com/omaralrai/seo-aeo-geo-kit.git seo-aeo-geo-kit https://www.python.org/ --json audit.json --html audit.html
~~~

Already installed the checkout dependencies? Run `python tools/discovery.py https://www.python.org/`. Results list the rule ID, severity, page and suggested fix for each finding. The [profile audit](docs/seo-aeo-geo/testing.md) adds browser rendering, login boundaries, sitemap indexes, answer qualifications and approved product facts.

**Coverage** · 16 rules have automated components across both modes, 16 rely on agent review and 2 require human decisions. A successful scan does not certify any complete rule. The optional evidence checker verifies file integrity and scope. Reviewers still determine whether evidence supports a release.

## Before and after on public pages

On 29 December 2026 we passed each URL as the sole argument to the checkout CLI. Version 1.0 (571be15) required a mode and profile and stopped before fetching. Version 1.1 examined the returned HTML. Counts vary with page content.

| Page | 1.0 URL only | 1.1 checks | Findings | IDs checked |
|---|---|---:|---:|---|
| [Python](https://www.python.org/) | No scan | 7 | 0 | D04 D06 D15 D17 D19 |
| [W3C](https://www.w3.org/) | No scan | 6 | 0 | D04 D06 D15 D17 |
| [Python docs](https://docs.python.org/3/) | No scan | 7 | 0 | D04 D06 D08 D15 D17 |

These were individual page reads. No sites were modified. Zero findings says nothing about unchecked rules, search performance or AI visibility. The local suite below includes deliberately broken pages for testing failure reports.

## Try it locally

From a checkout with Python 3.12 and an isolated environment, run

~~~sh
python -m pip install -r tools/requirements.txt
python -m playwright install chromium
python tools/selftest.py
~~~

The tests start a temporary loopback website and exercise a healthy case plus deliberately broken cases. They require no search account. Passing them verifies the fixture only.

## Adopt it in a project

Give the whole folder to the coding agent at the project root. Ask it to integrate the standard into the existing repository, run the applicable checks and report evidence.

## Part one — AI execution

1. Preserve existing AGENTS.md, CLAUDE.md, tools and CI. Merge the supplied instructions and references, resolving conflicts explicitly. For a chat-based agent attach the bundle and use [AGENTS.md](AGENTS.md) as the entry prompt.
2. Read the [knowledge base](docs/seo-aeo-geo/research.md) and [source register](docs/seo-aeo-geo/source-register.md). Resolve scope with [standards](docs/seo-aeo-geo/standards.md) and [34 canonical rules](docs/seo-aeo-geo/rules.json).
3. Apply the [lifecycle playbook](docs/seo-aeo-geo/ai-playbook.md) and [project matrix and roadmap](docs/seo-aeo-geo/implementation-checklist.md). Build a project inventory and claim ledger in the authorized workspace.
4. Follow [testing](docs/seo-aeo-geo/testing.md). Run the fixture before adapting the audit. Generate a separate profile and report for each environment using [the sample](tools/profile.example.json) and [blank report](docs/seo-aeo-geo/audit-template.json). Copy the [example workflow](examples/discovery.yml) into .github/workflows/ only after wiring the build and evidence steps. Without those inputs it will intentionally fail.
5. Use the [monitoring plan](docs/seo-aeo-geo/measurement-plan.md) and [audit record](docs/seo-aeo-geo/audit-report.md). Store project evidence privately. Never ship internal reports as public site content.

**Universal files** are the instruction chain, research, register, rule definitions, decision procedure, lifecycle, manual and templates. Version changes centrally. **Project-specific inputs** include hosts, template and route inventories, authorization fixtures, intent and language, claims, budgets, permissions, policy decisions, metrics and reports. Adapt scripts, CI and selectors to the stack. Keep project overrides dated, scoped and linked to IDs. Do not fork an undocumented second policy.

## Part two — Human decisions

Use [the manual and task card](docs/seo-aeo-geo/human-actions.md) only when authority, private facts or personal participation are genuinely unavailable to the agent. No production account, live site or deployment was supplied for this edition.


## Sources and reuse

The [research notes](docs/seo-aeo-geo/research.md) explain how provider guidance, practitioner advice and experiments differ. The [73-entry register](docs/seo-aeo-geo/source-register.md) records URLs, review depth and unresolved questions, including aliases and partial checks.

Key references include [Google Search Central](https://developers.google.com/search/docs), [OpenAI crawlers](https://developers.openai.com/api/docs/bots), [Expo](https://expo.dev/blog/aeo-practices-to-make-your-documentation-ai-ready), [Read the Docs](https://docs.readthedocs.com/platform/latest/guides/technical-docs-seo-guide.html), [SISTRIX](https://www.sistrix.com/tutorials/geo/geo-analysis-with-ai-deep-dives/) and [kalyanikhona’s research repository](https://github.com/kalyanikhona/geo-advanced-research).

This is an independent community resource. The MIT license covers the project's original code and documentation to the extent the contributors have rights to grant. Keep the license notice with copies or substantial portions. Linked publications, trademarks and third-party dependencies retain their own terms. See [Google Developers site policies](https://developers.google.com/terms/site-policies) for reuse of Google materials.
