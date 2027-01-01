"""Anonymous single-page checks and explicit, trusted project audits."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree.ElementTree import ParseError

import requests
from bs4 import BeautifulSoup, NavigableString, Tag
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

if __package__:
    from . import arabic, citations
    from .answers import (
        check_answers,
        check_markup_matches,
        find_claims,
        other_numbers,
    )
    from .crawl import (
        Crawl,
        internal_links,
        is_challenge,
        origin_of,
        starter_profile,
    )
    from .crawl_policy import (
        SEARCH_BOTS,
        TRAINING_BOTS,
        allowed,
        encoded,
        header_directives,
        parse_robots,
        policy,
        rule_for,
    )
    from .render import as_html, as_text
else:
    import arabic
    import citations
    from answers import (
        check_answers,
        check_markup_matches,
        find_claims,
        other_numbers,
    )
    from crawl import (
        Crawl,
        internal_links,
        is_challenge,
        origin_of,
        starter_profile,
    )
    from crawl_policy import (
        SEARCH_BOTS,
        TRAINING_BOTS,
        allowed,
        encoded,
        header_directives,
        parse_robots,
        policy,
        rule_for,
    )
    from render import as_html, as_text

VERSION = "1.3.0"
root = Path(__file__).resolve().parents[1]
catalog = Path(__file__).with_name("policy") / "rules.json"
if not catalog.exists():
    catalog = root / "docs/seo-aeo-geo/rules.json"
rules = json.loads(catalog.read_bytes())
by_id = {r["id"]: r for r in rules}
MARK = "data-discovery-hidden"
INLINE = set(
    "a abbr b bdi bdo cite code data em font i kbd label mark q s samp small span "
    "strong sub sup time u var".split()
)
UNSEEN = {"head", "title", "script", "style", "template", "noscript"}
GENERIC_LINKS = {"click here", "here", "read more", "learn more", "more", "link"}
GENERIC_LINKS |= arabic.LINKS
LOOPBACK = ("localhost", "127.0.0.1", "::1")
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
        headers={"User-Agent": f"DiscoveryKit/{VERSION}"},
    ) as r:
        data = bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("response size limit")
        r._content = bytes(data)
        return r


def x_robots(response):
    """Keep repeated headers apart, since each may name a different crawler."""
    return response.raw.headers.getlist("X-Robots-Tag")


def safe_url(url):
    """Drop query values from reports because they can carry tokens."""
    return re.sub(r"\?.*", "?...", url, flags=re.DOTALL)


def short(value, size=160):
    if isinstance(value, str):
        value = " ".join(value.split())
        return value if len(value) <= size else value[: size - 3] + "..."
    return value


class Report:
    def __init__(self, mode, target=""):
        self.completed = True
        self.secret = None
        self.data = {
            "report_version": 2,
            "tool_version": VERSION,
            "mode": mode,
            "target": target,
            "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "summary": {},
            "findings": [],
            "notes": [],
            "checks": [],
            "claims": [],
            "observations": {},
        }

    def test(
        self,
        k,
        path,
        name,
        ok,
        fix,
        level="error",
        observed=None,
        expected=None,
        stage=None,
    ):
        item = {"rule": k, "path": path, "check": name, "stage": stage}
        item["status"] = "pass" if ok else level
        item["observed"] = short(observed)
        item["expected"] = expected
        self.data["checks"].append(item)
        if ok:
            return
        for f in self.data["findings"]:
            if (f["rule"], f["path"], f["check"]) == (k, path, name) and stage:
                if stage not in f["stages"]:
                    f["stages"].append(stage)
                    if f["observed"] != item["observed"]:
                        f["observed"] = f"{f['observed']} | {stage}: {item['observed']}"
                return
        self.data["findings"].append(
            {
                "rule": k,
                "name": by_id[k]["requirement"],
                "discipline": by_id[k]["discipline"],
                "path": path,
                "check": name,
                "severity": by_id[k]["priority"] if level == "error" else "Advisory",
                "level": level,
                "stages": [stage] if stage else [],
                "observed": item["observed"],
                "expected": expected,
                "fix": fix,
            }
        )

    def problem(self, k, p, name, fix, observed=None):
        self.test(k, p, name, False, fix, observed=observed)

    def note(self, k, path, text):
        """Record context that is neither a pass nor a failure."""
        item = {"rule": k, "path": path, "text": text}
        if item not in self.data["notes"]:
            self.data["notes"].append(item)

    def group_pages(self):
        """Report a problem shared by many pages once, with the list of pages."""
        merged = {}
        for f in self.data["findings"]:
            first = merged.setdefault((f["rule"], f["check"], f["level"], f["fix"]), f)
            first.setdefault("pages", []).append(f["path"])
        for f in merged.values():
            if len(f["pages"]) > 1:
                f["path"] = f"{len(f['pages'])} pages, first: {f['pages'][0]}"
        self.data["findings"] = list(merged.values())
        notes = {}
        for n in self.data["notes"]:
            first = notes.setdefault((n["rule"], n["text"]), dict(n, pages=[]))
            first["pages"].append(n["path"])
        for n in notes.values():
            if n["rule"] != "D01":
                many = len(n["pages"])
                n["text"] += f" ({many} {'page' if many == 1 else 'pages'})"
        self.data["notes"] = list(notes.values())

    def finish(self):
        coverage = {}
        for k, r in by_id.items():
            checks = [x["status"] for x in self.data["checks"] if x["rule"] == k]
            status = next(
                (s for s in ["error", "warning", "pass"] if s in checks), "unchecked"
            )
            mode = r["verification"]
            if status != "unchecked":
                reason = "Some parts checked. The rest of this rule still needs review."
            elif mode == "human":
                reason = "Needs a human decision."
            elif mode == "agent-reviewed":
                reason = "Needs review by an agent or person. Not automated."
            elif self.data["mode"] != "profile":
                reason = "Nothing to check here, or needs a project profile."
            else:
                reason = "Not configured in this profile, or could not run."
            coverage[k] = {
                "name": r["requirement"],
                "discipline": r["discipline"],
                "mode": mode,
                "component": status,
                "reason": reason,
            }
        self.data["coverage"] = coverage
        if self.data["mode"] == "crawl":
            self.group_pages()
        findings = self.data["findings"]
        order = ["Critical", "High", "Medium", "Low", "Advisory"]
        findings.sort(key=lambda f: order.index(f["severity"]))
        statuses = [x["status"] for x in self.data["checks"]]
        unchecked = sum(c["component"] == "unchecked" for c in coverage.values())
        self.data["summary"] = {
            "scan_completed": self.completed,
            "executed_checks_passed": self.completed and "error" not in statuses,
            "full_compliance_verified": False,
            "checks_passed": statuses.count("pass"),
            "checks_run": len(statuses),
            "errors": sum(f["level"] == "error" for f in findings),
            "advisories": sum(f["level"] == "warning" for f in findings),
            "rules_total": len(coverage),
            "rules_partially_checked": len(coverage) - unchecked,
            "rules_unchecked": unchecked,
        }
        if self.secret:
            # A leaked marker may sit inside a quoted title or claim.
            marker = json.dumps(self.secret)[1:-1]
            self.data = json.loads(
                json.dumps(self.data).replace(marker, "[private marker]")
            )
        return self.data


def is_unseen(node, marked):
    if any(a.name in UNSEEN for a in node.parents):
        return True
    if marked:
        return node.parent.has_attr(MARK)
    return any(
        a.has_attr("hidden")
        or re.search(
            r"display\s*:\s*none|visibility\s*:\s*hidden", a.get("style") or "", re.I
        )
        for a in node.parents
        if a.name != "[document]"
    )


def blocks_of(nodes, marked=False, include_hidden=False):
    """Text of each block as a reader sees it. Inline tags do not split phrases."""
    out = []
    previous = None
    for node in nodes:
        if isinstance(node, Tag):
            if node.name == "br" and out:
                out[-1] += " "
        elif type(node) is NavigableString:
            if is_unseen(node, marked) and not (
                include_hidden and not any(a.name in UNSEEN for a in node.parents)
            ):
                continue
            block = next(a for a in node.parents if a.name not in INLINE)
            if block is not previous:
                out.append("")
                previous = block
            out[-1] += str(node)
    return [t for t in (" ".join(x.split()) for x in out) if t]


def text_of(nodes, marked=False, include_hidden=False):
    return " ".join(blocks_of(nodes, marked, include_hidden))


def section(doc, heading):
    """Nodes between the named heading and the next heading."""
    headings = ["h1", "h2", "h3", "h4", "h5", "h6"]
    h = next(
        (
            h
            for h in doc.find_all(headings)
            if " ".join(h.get_text(" ").split()) == heading
        ),
        None,
    )
    nodes = []
    for node in h.next_elements if h else []:
        if getattr(node, "name", None) in headings:
            break
        if h not in node.parents:
            nodes.append(node)
    return nodes


def negated(phrase, text):
    """Spot wording such as 'never for <phrase>'. A hint, not a verdict."""
    for m in re.finditer(re.escape(phrase), text):
        before = re.split(r"[.!?;\u061f\u061b]", text[: m.start()])[-1].split()[-4:]
        if any(
            re.fullmatch(
                r"not|never|no|without|cannot|\w+n['\u2019]t|" + arabic.NEGATIVE,
                arabic.fold(w).strip(",\u060c"),
                re.I,
            )
            for w in before
        ):
            return short(" ".join(before) + " " + phrase)
    return None


def check_json_ld(test, tag, i):
    try:
        value = json.loads(tag.get_text())
    except ValueError as e:
        test(
            "D19",
            f"JSON-LD {i} syntax",
            False,
            "Repair the JSON. Trailing commas and comments are not allowed.",
            observed=str(e),
            expected="Valid JSON",
        )
        return
    test("D19", f"JSON-LD {i} syntax", True, "", observed="Valid JSON")
    items = value if isinstance(value, list) else [value]
    items = [
        y
        for x in items
        if isinstance(x, dict)
        for y in (x["@graph"] if isinstance(x.get("@graph"), list) else [x])
    ]
    types = [str(x.get("@type")) for x in items if isinstance(x, dict) and "@type" in x]
    test(
        "D19",
        f"JSON-LD {i} type",
        types,
        "Add @type, or remove the block if it describes nothing.",
        "warning",
        observed=", ".join(types) or "No @type",
        expected="At least one @type. Whether the type exists is not checked.",
    )


def check_canonical(rep, test, p, url, canon, profile):
    shown = ", ".join(safe_url(x) for x in canon) or "None"
    if profile:
        want = profile.get("canonical", {}).get(p, url)
        test(
            "D08",
            "canonical link",
            canon == [want],
            "Declare exactly one canonical link to the preferred URL.",
            observed=shown,
            expected=safe_url(want),
        )
        return
    if not canon:
        rep.note(
            "D08",
            p,
            "No canonical link in the HTML. That is fine for a page with one URL. "
            "Add one if the page is reachable with parameters or at several addresses.",
        )
        return

    def same_page(x):
        u = urlsplit(x)
        path = re.sub(r"/index\.html?$", "/", encoded(u.path or "/"))
        return u.scheme, u.netloc.lower(), path

    valid = len(canon) == 1 and urlsplit(canon[0]).scheme in ("http", "https")
    test(
        "D08",
        "canonical link",
        valid,
        "Keep one canonical link with a valid URL.",
        "warning",
        observed=shown,
        expected="One HTTP(S) URL",
    )
    if valid:
        test(
            "D08",
            "canonical target",
            same_page(canon[0]) == same_page(url),
            "Confirm this page should defer to the other URL.",
            "warning",
            observed=shown,
            expected="This page, unless it is a deliberate duplicate",
        )


def inspect_page(rep, p, url, body, robots_headers, stage, profile, marked=None):
    doc = BeautifulSoup(body, "html.parser")
    rep.secret = profile.get("canary")

    def test(k, name, ok, fix, level="error", observed=None, expected=None):
        rep.test(k, p, name, bool(ok), fix, level, observed, expected, stage)

    # SVG icons carry their own <title>, and the <head> tag itself is optional.
    titles = [t for t in doc.find_all("title") if not t.find_parent("svg")]
    title = titles[0].get_text(strip=True) if titles else ""
    test(
        "D15",
        "page title",
        len(titles) == 1 and title,
        "Provide one informative title.",
        observed="No title tag"
        if not titles
        else f"{len(titles)} title tags"
        if len(titles) > 1
        else title or "The title tag is empty",
        expected="One non-empty title",
    )
    desc = doc.select('meta[name="description" i]')
    if desc or profile.get("require_description"):
        content = (desc[0].get("content") or "").strip() if desc else ""
        test(
            "D15",
            "meta description",
            len(desc) == 1 and content,
            "Supply one useful summary, or remove the empty tag.",
            observed=f"{len(desc)} description tags"
            if len(desc) > 1
            else content or "No description text",
            expected="One non-empty summary",
        )
    else:
        rep.note(
            "D15",
            p,
            "No meta description. Optional: search engines can write their own.",
        )
    check_canonical(
        rep,
        test,
        p,
        url,
        [
            urljoin(url, x["href"])
            for x in doc.select('link[rel~="canonical" i]')
            if x.get("href")
        ],
        profile,
    )
    directives = header_directives(robots_headers) + [
        part.strip().lower()
        for m in doc.select('meta[name="robots" i],meta[name="googlebot" i]')
        for part in (m.get("content") or "").split(",")
    ]
    shown = ", ".join(directives) or "No restrictions"
    test(
        "D06",
        "search indexing",
        not {"noindex", "none"} & set(directives),
        "Remove noindex if this page should appear in search.",
        "error" if profile else "warning",
        shown,
        "No noindex or none",
    )
    test(
        "D06",
        "search snippets",
        not any(re.fullmatch(r"nosnippet|max-snippet:\s*0", d) for d in directives),
        "Remove the snippet limit if search answers may quote this page.",
        "error" if p in profile.get("snippet_targets", []) else "warning",
        shown,
        "No nosnippet or max-snippet:0",
    )
    for i, tag in enumerate(doc.select('script[type="application/ld+json" i]'), 1):
        check_json_ld(test, tag, i)
    check_structure(test, doc, url)

    everything = text_of(doc.descendants, include_hidden=True)
    view = BeautifulSoup(marked, "html.parser") if marked else doc
    blocks = blocks_of(view.descendants, bool(marked))
    seen = " ".join(blocks)
    check_answers(
        test,
        lambda k, text: rep.note(k, p, text),
        view,
        lambda nodes: text_of(nodes, bool(marked)),
    )
    check_markup_matches(test, doc, everything)
    approved = [
        " ".join(v.split())
        for facts in profile.get("facts", {}).values()
        for v in facts.values()
    ]
    for fact in dict.fromkeys(approved):
        different = other_numbers(fact, seen)
        if different or fact in seen:
            test(
                "D25",
                "same numbers as approved: " + short(fact, 60),
                not different,
                "Correct the number here, or confirm that it describes something else.",
                "warning",
                different[0] if different else "Same numbers",
                fact,
            )
    known = {c["text"] for c in rep.data["claims"]}
    rep.data["claims"] += [
        dict(c, path=p) for c in find_claims(blocks, approved) if c["text"] not in known
    ]
    if profile:
        term = " ".join(profile["public"][p].split())
        test(
            "D14",
            "primary content",
            term in everything,
            "Expose the expected content before and after JavaScript runs.",
            observed="Present" if term in everything else "Missing",
            expected=term,
        )
        leaked = profile["canary"] in body
        test(
            "D02",
            "private marker",
            not leaked,
            "Remove private data and isolate caches.",
            observed="Marker found in the page source" if leaked else "Not found",
            expected="Marker absent",
        )
    elif any(
        re.search(r"^$|javascript|^module$", x.get("type") or "", re.I)
        for x in doc.find_all("script")
    ):
        test(
            "D14",
            "content without JavaScript",
            len(seen) >= 200,
            "Send the main content in the HTML. Some crawlers do not run JavaScript.",
            "warning",
            f"{len(seen)} characters of visible text",
            "At least 200 characters",
        )

    def phrase(k, name, value, text, hidden_text, fix):
        value = " ".join(value.split())
        found = value in text
        test(
            k,
            name,
            found,
            fix,
            observed="Visible"
            if found
            else "Present but hidden from readers"
            if value in hidden_text
            else "Missing",
            expected=value,
        )
        conflict = negated(value, text) if found else None
        if conflict:
            test(
                k,
                name + " wording",
                False,
                "Read the sentence. It may say the opposite of the approved phrase.",
                "warning",
                conflict,
                value,
            )

    for q in profile.get("answers", {}).get(p, []):
        nodes = section(view, q["heading"])
        for t in q["terms"]:
            phrase(
                "D22",
                f"answer under '{q['heading']}': {short(t, 60)}",
                t,
                text_of(nodes, bool(marked)),
                text_of(nodes, include_hidden=True),
                "Keep the answer and its conditions visible under this heading.",
            )
    for field, value in profile.get("facts", {}).get(p, {}).items():
        phrase(
            "D25",
            "approved fact: " + field,
            value,
            seen,
            everything,
            "Reconcile this page with the approved fact list.",
        )
    for value in profile.get("forbidden", {}).get(p, []):
        value = " ".join(value.split())
        test(
            "D25",
            "forbidden claim: " + short(value, 60),
            value.lower() not in everything.lower(),
            "Remove or correct this claim.",
            observed="Found" if value.lower() in everything.lower() else "Not found",
            expected="Absent",
        )
    if profile.get("facts") or profile.get("answers"):
        rep.note(
            "D25", p, "Phrase checks cannot judge meaning or truth. Review the wording."
        )
    rep.data["observations"][p + " " + stage] = {
        "headings": len(doc.select("h1,h2,h3,h4,h5,h6")),
        "structured_blocks": len(doc.select('script[type="application/ld+json" i]')),
        "canonical_count": len(doc.select('link[rel~="canonical" i][href]')),
        "visible_characters": len(seen),
    }
    return title, doc


def check_structure(test, doc, url):
    """Advisory markup checks. None of these alone decides search visibility."""
    h1 = [text_of(h.descendants, include_hidden=True) for h in doc.find_all("h1")]
    test(
        "D15",
        "main heading",
        any(h1) or doc.select("h1 img[alt]:not([alt=''])"),
        "Add a main heading that says what the page is about.",
        "warning",
        next((h for h in h1 if h), "No h1 text"),
        "A descriptive h1",
    )
    lang = (doc.html.get("lang") or "").strip() if doc.html else ""
    test(
        "D16",
        "page language",
        lang,
        'Set the language, for example <html lang="en">.',
        "warning",
        lang or "No lang attribute",
        "A language code",
    )
    viewport = doc.select_one('meta[name="viewport" i]')
    test(
        "D16",
        "mobile viewport",
        viewport and "width" in (viewport.get("content") or ""),
        'Add <meta name="viewport" content="width=device-width, initial-scale=1">.',
        "warning",
        (viewport.get("content") or "Empty") if viewport else "No viewport tag",
        "width=device-width",
    )
    images = doc.find_all("img")
    if images:
        missing = [
            i
            for i in images
            if not i.has_attr("alt") and i.get("aria-hidden") != "true"
        ]
        test(
            "D21",
            "image alternatives",
            not missing,
            'Describe each image in alt, or use alt="" when it is decorative.',
            "warning",
            f"{len(missing)} of {len(images)} images have no alt attribute"
            + (
                f", first: {safe_url(missing[0].get('src') or '?')[:80]}"
                if missing
                else ""
            ),
            "An alt attribute on every image",
        )
    links = doc.select("a[href]")
    if links:
        vague = [
            a
            for a in links
            if not a.get("aria-label")
            and arabic.fold(a.get_text(" ", strip=True))
            .lower()
            .strip(".\u2026<>\u00ab\u00bb\u2190\u2192 ")
            in GENERIC_LINKS
        ]
        test(
            "D12",
            "descriptive links",
            not vague,
            "Name the destination in the link text.",
            "warning",
            f"{len(vague)} of {len(links)} links use generic text",
            "Link text that makes sense alone",
        )
    if urlsplit(url).scheme == "https":
        insecure = [
            x
            for x in doc.select(
                'script[src^="http:"],img[src^="http:"],iframe[src^="http:"],'
                'link[rel~="stylesheet"][href^="http:"]'
            )
        ]
        test(
            "D17",
            "secure resources",
            not insecure,
            "Load every resource over HTTPS.",
            "warning",
            f"{len(insecure)} resources use http://",
            "None",
        )


def fetch_robots(origin):
    """Return (parsed groups or None when unknown, description, raw text)."""
    url = origin + "/robots.txt"
    try:
        for _ in range(6):
            r = read_response(url, 1_000_000)
            if not r.is_redirect:
                break
            url = urljoin(url, r.headers["Location"])
            valid_url(url)
    except (requests.RequestException, ValueError) as e:
        return None, f"could not be read ({type(e).__name__})", ""
    if r.status_code == 200:
        text = r.content.decode("utf8", "replace")
        return parse_robots(text), "found", text
    if 400 <= r.status_code < 500 and r.status_code != 429:
        return {}, f"returned {r.status_code}, so crawling is unrestricted", ""
    return None, f"returned {r.status_code}, so crawlers may pause", ""


def check_https(rep, path, u):
    if u.hostname in LOOPBACK:
        rep.note(
            "D17", path, "HTTPS not checked on a local address. Check it when live."
        )
        return
    rep.test(
        "D17",
        path,
        "HTTPS",
        u.scheme == "https",
        "Serve the final page over HTTPS.",
        observed=u.scheme,
        expected="https",
    )


def check_links(rep, path, url, doc, limit=50):
    """Request same-site links and images once. Only 404 and 410 count as broken."""
    u = urlsplit(url)
    base = u.scheme + "://" + u.netloc
    targets = {}
    for tag, attr, k in (("a", "href", "D12"), ("img", "src", "D21")):
        for x in doc.find_all(tag):
            target = urljoin(url, (x.get(attr) or "").strip()).split("#")[0]
            if target.startswith(base + "/") and target != url.split("#")[0]:
                targets.setdefault(target, k)
    for target, k in list(targets.items())[:limit]:
        name = ("linked page " if k == "D12" else "image ") + safe_url(target)
        try:
            with requests.get(
                target,
                timeout=12,
                stream=True,
                headers={"User-Agent": f"DiscoveryKit/{VERSION}"},
            ) as r:
                status = r.status_code
        except requests.RequestException as e:
            rep.note(k, path, f"{name} could not be checked ({type(e).__name__}).")
            continue
        if status >= 400 and status not in (404, 410):
            rep.note(k, path, f"{name} returned {status}. Check it by hand.")
            continue
        rep.test(
            k,
            path,
            name,
            status < 400,
            "Fix the address, restore the file or remove the reference.",
            observed=f"HTTP {status}",
            expected="A working address",
        )
    if len(targets) > limit:
        rep.note("D12", path, f"Checked {limit} of {len(targets)} links and images.")


def whole_address(url, href=""):
    """The address a link leads to, without its fragment. None when it is not valid."""
    try:
        u = urlsplit(urljoin(url, href.strip()))
    except ValueError:
        return None
    return u._replace(
        netloc=u.netloc.lower(),
        path=encoded(u.path or "/"),
        query=encoded(u.query),
        fragment="",
    ).geturl()


def language_links(doc, url):
    """Addresses of the page's language versions, each with its hreflang codes."""
    out = {}
    for x in doc.select('link[rel~="alternate" i][hreflang][href]'):
        target = whole_address(url, x["href"])
        out.setdefault(target, set()).add(x["hreflang"].strip().lower())
    out.pop(None, None)
    return out


