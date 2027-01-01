"""Terminal and HTML views of a finished report."""

from html import escape

SECTIONS = (
    ("SEO", "search engines"),
    ("AEO", "direct answers"),
    ("GEO", "generative AI"),
    ("Shared", "foundations"),
)
STATUS = {
    "pass": "Checked",
    "warning": "Advisory",
    "error": "Problem",
    "unchecked": "Not checked",
}


def count(n, word, many=None):
    return f"{n} {word if n == 1 else many or word + 's'}"


def headline(s):
    if not s["scan_completed"]:
        return "The scan could not finish"
    if s["errors"]:
        return count(s["errors"], "problem") + " to fix"
    if s["advisories"]:
        return "No errors, " + count(s["advisories"], "point") + " to review"
    return "No problems in the checks that ran"


def scope(s):
    return (
        f"{s['checks_passed']} of {count(s['checks_run'], 'check')} passed. "
        f"They cover parts of {s['rules_partially_checked']} of the "
        f"{s['rules_total']} rules. This is not a full review or a score."
    )


def stages(f):
    names = {"raw": "HTML source", "rendered": "rendered page"}
    return " and ".join(names[x] for x in f["stages"])


def as_text(d):
    s = d["summary"]
    lines = [headline(s), scope(s)]
    for f in d["findings"]:
        lines += [
            "",
            f"[{f['severity']}] {f['check']} ({f['rule']}, {f['discipline']})",
        ]
        lines.append(f"  Page:     {f['path']}")
        if f["observed"] is not None:
            lines.append(f"  Found:    {f['observed']}")
        if f["expected"]:
            lines.append(f"  Expected: {f['expected']}")
        lines.append(f"  Fix:      {f['fix']}")
        for page in f.get("pages", [])[1:6]:
            lines.append(f"            {page}")
    failed = {f["check"] for f in d["findings"]}
    many = d["mode"] == "crawl"
    passed = {}
    for c in d["checks"]:
        if c["status"] == "pass" and not (many and c["check"] in failed):
            passed.setdefault((c["rule"], c["check"]), "" if many else c["observed"])
    if passed:
        lines += ["", "Passed"]
        lines += [
            f"  {rule} {name}" + (f": {seen}" if seen else "")
            for (rule, name), seen in passed.items()
        ]
    if d["claims"]:
        lines += ["", "Claims to confirm (this tool cannot tell if they are true)"]
        lines += [
            f"  {c['path']}: {c['text']}"
            + (" [approved wording]" if c["matches_approved_fact"] else "")
            for c in d["claims"][:10]
        ]
        if len(d["claims"]) > 10:
            lines.append(
                f"  {len(d['claims']) - 10} more are in the JSON and HTML reports."
            )
    if d["notes"]:
        lines += ["", "Notes"]
        lines += [f"  {n['rule']} {n['text']}" for n in d["notes"]]
    skipped = [k for k, c in d["coverage"].items() if c["component"] == "unchecked"]
    lines += ["", "Not checked: " + ", ".join(skipped)]
    if d["mode"] != "profile":
        lines.append("To check more, run the init command to start a project profile.")
    return "\n".join(lines)


CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--card:#fff;--ink:#18212b;--soft:#55616e;
--line:#d9dee4;--red:#b3261e;--amber:#8a5300;--green:#1b6e3c}
@media(prefers-color-scheme:dark){:root{--bg:#12161b;--card:#1b2128;--ink:#e8ecf0;
--soft:#a3aeb9;--line:#323b45;--red:#ff9a92;--amber:#f0b95c;--green:#7fd6a0}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
main{max-width:860px;margin:auto;padding:40px 20px 64px}
h1{font-size:30px;line-height:1.2;margin:4px 0 12px}
h2{font-size:21px;margin:44px 0 12px}h3{font-size:17px;margin:0}
p{margin:0 0 10px}.soft{color:var(--soft)}a{color:inherit}
.target,dd,td{overflow-wrap:anywhere}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;
padding:16px 18px;margin:0 0 12px}
.top{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin-bottom:10px}
.sev{font-weight:600}.error{color:var(--red)}.warning{color:var(--amber)}
.pass{color:var(--green)}.unchecked{color:var(--soft)}
dl{display:grid;grid-template-columns:90px 1fr;gap:4px 12px;margin:0}
dt{color:var(--soft)}dd{margin:0;text-align:left}
.wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:15px}
th,td{text-align:left;vertical-align:top;padding:8px 12px 8px 0;
border-bottom:1px solid var(--line)}th{color:var(--soft);font-weight:500}
summary{cursor:pointer;font-weight:600;padding:10px 0}
li{margin-bottom:6px}
@media print{body{background:#fff}.card{break-inside:avoid}}
"""


def table(head, rows):
    # dir="auto" keeps the full stop of an Arabic sentence at its end.
    return (
        '<div class="wrap"><table><thead><tr>'
        + "".join(f"<th>{h}</th>" for h in head)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f'<td dir="auto">{c}</td>' for c in r) + "</tr>"
            for r in rows
        )
        + "</tbody></table></div>"
    )


def finding_card(f):
    pages = f.get("pages", [])
    rows = [("Pages" if len(pages) > 1 else "Page", ", ".join(pages) or f["path"])]
    if f["stages"] and len(f["stages"]) > 1:
        rows.append(("Seen in", stages(f)))
    if f["observed"] is not None:
        rows.append(("Found", f["observed"]))
    if f["expected"]:
        rows.append(("Expected", f["expected"]))
    rows += [("Fix", f["fix"]), ("Rule", f"{f['rule']}, {f['name']}")]
    title = f["check"][:1].upper() + f["check"][1:]
    return (
        f'<article class="card"><div class="top"><h3>{escape(title)}</h3>'
        f'<span class="sev {f["level"]}">{f["severity"]}</span>'
        f'<span class="soft">{f["discipline"]}</span></div><dl>'
        + "".join(f'<dt>{k}</dt><dd dir="auto">{escape(str(v))}</dd>' for k, v in rows)
        + "</dl></article>"
    )


def as_html(d):
    s = d["summary"]
    level = (
        "error"
        if s["errors"] or not s["scan_completed"]
        else "warning"
        if s["advisories"]
        else "pass"
    )
    out = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="robots" content="noindex">'
        f"<title>Audit of {escape(d['target'])}</title><style>{CSS}</style></head>"
        f'<body><main><p class="soft target">{escape(d["target"])}<br>'
        f"{escape(d['utc'].replace('T', ' ').replace('+00:00', ' UTC'))}</p>"
        f'<h1 class="{level}">{escape(headline(s))}</h1><p>{escape(scope(s))}</p>'
    ]
    if d["findings"]:
        out.append("<h2>What to fix or review</h2>")
        out += [finding_card(f) for f in d["findings"]]
    many = d["mode"] == "crawl"
    failed = {f["check"] for f in d["findings"]}
    passed = {}
    for c in d["checks"]:
        if c["status"] == "pass" and not (many and c["check"] in failed):
            page = "" if many else c["path"]
            passed.setdefault(
                (c["rule"], c["check"], page), None if many else c["observed"]
            )
    if passed:
        out.append("<h2>What passed</h2>")
        if many:
            out.append("<p>These passed on every crawled page they apply to.</p>")
            head = ("Check", "Rule")
            rows = [(escape(name), rule) for rule, name, _ in passed]
        else:
            head = ("Check", "Found", "Page", "Rule")
            rows = [
                (escape(name), escape(str(seen or "Yes")), escape(path), rule)
                for (rule, name, path), seen in passed.items()
            ]
        out.append(table(head, rows))
    if d["claims"]:
        out.append(
            "<h2>Claims to confirm</h2><p>These sentences state a price, number, ranking "
            "or promise. This tool cannot tell if they are true. Check each one against "
            "a source you trust.</p>"
        )
        out.append(
            table(
                ("Sentence", "Type", "Page", "Approved wording"),
                [
                    (
                        escape(c["text"]),
                        escape(", ".join(c["kinds"])),
                        escape(c["path"]),
                        "Yes" if c["matches_approved_fact"] else "No",
                    )
                    for c in d["claims"]
                ],
            )
        )
    if d["notes"]:
        out.append("<h2>Good to know</h2><ul>")
        out += [
            f'<li>{escape(n["text"])} <span class="soft">{n["rule"]}</span></li>'
            for n in d["notes"]
        ]
        out.append("</ul>")
    out.append("<h2>Coverage</h2><p>What this scan did and did not look at.</p>")
    for key, label in SECTIONS:
        rules = [(k, c) for k, c in d["coverage"].items() if c["discipline"] == key]
        done = sum(c["component"] != "unchecked" for _, c in rules)
        out.append(
            f"<details><summary>{key}: {label}, "
            f"{done} of {len(rules)} rules partly checked</summary>"
            + table(
                ("Rule", "What it asks", "Status", "Why"),
                [
                    (
                        k,
                        escape(c["name"]),
                        f'<span class="{c["component"]}">{STATUS[c["component"]]}</span>',
                        escape(c["reason"]),
                    )
                    for k, c in rules
                ],
            )
            + "</details>"
        )
    out.append(
        "<h2>Next step</h2><p>Fix the problems above and run the same command again. "
        + (
            "To check private pages, redirects, the sitemap and your own answers and "
            "facts, create a project profile. "
            if d["mode"] != "profile"
            else ""
        )
        + '<a href="https://github.com/omaralrai/seo-aeo-geo-kit/blob/main/docs/'
        'seo-aeo-geo/testing.md">Read the testing guide</a>.</p>'
        f'<p class="soft">Made with seo-aeo-geo-kit {d["tool_version"]}. Reports can '
        "name private pages, so share them with care.</p></main></body></html>"
    )
    return "".join(out)
