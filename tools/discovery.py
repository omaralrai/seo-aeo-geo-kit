"""Anonymous single-page checks and explicit, trusted project audits."""

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree.ElementTree import ParseError

import requests
from bs4 import BeautifulSoup, NavigableString
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

root = Path(__file__).resolve().parents[1]
catalog = Path(__file__).with_name("policy") / "rules.json"
if not catalog.exists():
    catalog = root / "docs/seo-aeo-geo/rules.json"
rules = json.loads(catalog.read_bytes())
by_id = {r["id"]: r for r in rules}
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_url(url):
    u = urlsplit(url)
    if (
        u.scheme not in ("https", "http")
        or not u.hostname
        or u.username is not None
        or re.search(r"[\s\\]", url)
    ):
        raise ValueError("Expected HTTP(S) URL without credentials")
    return u


def read_response(url, limit=8_000_000):
    with requests.get(
        url,
        timeout=12,
        allow_redirects=False,
        stream=True,
        headers={"User-Agent": "DiscoveryKit/1.1"},
    ) as r:
        data = bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("response size limit")
        r._content = bytes(data)
        return r


class Report:
    def __init__(self, mode):
        self.data = {
            "mode": mode,
            "utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "findings": [],
            "checks": [],
            "observations": {},
        }

    def test(self, k, path, name, ok, fix, level="error"):
        item = {"rule": k, "path": path, "check": name}
        self.data["checks"].append(dict(**item, status="pass" if ok else level))
        if not ok:
            self.data["findings"].append(
                dict(
                    **item,
                    severity=by_id[k]["priority"] if level == "error" else "Advisory",
                    level=level,
                    fix=fix,
                )
            )

    def problem(self, k, p, name, fix):
        self.test(k, p, name, False, fix)

    def finish(self):
        for k, r in by_id.items():
            checks = [x["status"] for x in self.data["checks"] if x["rule"] == k]
            status = next(
                (s for s in ["error", "warning", "pass"] if s in checks), "unchecked"
            )
            self.data.setdefault("coverage", {})[k] = {
                "mode": r["verification"],
                "component": status,
            }
        self.data["passed"] = not any(
            x["level"] == "error" for x in self.data["findings"]
        )
        return self.data