def check_languages(rep, path, url, doc, read, hint="", limit=50):
    """Each version should list itself, load and link back. read(url) returns the
    status and the page, or None for a page that was not opened."""

    def test(name, ok, fix, bad, good, expected, level="warning"):
        rep.test("D20", path, name, ok, fix, level, good if ok else bad, expected)

    written = [
        x["href"].strip()
        for x in doc.select('link[rel~="alternate" i][hreflang][href]')
    ]
    if not written:
        return
    partial = [x for x in written if not re.match(r"https?://[^\s/\[]", x, re.I)]
    test(
        "language links are full addresses",
        not partial,
        "Write the whole address in every hreflang link, starting with https://.",
        f"Not a full address: {safe_url(partial[0])}" if partial else "",
        f"Checked {len(written)}",
        "Addresses such as https://example.com/ar",
    )
    links = language_links(doc, url)
    canon = doc.select_one('link[rel~="canonical" i][href]')
    own = {whole_address(url), whole_address(url, canon["href"] if canon else "")}
    test(
        "language links include this page",
        bool(own & links.keys()),
        "Add an hreflang link from this page to itself.",
        f"Only other addresses, such as {safe_url(min(links))}" if links else "None",
        "This page is listed",
        "This page and every other version",
    )
    others = sorted(links.keys() - own)
    known = {x: read(x) for x in others[:limit]}
    known = {
        x: (status, page)
        for x, (status, page) in known.items()
        if status in (200, 301, 302, 303, 307, 308, 404, 410)
    }
    if len(known) < len(others):
        rep.note(
            "D20",
            path,
            f"Language versions not opened: {len(others) - len(known)} of "
            f"{len(others)}. Whether they load and link back is unknown.{hint}",
        )
    # A default address may send visitors on to their own language.
    known = {
        x: (status, page)
        for x, (status, page) in known.items()
        if links[x] != {"x-default"} or not 300 <= status < 400
    }
    if not known:
        return
    broken = [(x, status) for x, (status, _) in known.items() if status != 200]
    test(
        "language versions load",
        not broken,
        "Link to the final address of a working page, or remove the hreflang link.",
        f"HTTP {broken[0][1]} at {safe_url(broken[0][0])}" if broken else "",
        f"Opened {len(known)}",
        "HTTP 200 at every address",
        "error" if any(status >= 400 for _, status in broken) else "warning",
    )
    loaded = {x: page for x, (status, page) in known.items() if status == 200}
    silent = [x for x, page in loaded.items() if not own & language_links(page, x).keys()]
    if loaded:
        test(
            "language versions link back",
            not silent,
            "Add an hreflang link back to this page. Google ignores one-way links.",
            f"No link back from {safe_url(silent[0])}" if silent else "",
            f"Checked {len(loaded)}",
            "Every version links to every other version",
        )


