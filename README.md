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

You need [Git](https://git-scm.com/downloads), Python 3.10 or newer and pipx.

|System|Install pipx|
|---|---|
|Windows (PowerShell or CMD)|`py -m pip install --user pipx` then `py -m pipx ensurepath`|
|macOS|`brew install pipx` then `pipx ensurepath`|
|Debian or Ubuntu|`sudo apt install pipx` then `pipx ensurepath`|

Open a new terminal, then run this on a page you trust. The command is the same on every system.

~~~sh
pipx run --spec git+https://github.com/omaralrai/seo-aeo-geo-kit.git seo-aeo-geo-kit https://www.python.org/ --json audit.json --html audit.html
~~~

No account, API key, profile or Chromium is needed. Open `audit.html` to read the results. Give `audit.json` to a coding agent. Add `--links` to also request up to 50 links and images on the same site, and the page's other language versions there. Save results with these files. Windows PowerShell 5 garbles Arabic when it saves the printed text with `>`.

Each finding shows what was found, what was expected and how to fix it. The scan checks

- the response, HTTPS, title, description, main heading, canonical link and JSON-LD syntax
- indexing and snippet limits, in the page and in HTTP headers
- whether robots.txt lets Googlebot, Bingbot and OAI-SearchBot fetch this page, and what it says to AI training crawlers
- whether question headings have a complete, visible answer, and whether FAQ and price markup matches the page
- page language, mobile viewport, image alternatives, vague link text and pages with little text before JavaScript runs
- whether links to other language versions (hreflang) are full addresses and include this page and, with `--links`, whether those versions load and link back

It also lists sentences that state a price, number, ranking or promise. No script can tell whether those are true, so a person or agent must confirm them.

The checks for questions, answers that point elsewhere, claims and vague links read English and Modern Standard Arabic. In other languages they rely on signs such as question marks, currency symbols and percent signs. The Arabic word lists are in [arabic.py](tools/arabic.py). Corrections are welcome.

## Go further

The commands below use the short name. Install it once with `pipx install git+https://github.com/omaralrai/seo-aeo-geo-kit.git`.

|Goal|Command|
|---|---|
|Check up to 25 pages of a site|`seo-aeo-geo-kit https://example.com/ --crawl 25 --html site.html`|
|Write a starter profile|`seo-aeo-geo-kit init https://example.com/`|
|Audit a whole project in a browser|`seo-aeo-geo-kit audit discovery-profile.json --html audit.html`|
|Start a sheet for AI answers|`seo-aeo-geo-kit citations-template`|
|Score the answers you recorded|`seo-aeo-geo-kit citations ai-answers.csv --brand "Your brand" --domain example.com`|

The crawl stays on one site, follows robots.txt, waits between requests and skips addresses with parameters. It finds repeated titles, broken links and pages that only the sitemap mentions.

`init` records how the site is now, then lists what you must confirm. The audit needs a browser. Add it with `pipx inject seo-aeo-geo-kit playwright==1.58.0` and run `pipx run playwright==1.58.0 install chromium`. See the [testing guide](docs/seo-aeo-geo/testing.md).

`citations` never contacts an AI provider. You collect the answers, following the [measurement plan](docs/seo-aeo-geo/measurement-plan.md), and it counts mentions, links to your site and supported claims.

**Coverage** · 19 rules are partly automated across both modes, 13 rely on agent review and 2 need human decisions. No result certifies a whole rule. The evidence checker confirms that files are complete, dated and unaltered. It cannot prove that a review happened.

## See it find problems

[broken.html](examples/demo/broken.html) has deliberate mistakes and [fixed.html](examples/demo/fixed.html) corrects them. [weak-en.html](examples/demo/weak-en.html) and [weak-ar.html](examples/demo/weak-ar.html) are the same weak page in English and Arabic. From a checkout, serve them with `python -m http.server 8000 --bind 127.0.0.1 --directory examples/demo` and scan each with `--links`.

|Page|Problems|Advisories|Examples|
|---|---:|---:|---|
|broken.html|5|8|Empty title, invalid JSON-LD, broken link, missing image, conflicting canonical links|
|fixed.html|0|0||
|weak-en.html|0|5|Unanswered question, answer that points elsewhere, vague link, incomplete language links. Also lists four claims to confirm|
|weak-ar.html|0|5|The same findings and claims, in Arabic|

The self-test checks these numbers.

## Try it locally

From a checkout with Python 3.12 and an isolated environment, run

~~~sh
python -m pip install -r tools/requirements.txt
python -m playwright install chromium
python tools/selftest.py
~~~

The tests start a temporary loopback website and exercise healthy and deliberately broken cases. They require no search account. Passing them verifies the fixture only.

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