def inspect_page(rep, p, url, body, headers, stage, profile, visible=None):
    doc = BeautifulSoup(body, "html.parser")

    def test(k, name, ok, fix, level="error"):
        rep.test(k, p, stage + " " + name, ok, fix, level)

    titles = doc.find_all("title")
    title = doc.title.get_text(strip=True) if doc.title else ""
    test("D15", "title", len(titles) == 1 and title, "Provide one informative title.")
    desc = doc.select('meta[name="description" i]')
    if desc or profile.get("require_description"):
        test(
            "D15",
            "description",
            len(desc) == 1 and desc[0].get("content", "").strip(),
            "Supply one useful summary or remove the optional empty tag.",
        )
    canon = [
        urljoin(url, x.get("href") or "")
        for x in doc.select('link[rel~="canonical" i]')
        if x.get("href")
    ]
    if profile or canon:
        test(
            "D08",
            "canonical",
            canon == [profile.get("canonical", {}).get(p, url)]
            if profile
            else len(canon) == 1 and urlsplit(canon[0]).scheme in ("http", "https"),
            "Check the preferred URL and conflicting declarations.",
            "error" if profile else "warning",
        )
    directives = " ".join(
        [headers.get("x-robots-tag", "")]
        + [
            m.get("content", "")
            for m in doc.select('meta[name="robots" i],meta[name="googlebot" i]')
        ]
    )
    test(
        "D06",
        "indexing",
        not re.search(r"\b(noindex|none)\b", directives, re.IGNORECASE),
        "Confirm indexing intent and review HTTP and HTML directives.",
        "error" if profile else "warning",
    )
    test(
        "D06",
        "preview",
        not re.search(r"\bnosnippet\b|max-snippet:\s*0\b", directives, re.IGNORECASE),
        "Confirm preview restrictions are intentional.",
        "error" if p in profile.get("snippet_targets", []) else "warning",
    )
    for i, tag in enumerate(doc.select('script[type="application/ld+json" i]')):
        try:
            json.loads(tag.get_text())
            ok = True
        except ValueError:
            ok = False
        test(
            "D19",
            f"JSON-LD {i + 1}",
            ok,
            "Repair JSON syntax and review visible facts.",
        )
    text = " ".join(doc.stripped_strings)
    if profile:
        test(
            "D14",
            "primary content",
            profile["public"][p] in text,
            "Expose the expected content before and after hydration.",
        )
        test(
            "D02",
            "private marker",
            profile["canary"] not in body,
            "Remove private data and isolate caches.",
        )
    for q in profile.get("answers", {}).get(p, []):
        h = next(
            (
                h
                for h in doc.select("h1,h2,h3,h4,h5,h6")
                if h.get_text(" ", strip=True) == q["heading"]
            ),
            None,
        )
        parts = []
        if h:
            for node in h.next_elements:
                if node is h:
                    continue
                if getattr(node, "name", None) in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                    break
                if (
                    type(node) is NavigableString
                    and h not in node.parents
                    and node.parent.name not in ("script", "style")
                ):
                    parts.append(str(node))
        passage = " ".join(" ".join(parts).split())
        test(
            "D22",
            "answer under " + q["heading"],
            h and q["terms"] and all(t and t in passage for t in q["terms"]),
            "Keep the answer and required qualifications together under this heading.",
        )
    for field, value in profile.get("facts", {}).get(p, {}).items():
        test(
            "D25",
            "approved fact " + field,
            value and value in (visible if visible is not None else text),
            "Reconcile this page with the approved fact ledger.",
        )
    rep.data["observations"][p + " " + stage] = {
        "headings": len(doc.select("h1,h2,h3,h4,h5,h6")),
        "structured_blocks": len(doc.select('script[type="application/ld+json" i]')),
        "canonical_count": len(canon),
    }
    return title, doc


def scan(url):
    rep = Report("single")
    for _ in range(6):
        u = valid_url(url)
        path = u.scheme + "://" + u.netloc + u.path
        try:
            r = read_response(url)
        except (requests.RequestException, ValueError) as e:
            rep.problem(
                "D04", path, type(e).__name__, "Check network, TLS and response size."
            )
            break
        if r.is_redirect:
            url = urljoin(url, r.headers["Location"])
            continue
        ok = (
            r.status_code == 200 and "html" in r.headers.get("Content-Type", "").lower()
        )
        rep.test(
            "D04",
            path,
            f"HTML status {r.status_code}",
            ok,
            "Provide a successful HTML URL.",
        )
        rep.test(
            "D17",
            path,
            "HTTPS",
            u.scheme == "https",
            "Serve the final page over HTTPS.",
        )
        if ok:
            inspect_page(
                rep,
                path,
                url,
                r.content.decode(
                    r.encoding
                    if r.encoding
                    and "charset" in r.headers.get("Content-Type", "").lower()
                    else "utf8",
                    "replace",
                ),
                r.headers,
                "raw",
                {},
            )
        break
    else:
        rep.problem("D10", path, "redirect limit", "Link directly to the destination.")
    return rep.finish()