def scan(url, links=False):
    rep = Report("single", safe_url(url))

    def read(target):
        if not links or origin_of(target) != origin_of(url):
            return None, None
        try:
            r = read_response(target)
        except (requests.RequestException, ValueError):
            return None, None
        return r.status_code, BeautifulSoup(
            r.content.decode("utf8", "replace"), "html.parser"
        )

    for _ in range(6):
        u = valid_url(url)
        path = u.scheme + "://" + u.netloc + u.path
        try:
            r = read_response(url)
        except (requests.RequestException, ValueError) as e:
            rep.completed = False
            rep.problem(
                "D04",
                path,
                "page response",
                "Check the address, network, TLS certificate and response size.",
                type(e).__name__,
            )
            break
        if r.is_redirect:
            url = urljoin(url, r.headers["Location"])
            continue
        kind = r.headers.get("Content-Type", "")
        ok = r.status_code == 200 and "html" in kind.lower()
        refused = r.status_code in (401, 403, 429, 503)
        rep.test(
            "D04",
            path,
            "page response",
            ok,
            "The site may be refusing automated requests. Open the page in a browser "
            "before treating it as broken."
            if refused
            else "Return HTTP 200 with HTML at this address.",
            "warning" if refused else "error",
            f"HTTP {r.status_code}, {kind or 'no content type'}",
            "HTTP 200, text/html",
        )
        check_https(rep, path, u)
        if not ok:
            rep.completed = False
            break
        encoding = r.encoding if "charset" in kind.lower() else None
        try:
            body = r.content.decode(encoding or "utf8", "replace")
        except LookupError:
            body = r.content.decode("utf8", "replace")
        if is_challenge(BeautifulSoup(body, "html.parser")):
            rep.completed = False
            rep.test(
                "D04",
                path,
                "real page received",
                False,
                "The site sent a bot check instead of the page. Scan a local or staging "
                "copy, or allow this tool if the site is yours.",
                "warning",
                "Bot check page",
                "The page visitors see",
            )
            break
        _, doc = inspect_page(rep, path, url, body, x_robots(r), "raw", {})
        groups, state, _ = fetch_robots(u.scheme + "://" + u.netloc)
        if groups is None:
            rep.note("D05", path, f"robots.txt {state}. Crawler access is unknown.")
        else:
            target = (u.path or "/") + ("?" + u.query if u.query else "")
            for bot in SEARCH_BOTS:
                can = allowed(groups, bot, target)
                rep.test(
                    rule_for(bot),
                    path,
                    f"{bot} access",
                    can,
                    f"Allow {bot} in robots.txt if this page should appear in its search.",
                    "warning",
                    "Allowed" if can else "Blocked by robots.txt",
                    "Allowed, unless blocking is deliberate",
                )
            for bot in TRAINING_BOTS:
                can = allowed(groups, bot, target)
                rep.note(
                    "D26",
                    path,
                    f"{bot} (AI training use) is {'allowed' if can else 'blocked'}. "
                    "Either can be right. It is your decision.",
                )
        hint = "" if links else " Add --links to open those on this site."
        check_languages(rep, path, url, doc, read, hint)
        if links:
            check_links(rep, path, url, doc)
        break
    else:
        rep.completed = False
        rep.problem("D10", path, "redirect limit", "Link directly to the destination.")
    return rep.finish()


def sitemap_paths(base, limit):
    """Same-site paths in /sitemap.xml, following one level of index files."""
    out = []
    pending = [base + "/sitemap.xml"]
    for _ in range(10):
        if not pending or len(out) >= limit:
            break
        url = pending.pop(0)
        try:
            r = read_response(url, 52428800)
            tree = ET.fromstring(r.content) if r.status_code == 200 else []
        except (
            requests.RequestException,
            ValueError,
            ParseError,
            DefusedXmlException,
        ):
            continue
        for child in tree:
            loc = (child.findtext(NS + "loc") or "").strip()
            if not loc.startswith(base + "/") or re.search(r"[\s\\#]", loc):
                continue
            if child.tag == NS + "sitemap":
                pending.append(loc)
            else:
                out.append(loc[len(base) :])
    return out


def visit(url, limit):
    """Resolve the start address, then collect pages politely."""
    if not 1 <= limit <= 500:
        raise ValueError("The page limit must be from 1 to 500")
    for _ in range(6):
        valid_url(url)
        r = read_response(url)
        if not r.is_redirect:
            break
        url = urljoin(url, r.headers["Location"])
    else:
        raise ValueError("Too many redirects from the start address")
    base = origin_of(url)
    groups, state, text = fetch_robots(base)
    if groups is None:
        raise ValueError(f"robots.txt {state}, so the crawl did not start")
    listed = sitemap_paths(base, limit)
    crawl = Crawl(read_response, lambda p: allowed(groups, "DiscoveryKit", p), limit)
    crawl.run(url, listed)
    return base, urlsplit(url).path or "/", groups, text, listed, crawl