def sitemap(rep, c, fetch):
    base = c["origin"]
    pending = [c["sitemap"]]
    seen = set()
    urls = []
    while pending and len(seen) < 100:
        p = pending.pop()
        if p in seen:
            rep.problem(
                "D13", p, "duplicate sitemap", "Remove cycles or repeated entries."
            )
            continue
        seen.add(p)
        r = fetch(p, "D13", 52428800)
        if r is None:
            continue
        try:
            tree = ET.fromstring(r.content)
            index = tree.tag == NS + "sitemapindex"
            if (
                r.status_code != 200
                or not (index or tree.tag == NS + "urlset")
                or not 0 < len(tree) <= 50000
            ):
                raise ValueError()
            for child in tree:
                loc = (child.findtext(NS + "loc") or "").strip()
                if not loc.startswith(base + "/") or child.tag != NS + (
                    "sitemap" if index else "url"
                ):
                    raise ValueError()
                if index:
                    pending.append(loc[len(base) :])
                else:
                    urls.append(loc)
        except (ValueError, ParseError, DefusedXmlException):
            rep.problem(
                "D13",
                p,
                "invalid sitemap",
                "Check XML, namespace, origin, status and entry count.",
            )
    rep.test(
        "D13",
        c["sitemap"],
        "inventory",
        not pending and sorted(urls) == sorted(base + p for p in c["public"]),
        "Match canonical inventory once across at most 100 sitemap files.",
    )


def browser_checks(rep, c, graph):
    from playwright.sync_api import Error as BrowserError
    from playwright.sync_api import sync_playwright

    base = c["origin"]
    allowed = {base, *c.get("asset_origins", [])}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for p, term in c["public"].items():
            ctx = b.new_context(
                viewport={"width": 390, "height": 844}, service_workers="block"
            )
            errors = []

            def handle(route):
                req = route.request
                u = urlsplit(req.url)
                origin = u.scheme + "://" + u.netloc
                if req.method in ("GET", "HEAD") and (
                    origin == base
                    or (
                        origin in allowed
                        and req.resource_type
                        in ("image", "script", "font", "stylesheet", "media")
                    )
                ):
                    route.continue_()
                else:
                    route.abort()

            ctx.route("**/*", handle)
            try:
                page = ctx.new_page()
                page.on("pageerror", lambda _, errors=errors: errors.append("JS"))
                page.on(
                    "console",
                    lambda m, errors=errors: (
                        errors.append("hydration")
                        if m.type == "error" and "hydrat" in m.text.lower()
                        else None
                    ),
                )
                res = page.goto(base + p, timeout=15000)
                if not res or page.url != base + p or res.status != 200:
                    rep.problem(
                        "D04", p, "browser status", "Check redirects and HTTP status."
                    )
                    continue
                try:
                    page.get_by_text(term, exact=False).first.wait_for(timeout=3000)
                except BrowserError:
                    rep.problem(
                        "D14", p, "visible answer", "Make the primary content visible."
                    )
                inspect_page(
                    rep,
                    p,
                    base + p,
                    page.content(),
                    res.headers,
                    "rendered",
                    c,
                    " ".join(page.locator("body").inner_text().split()),
                )
                rep.test(
                    "D14",
                    p,
                    "browser errors",
                    not errors,
                    "Investigate uncaught exceptions and hydration.",
                )
                rep.test(
                    "D16",
                    p,
                    "mobile width",
                    page.evaluate("document.documentElement.scrollWidth<=innerWidth"),
                    "Contain overflowing content.",
                )
                for href in page.locator("a[href]").evaluate_all(
                    "els=>els.map(e=>e.href)"
                ):
                    if href.startswith(base + "/"):
                        path = href.split("#")[0][len(base) :]
                        known = any(
                            path in c.get(k, [])
                            for k in ["public", "private", "moves", "other"]
                        )
                        rep.test(
                            "D12",
                            p,
                            "internal link " + path.split("?")[0],
                            known,
                            "Classify this link or repair its destination.",
                        )
                        if path in graph:
                            graph[p].add(path)
            except (BrowserError, ValueError, KeyError, TypeError) as e:
                rep.problem(
                    "D14", p, type(e).__name__, "Check browser rendering and resources."
                )
            finally:
                ctx.close()
        b.close()