def crawl_site(url, limit):
    base, start, groups, _, listed, crawl = visit(url, limit)
    rep = Report("crawl", safe_url(url))
    check_https(rep, base, urlsplit(base))
    if not crawl.pages:
        rep.completed = False
        status = crawl.failed.get(start, "blocked by robots.txt")
        rep.problem(
            "D04", base + start, "page response", "Start from a public page.", status
        )
    titles, descriptions = {}, {}
    opened = {p: (200, doc) for p, (_, doc) in crawl.pages.items()}
    opened |= {p: (status, None) for p, (status, _) in crawl.redirects.items()}
    opened |= {p: (status, None) for p, status in crawl.failed.items()}
    opened = {whole_address(base + p): found for p, found in opened.items()}
    for path, (r, doc) in crawl.pages.items():
        rep.test("D04", path, "page response", True, "", observed="HTTP 200")
        title, _ = inspect_page(
            rep,
            path,
            base + path,
            r.content.decode("utf8", "replace"),
            x_robots(r),
            "raw",
            {},
        )
        check_languages(
            rep, path, base + path, doc, lambda x: opened.get(x, (None, None))
        )
        meta = doc.select_one('meta[name="description" i]')
        description = " ".join(((meta.get("content") if meta else "") or "").split())
        for name, value, seen in (
            ("title is unique", title, titles),
            ("description is unique", description, descriptions),
        ):
            if value:
                rep.test(
                    "D15",
                    path,
                    name,
                    value not in seen,
                    "Describe what is different about each page.",
                    "warning",
                    f"{short(value, 80)} (also on {seen[value]})"
                    if value in seen
                    else value,
                    "Not used by another crawled page",
                )
                seen.setdefault(value, path)
        for bot in SEARCH_BOTS:
            can = allowed(groups, bot, path)
            rep.test(
                rule_for(bot),
                path,
                f"{bot} access",
                can,
                f"Allow {bot} in robots.txt if these pages should appear in its search.",
                "warning",
                "Allowed" if can else "Blocked by robots.txt",
                "Allowed, unless blocking is deliberate",
            )
    for path, status in crawl.failed.items():
        source = crawl.linked_from.get(path)
        if path == start and not crawl.pages:
            continue
        if status in (404, 410):
            rep.test(
                "D12" if source else "D13",
                path,
                "linked page works" if source else "sitemap page works",
                False,
                "Fix the address, restore the page or remove the link.",
                observed=f"HTTP {status}, from {source or 'the sitemap'}",
                expected="A working address",
            )
        else:
            rep.note("D04", path, f"{path} could not be read ({status}).")
    finished = not crawl.remaining
    if finished and crawl.pages:
        linked = {
            link
            for path, (_, doc) in crawl.pages.items()
            for link in internal_links(doc, base + path)
        } | {to[len(base) :] for _, to in crawl.redirects.values()}
        for path in listed:
            if path in crawl.pages and path != start:
                rep.test(
                    "D12",
                    path,
                    "page has an incoming link",
                    path in linked,
                    "Link to this page from a relevant page.",
                    "warning",
                    "Linked" if path in linked else "Only in the sitemap",
                    "At least one link from another page",
                )
    text = f"Read {len(crawl.pages)} pages."
    if crawl.remaining:
        text += f" At least {crawl.remaining} more were found. Raise --crawl to include them."
    if crawl.with_query:
        text += f" Skipped {len(crawl.with_query)} addresses with parameters."
    if crawl.disallowed:
        text += f" Skipped {len(crawl.disallowed)} addresses that robots.txt disallows."
    rep.note("D01", base, text)
    return rep.finish()


def init_profile(url, limit):
    base, start, groups, text, listed, crawl = visit(url, limit)

    def status_of(path):
        try:
            with requests.get(
                base + path,
                timeout=12,
                stream=True,
                allow_redirects=False,
                headers={"User-Agent": f"DiscoveryKit/{VERSION}"},
            ) as r:
                return r.status_code
        except requests.RequestException as e:
            return type(e).__name__

    access = {
        bot: allowed(groups, bot, start) for bot in (*SEARCH_BOTS, *TRAINING_BOTS)
    }
    profile, todo = starter_profile(
        base, start, crawl, status_of, text, access, text_of
    )
    if listed and sorted(listed) == sorted(profile["public"]):
        profile["sitemap"] = "/sitemap.xml"
    elif listed:
        todo.append(
            "The sitemap and the public pages differ, so 'sitemap' is null. Decide which is right."
        )
    if crawl.remaining:
        todo.append(
            f"At least {crawl.remaining} more pages were found. Raise --crawl to include them."
        )
    problems = profile_problems(profile)
    if problems:
        todo.append("Fix before the audit: " + "; ".join(problems))
    return profile, todo


def sitemap_difference(urls, wanted):
    parts = []
    for label, items in (
        ("missing", set(wanted) - set(urls)),
        ("unexpected", set(urls) - set(wanted)),
        (
            "repeated",
            {x for x in urls if urls.count(x) > 1} if len(urls) < 5000 else (),
        ),
    ):
        if items:
            parts.append(f"{len(items)} {label}, such as {safe_url(min(items))}")
    return "; ".join(parts) or f"{len(urls)} URLs"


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
        observed=sitemap_difference(urls, [base + p for p in c["public"]]),
        expected="Every public URL listed exactly once",
    )


# Runs last on the page because it opens <details> and adds attributes.
MARK_HIDDEN = """mark => {
  document.querySelectorAll('details').forEach(d => { d.open = true; });
  for (const e of document.querySelectorAll('body, body *'))
    if (!e.checkVisibility({visibilityProperty: true})) e.setAttribute(mark, '');
  return document.documentElement.outerHTML;
}"""