def audit(c):
    rep = Report("profile")
    base = c["origin"]
    u = valid_url(base)
    if base != u.scheme + "://" + u.netloc or not (
        u.scheme == "https" or u.hostname in ("localhost", "127.0.0.1")
    ):
        raise ValueError("Invalid profile origin")
    targets = c["public"]
    if (
        not targets
        or not c["canary"]
        or not c["seeds"]
        or any(not term.strip() for term in targets.values())
        or any(
            set(c.get(key, {})) - set(targets)
            for key in ("facts", "answers", "canonical")
        )
        or not set(c.get("snippet_targets", [])) <= set(targets)
        or set(targets) & set(c["private"])
        or not set(c["seeds"]) <= set(targets)
    ):
        raise ValueError("Check targets, seeds and canary")

    def fetch(p, k, limit=8000000):
        if not p.startswith("/") or p.startswith("//") or re.search(r"[\\#\s]", p):
            raise ValueError("Unsafe profile path")
        try:
            return read_response(base + p, limit)
        except (requests.RequestException, ValueError) as e:
            rep.problem(k, p, type(e).__name__, "Check endpoint reachability and size.")

    for p, expected in c["private"].items():
        r = fetch(p, "D02")
        if r is None:
            continue
        if isinstance(expected, dict):
            ok = (
                r.status_code == expected["status"]
                and r.is_redirect
                and expected["login"].startswith("/")
                and urljoin(base + p, r.headers["Location"]) == base + expected["login"]
            )
        else:
            ok = expected in (401, 403, 404, 410) and r.status_code == expected
        rep.test(
            "D02",
            p,
            "anonymous boundary",
            ok,
            "Require denial or the configured login redirect.",
        )
        rep.test(
            "D02",
            p,
            "private marker",
            c["canary"] not in r.text + str(r.headers),
            "Stop exposure and inspect caches.",
        )
    for p, status in c.get("errors", {}).items():
        r = fetch(p, "D11")
        if r is not None:
            rep.test(
                "D11",
                p,
                "missing route",
                status in (404, 410) and r.status_code == status,
                "Return the agreed missing status.",
            )
    for p, (status, to) in c.get("moves", {}).items():
        r = fetch(p, "D10")
        if r is not None:
            rep.test(
                "D10",
                p,
                "redirect",
                r.is_redirect
                and status in (301, 302, 307, 308)
                and r.status_code == status
                and to in targets
                and urljoin(base + p, r.headers["Location"]) == base + to,
                "Redirect directly to the declared successor.",
            )
    if "robots" in c:
        r = fetch("/robots.txt", "D05")
        if r is not None:
            rep.test(
                "D05",
                "/robots.txt",
                "policy",
                r.status_code == 200
                and r.content.decode("utf8", "replace").splitlines() == c["robots"],
                "Reconcile with reviewed crawler groups.",
            )
    if c.get("sitemap"):
        sitemap(rep, c, fetch)
    titles = set()
    graph = {p: set() for p in targets}
    for p in targets:
        r = fetch(p, "D04")
        if r is None:
            continue
        rep.test(
            "D04",
            p,
            "public HTML",
            r.status_code == 200 and "html" in r.headers.get("Content-Type", ""),
            "Restore the public HTML response.",
        )
        try:
            title, _ = inspect_page(
                rep,
                p,
                base + p,
                r.content.decode("utf8", "replace"),
                r.headers,
                "raw",
                c,
            )
            rep.test(
                "D15",
                p,
                "unique title",
                title not in titles,
                "Differentiate page titles.",
            )
            titles.add(title)
        except (ValueError, KeyError, TypeError) as e:
            rep.problem("D14", p, type(e).__name__, "Review markup and profile data.")
    for p in c.get("other", []):
        r = fetch(p, "D12")
        if r is not None:
            rep.test(
                "D12",
                p,
                "linked page",
                r.status_code == 200,
                "Restore linked resource.",
            )
    try:
        browser_checks(rep, c, graph)
    except Exception as e:  # noqa: BLE001 - optional browser driver failures must preserve HTTP findings
        rep.problem(
            "D14",
            "browser",
            type(e).__name__,
            "Install the browser extra and Chromium.",
        )
    else:
        seen = set(c["seeds"])
        for _ in targets:
            seen.update(*(graph[x] for x in list(seen)))
        for p in targets:
            rep.test(
                "D12",
                p,
                "reachable",
                p in seen,
                "Add a direct link from a reachable public page.",
            )
    return rep.finish()