def browser_checks(rep, c, graph, loaded):
    from playwright.sync_api import Error as BrowserError
    from playwright.sync_api import sync_playwright

    base = c["origin"]
    allowed = {base, *c.get("asset_origins", [])}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for p in loaded:
            term = c["public"][p]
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
                    page.get_by_text(term, exact=False).filter(
                        visible=True
                    ).first.wait_for(timeout=3000)
                except BrowserError:
                    rep.problem(
                        "D14", p, "visible answer", "Make the primary content visible."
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
                    expected="No sideways scrolling at 390 pixels",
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
                content = page.content()
                marked = page.evaluate(MARK_HIDDEN, MARK)
                inspect_page(
                    rep,
                    p,
                    base + p,
                    content,
                    [
                        h["value"]
                        for h in res.headers_array()
                        if h["name"].lower() == "x-robots-tag"
                    ],
                    "rendered",
                    c,
                    marked,
                )
            except (BrowserError, ValueError, KeyError, TypeError) as e:
                rep.problem(
                    "D14", p, type(e).__name__, "Check browser rendering and resources."
                )
            finally:
                ctx.close()
        b.close()


FIELDS = {
    "origin": str,
    "public": dict,
    "seeds": list,
    "private": dict,
    "canary": str,
    "errors": dict,
    "moves": dict,
    "robots": list,
    "crawlers": dict,
    "sitemap": (str, type(None)),
    "other": list,
    "asset_origins": list,
    "answers": dict,
    "facts": dict,
    "forbidden": dict,
    "canonical": dict,
    "snippet_targets": list,
    "require_description": bool,
}


def profile_problems(c):
    """List every mistake at once, in words that name the field to fix."""
    if not isinstance(c, dict):
        return ["the profile must be a JSON object"]
    out = [f"unknown field '{k}'" for k in c if k not in FIELDS]
    out += [
        f"'{k}' is required" + (" (use {} if there is none)" if k == "private" else "")
        for k in ("origin", "public", "seeds", "private", "canary")
        if k not in c
    ]
    names = {str: "text", dict: "an object", list: "a list", bool: "true or false"}
    out += [
        f"'{k}' must be {names.get(kind, 'text or null')}"
        for k, kind in FIELDS.items()
        if k in c and not isinstance(c[k], kind)
    ]
    if out:
        return out

    def text(x):
        return isinstance(x, str) and bool(x.strip())

    def path(x):
        return (
            isinstance(x, str)
            and x.startswith("/")
            and not x.startswith("//")
            and not re.search(r"[\\#\s]", x)
        )

    def texts(x):
        return isinstance(x, list) and bool(x) and all(map(text, x))

    try:
        u = valid_url(c["origin"])
        if c["origin"] != u.scheme + "://" + u.netloc:
            out.append("'origin' must be scheme and host only, with no path or slash")
        elif u.scheme != "https" and u.hostname not in LOOPBACK:
            out.append("'origin' must use https, except on localhost")
    except ValueError:
        out.append("'origin' must be a full URL such as https://example.com")
    targets = c["public"]
    if not targets:
        out.append("'public' needs at least one page")
    if not c["seeds"]:
        out.append("'seeds' needs at least one page")
    if not text(c["canary"]):
        out.append("'canary' cannot be empty")
    out += [
        f"'public' needs some visible text to look for on {p}"
        for p, term in targets.items()
        if not text(term)
    ]
    for k in ("public", "private", "errors", "moves"):
        out += [f"'{k}' has an invalid path: {p}" for p in c.get(k, {}) if not path(p)]
    for k in ("other", "seeds", "snippet_targets"):
        out += [f"'{k}' has an invalid path: {p}" for p in c.get(k, []) if not path(p)]
    for k in ("seeds", "snippet_targets", "facts", "answers", "forbidden", "canonical"):
        out += [
            f"'{k}' uses {p}, which is not listed in 'public'"
            for p in c.get(k, [])
            if p not in targets
        ]
    out += [f"{p} is both public and private" for p in targets if p in c["private"]]
    for p, v in c["private"].items():
        login = (
            isinstance(v, dict)
            and v.get("status") in (301, 302, 303, 307, 308)
            and path(v.get("login"))
        )
        if not login and (type(v) is not int or v not in (401, 403, 404, 410)):
            out.append(
                f"'private' {p} must be 401, 403, 404 or 410 as a number, "
                'or {"status": 302, "login": "/login"}'
            )
    out += [
        f"'errors' {p} must be 404 or 410 as a number"
        for p, v in c.get("errors", {}).items()
        if type(v) is not int or v not in (404, 410)
    ]
    out += [
        f"'moves' {p} must be [301, \"/new-path\"] with a public destination"
        for p, v in c.get("moves", {}).items()
        if not (
            isinstance(v, list)
            and len(v) == 2
            and v[0] in (301, 302, 307, 308)
            and isinstance(v[1], str)
            and v[1] in targets
        )
    ]
    out += [
        f"'crawlers' {bot} must be true or false"
        for bot, v in c.get("crawlers", {}).items()
        if not isinstance(v, bool)
    ]
    if not all(isinstance(x, str) for x in c.get("robots", [])):
        out.append("'robots' must be a list of text lines")
    if c.get("sitemap") is not None and not path(c["sitemap"]):
        out.append("'sitemap' must be a path such as /sitemap.xml, or null")
    for p, items in c.get("answers", {}).items():
        if not isinstance(items, list) or not all(
            isinstance(q, dict) and text(q.get("heading")) and texts(q.get("terms"))
            for q in items
        ):
            out.append(f"'answers' {p} needs a list of heading and terms")
    for p, items in c.get("facts", {}).items():
        if not isinstance(items, dict) or not all(map(text, items.values())):
            out.append(f"'facts' {p} must map each name to its approved text")
    for p, items in c.get("forbidden", {}).items():
        if not texts(items):
            out.append(f"'forbidden' {p} must be a list of phrases")
    out += [
        f"'canonical' {p} must be a full URL"
        for p, v in c.get("canonical", {}).items()
        if not (isinstance(v, str) and re.match(r"https?://[^/\s]", v))
    ]
    return out


def check_crawlers(rep, c):
    groups, state, text = fetch_robots(c["origin"])
    if "robots" in c:
        same = state == "found" and policy(text) == policy("\n".join(c["robots"]))
        rep.test(
            "D05",
            "/robots.txt",
            "approved policy",
            same,
            "Restore the approved crawler groups, or approve the change.",
            observed="Same permissions"
            if same
            else "Different permissions"
            if state == "found"
            else "robots.txt " + state,
            expected="The rules in the profile. Comments and order are ignored.",
        )
    if groups is None:
        rep.note(
            "D05", "/robots.txt", f"robots.txt {state}. Crawler access is unknown."
        )
        return
    wanted = {"Googlebot": True, **c.get("crawlers", {})}
    for bot, want in wanted.items():
        wrong = [p for p in c["public"] if allowed(groups, bot, p) != want]
        rep.test(
            rule_for(bot),
            "/robots.txt",
            f"{bot} access",
            not wrong,
            f"{'Allow' if want else 'Block'} {bot} on the public pages, "
            "or correct 'crawlers' in the profile.",
            observed=f"{len(wrong)} public pages differ, such as {safe_url(wrong[0])}"
            if wrong
            else "As expected on every public page",
            expected="Allowed" if want else "Blocked",
        )


def audit(c):
    problems = profile_problems(c)
    if problems:
        raise ValueError("Profile needs fixing:\n  - " + "\n  - ".join(problems))
    base = c["origin"]
    rep = Report("profile", base)
    targets = c["public"]
    check_https(rep, "/", urlsplit(base))

    def fetch(p, k, limit=8000000):
        try:
            return read_response(base + p, limit)
        except (requests.RequestException, ValueError) as e:
            rep.completed = False
            rep.problem(
                k,
                p,
                "response",
                "Check that the server is running and the response size.",
                type(e).__name__,
            )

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
            observed=f"HTTP {r.status_code}",
            expected=f"HTTP {expected['status']} to {expected['login']}"
            if isinstance(expected, dict)
            else f"HTTP {expected}",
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
                observed=f"HTTP {r.status_code}",
                expected=f"HTTP {status}",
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
                observed=f"HTTP {r.status_code} {safe_url(r.headers.get('Location', ''))}",
                expected=f"HTTP {status} {to}",
            )
    check_crawlers(rep, c)
    if c.get("sitemap"):
        sitemap(rep, c, fetch)
    titles = set()
    graph = {p: set() for p in targets}
    loaded = []
    opened = {}
    for p in targets:
        r = fetch(p, "D04")
        if r is None:
            continue
        kind = r.headers.get("Content-Type", "")
        ok = r.status_code == 200 and "html" in kind
        rep.test(
            "D04",
            p,
            "page response",
            ok,
            "Restore the public HTML response.",
            observed=f"HTTP {r.status_code}, {kind or 'no content type'}",
            expected="HTTP 200, text/html",
        )
        if not ok:
            continue
        loaded.append(p)
        try:
            title, doc = inspect_page(
                rep,
                p,
                base + p,
                r.content.decode("utf8", "replace"),
                x_robots(r),
                "raw",
                c,
            )
            rep.test(
                "D15",
                p,
                "unique title",
                title not in titles,
                "Differentiate page titles.",
                observed=title,
                expected="A title no other public page uses",
            )
            titles.add(title)
            opened[whole_address(base + p)] = (200, doc)
        except (ValueError, KeyError, TypeError) as e:
            rep.problem("D14", p, type(e).__name__, "Review markup and profile data.")
    for p in targets:
        _, doc = opened.get(whole_address(base + p), (None, None))
        if doc:
            check_languages(
                rep, p, base + p, doc, lambda x: opened.get(x, (None, None))
            )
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
        browser_checks(rep, c, graph, loaded)
    except Exception as e:  # noqa: BLE001 - optional browser driver failures must preserve HTTP findings
        rep.completed = False
        rep.problem(
            "D14",
            "browser",
            "browser start",
            "Install Chromium: python -m playwright install chromium",
            type(e).__name__,
        )
    else:
        if len(loaded) < len(targets):
            rep.note(
                "D12", "/", "Reachability not checked because some pages did not load."
            )
            return rep.finish()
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
    used = {}
    now = dt.datetime.now(dt.timezone.utc)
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
                when = dt.datetime.fromisoformat(record["utc"].replace("Z", "+00:00"))
                account = (record["observed"].strip(), record["procedure"].strip())
                if (
                    digest(raw) == ref["sha256"]
                    and record["rule"] == k
                    and record["state"] == "PASS"
                    and when.tzinfo
                    and when <= now + dt.timedelta(minutes=5)
                    and all(
                        record[x] == a[x]
                        for x in ("commit", "environment", "inventory")
                    )
                    and all(
                        record[x].strip() for x in ("observed", "procedure", "reviewer")
                    )
                    and record["review_type"] == r["owner"]
                    and used.setdefault(account, k) == k
                ):
                    continue
            if (
                state == "WAIVED"
                and k not in ("D01", "D02", "D25", "D27", "D30", "D34")
                and all(
                    v[x].strip() for x in ("approval", "reason", "mitigation", "owner")
                )
                and dt.date.fromisoformat(v["expires"]) >= now.date()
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


def warn_if_committable(path):
    """Reports can name private routes, so flag files that git would pick up."""
    try:
        done = subprocess.run(
            ["git", "check-ignore", "-q", path.name],
            cwd=path.resolve().parent,
            capture_output=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return
    if done.returncode == 1:
        print(
            f"Note: {path} is not ignored by git. Keep it out of public commits.",
            file=sys.stderr,
        )


def write_new(path, text):
    """Never replace a file that someone may have edited."""
    try:
        with path.open("x", encoding="utf8", newline="") as f:
            f.write(text)
    except FileExistsError:
        raise ValueError(f"{path} already exists. Choose another --out name") from None


def main():
    parser = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Check that public pages can be found, understood and trusted.",
        epilog="""commands:
  URL                      check one page
  URL --crawl 25           check up to 25 pages of the same site
  init URL                 write a starter profile for a deeper audit
  audit PROFILE.json       check a whole project in a real browser
  gate REPORT.json         check release evidence files
  citations-template       write a sheet for recording AI answers
  citations RUNS.csv --brand NAME --domain example.com
                           score the AI answers you recorded""",
    )
    parser.add_argument("target", help="a page URL or one of the commands below")
    parser.add_argument("file", nargs="?", help="the URL or file a command needs")
    parser.add_argument("--json", type=Path, help="save results for tools and agents")
    parser.add_argument("--html", type=Path, help="save a report to read in a browser")
    parser.add_argument(
        "--links", action="store_true", help="also request up to 50 same-site links"
    )
    parser.add_argument("--crawl", type=int, metavar="N", help="most pages to read")
    parser.add_argument("--out", type=Path, help="file for init or citations-template")
    parser.add_argument("--brand", action="append", help="brand name, repeatable")
    parser.add_argument("--domain", help="your website, for citations")
    parser.add_argument(
        "--competitor", action="append", default=[], help="repeatable, for citations"
    )
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        # A terminal knows its own encoding. Redirected output on Windows would use an
        # old code page without Arabic, so send UTF-8 unless the user chose otherwise.
        if hasattr(stream, "reconfigure"):
            keep = stream.isatty() or os.environ.get("PYTHONIOENCODING")
            stream.reconfigure(encoding=None if keep else "utf8", errors="replace")
    command = args.target
    if command in ("audit", "gate", "init", "citations") and not args.file:
        parser.error(f"{command} needs a {'URL' if command == 'init' else 'file'}")
    if args.html and command == "citations":
        parser.error("citations supports --json, not --html")
    try:
        if command == "citations-template":
            out = args.out or Path("ai-answers.csv")
            # The byte-order mark lets Excel show Arabic and other scripts.
            write_new(out, "\ufeff" + citations.template())
            print(f"Wrote {out}. Replace the example rows with answers you collected.")
            return 0
        if command == "init":
            out = args.out or Path("discovery-profile.json")
            if out.exists():
                raise ValueError(f"{out} already exists. Choose another --out name")
            profile, todo = init_profile(args.file, args.crawl or 25)
            write_new(out, json.dumps(profile, indent=2, ensure_ascii=False) + "\n")
            print(f"Wrote {out} with {len(profile['public'])} public pages.")
            print(
                "It records how the site is now, not how it should be. Before the audit:"
            )
            print("\n".join("  - " + x for x in todo))
            warn_if_committable(out)
            return 0
        if command == "citations":
            if not args.brand or not args.domain:
                parser.error("citations needs --brand and --domain")
            rows = citations.read_runs(Path(args.file).read_bytes())
            domain = re.sub(r"^https?://|/.*$", "", args.domain)
            data = citations.score(rows, args.brand, domain, args.competitor)
            print(citations.as_text(data))
            if args.json:
                args.json.write_text(
                    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
                )
            return 0
        if command in ("audit", "gate"):
            source = Path(args.file)
            raw = source.read_bytes()
            try:
                config = json.loads(raw.decode("utf-8-sig"))
            except ValueError as e:
                parser.error(f"{source} is not valid JSON: {e}")
            if command == "gate":
                gate(config, source.parent)
                print(
                    "Evidence files are complete, dated and unaltered. This does not prove "
                    "the reviews happened. A person must confirm them before release."
                )
                return 0
            data = audit(config)
            data["profile_sha256"] = digest(raw)
        else:
            if args.file:
                parser.error("Unexpected extra argument")
            if args.crawl is not None:
                data = crawl_site(command, args.crawl)
            else:
                data = scan(command, args.links)
        print(as_text(data))
        if args.json:
            args.json.write_text(
                json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
            )
        if args.html:
            args.html.write_text(as_html(data), encoding="utf8")
        for path in (args.json, args.html):
            if path:
                warn_if_committable(path)
        return 0 if data["summary"]["executed_checks_passed"] else 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
    ) as e:
        parser.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