def gate(a, folder):
    """Validate evidence integrity. External review is still required."""
    if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", a["commit"]) or not all(
        a[k].strip() for k in ("environment", "inventory", "scope_review")
    ):
        raise ValueError("Missing release scope or full commit")
    if set(a["results"]) != set(by_id):
        raise ValueError("Rule set mismatch")
    issues = []
    for k, r in by_id.items():
        v = a["results"][k]
        try:
            state = v["state"]
            if state == "NA" and r["applicability"] != "all" and v["reason"].strip():
                continue
            if state == "PASS":
                ref = v["evidence"]
                file = (folder / ref["file"]).resolve()
                if not file.is_relative_to(folder.resolve()):
                    raise ValueError()
                raw = file.read_bytes()
                record = json.loads(raw)
                if (
                    digest(raw) == ref["sha256"]
                    and record["rule"] == k
                    and record["state"] == "PASS"
                    and all(
                        record[x] == a[x]
                        for x in ("commit", "environment", "inventory")
                    )
                    and all(
                        record[x].strip() for x in ("observed", "procedure", "reviewer")
                    )
                    and record["review_type"] == r["owner"]
                ):
                    continue
            if (
                state == "WAIVED"
                and k not in ("D01", "D02", "D25", "D27", "D30", "D34")
                and all(
                    v[x].strip() for x in ("approval", "reason", "mitigation", "owner")
                )
                and dt.date.fromisoformat(v["expires"])
                >= dt.datetime.now(dt.timezone.utc).date()
            ):
                continue
            if (
                state in ("FAIL", "UNKNOWN")
                and r["priority"] in ("Low", "Medium")
                and v["ticket"].strip()
            ):
                continue
        except (KeyError, ValueError, TypeError, AttributeError, OSError):
            pass
        issues.append(k)
    if issues:
        raise ValueError("Unresolved or invalid evidence: " + ", ".join(issues))


def output(data):
    lines = [
        f"{i['rule']} [{i['severity']}] {i['path']} - {i['check']}. {i['fix']}"
        for i in data["findings"]
    ]
    tested = [k for k, v in data["coverage"].items() if v["component"] != "unchecked"]
    lines.append(
        f"{len(data['checks'])} component checks | {len(lines)} findings | IDs checked: {', '.join(tested)}"
    )
    lines.append("Unchecked: " + ", ".join(k for k in by_id if k not in tested))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Scan one trusted URL, audit PROFILE, or gate REPORT"
    )
    parser.add_argument("target")
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--html", type=Path)
    args = parser.parse_args()
    try:
        if args.target in ("audit", "gate"):
            if not args.file:
                parser.error("Provide a JSON file")
            raw = args.file.read_bytes()
            config = json.loads(raw)
            if args.target == "gate":
                gate(config, args.file.parent)
                print(
                    "Evidence structure and digests validated. Verify scope and approval independently."
                )
                return 0
            data = audit(config)
            data["profile_sha256"] = digest(raw)
        else:
            if args.file:
                parser.error("Unexpected file argument")
            data = scan(args.target)
        summary = output(data)
        print(summary)
        if args.json:
            args.json.write_text(json.dumps(data, indent=2), encoding="utf8")
        if args.html:
            args.html.write_text(
                '<!doctype html><meta charset="utf-8"><title>Discovery checks</title><style>body{font:17px system-ui;margin:5%;color:#16344a}pre{white-space:pre-wrap;line-height:1.7}</style><h1>Discovery checks</h1><pre>'
                + html.escape(summary)
                + "</pre>",
                encoding="utf8",
            )
        return 0 if data["passed"] else 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
