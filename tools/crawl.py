"""Bounded, same-site page discovery and starter profiles."""

import re
import secrets
import time
from collections import deque
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

SKIP = re.compile(
    r"\.(pdf|zip|gz|png|jpe?g|gif|webp|avif|svg|ico|css|js|mjs|json|xml|txt|csv|xlsx?"
    r"|docx?|pptx?|mp[34]|webm|mov|woff2?|ttf|exe|dmg|msi|rss|atom)$",
    re.I,
)


CHALLENGE = re.compile(
    r"^(client challenge|just a moment\b.*|attention required!?.*|access denied"
    r"|(checking|verifying) (your browser|you are human).*|are you a robot\??"
    r"|robot check|security check(point)?|vercel security checkpoint)$",
    re.I,
)


def is_challenge(doc):
    """Some sites answer 200 with a bot check instead of the page."""
    title = doc.title.get_text(" ", strip=True) if doc.title else ""
    return bool(CHALLENGE.match(title)) and len(doc.get_text(" ", strip=True)) < 2000


def origin_of(url):
    u = urlsplit(url)
    return u.scheme + "://" + u.netloc


def internal_links(doc, url):
    """Same-site paths in page order, without fragments."""
    base = origin_of(url)
    out = []
    for a in doc.select("a[href]"):
        try:
            target = urljoin(url, a["href"].strip()).split("#")[0]
        except ValueError:
            continue
        if target == base:
            target += "/"
        if target.startswith(base + "/") and not re.search(r"[\s\\]", target):
            out.append(target[len(base) :])
    return list(dict.fromkeys(out))


class Crawl:
    """Breadth-first visit. Keeps to robots.txt and leaves parameter URLs alone."""

    def __init__(self, read, may_fetch, limit, pause=0.2):
        self.read = read
        self.may_fetch = may_fetch
        self.limit = limit
        self.pause = pause
        self.pages = {}
        self.redirects = {}
        self.failed = {}
        self.linked_from = {}
        self.disallowed = []
        self.with_query = []
        self.remaining = 0

    def run(self, start, extra=()):
        base = origin_of(start)
        first = urlsplit(start).path or "/"
        # Follow links first, then use the sitemap for pages nothing links to.
        queue = deque([first])
        later = deque(p for p in dict.fromkeys(extra) if p != first)
        known = {first}
        requests_left = self.limit * 3
        while (queue or later) and len(self.pages) < self.limit and requests_left:
            if queue:
                path = queue.popleft()
            else:
                path = later.popleft()
                if path in known:
                    continue
                known.add(path)
            if not self.may_fetch(path):
                self.disallowed.append(path)
                continue
            requests_left -= 1
            try:
                r = self.read(base + path)
            except (requests.RequestException, ValueError) as e:
                self.failed[path] = type(e).__name__
                continue
            finally:
                time.sleep(self.pause)
            found = []
            if r.is_redirect:
                to = urljoin(base + path, r.headers["Location"])
                self.redirects[path] = (r.status_code, to)
                if to.startswith(base + "/"):
                    found = [to[len(base) :].split("#")[0]]
            elif r.status_code != 200:
                self.failed[path] = r.status_code
            elif "html" in r.headers.get("Content-Type", "").lower():
                doc = BeautifulSoup(r.content.decode("utf8", "replace"), "html.parser")
                if is_challenge(doc):
                    self.failed[path] = "a bot check, not the page"
                    continue
                self.pages[path] = (r, doc)
                found = internal_links(doc, base + path)
            for link in found:
                self.linked_from.setdefault(link, path)
                if link in known:
                    continue
                known.add(link)
                if "?" in link:
                    self.with_query.append(link)
                elif not SKIP.search(link):
                    queue.append(link)
        self.remaining = len(set(queue) | (set(later) - known))
        return self


def starter_profile(base, start, crawl, status_of, robots_text, access, text_of):
    """Describe the site as it is now. The owner must confirm it is as intended."""
    todo = []
    public, other, private, moves, canonical = {}, [], {}, {}, {}
    assets = set()
    for path, (r, doc) in crawl.pages.items():
        robots = " ".join(
            [r.headers.get("X-Robots-Tag", "")]
            + [m.get("content") or "" for m in doc.select('meta[name="robots" i]')]
        )
        h1 = doc.find("h1")
        term = text_of(h1.descendants) if h1 else ""
        if not term:
            term = next(
                (t for t in (text_of(p.descendants) for p in doc.find_all("p")) if t),
                "",
            )
        if re.search(r"\b(noindex|none)\b", robots, re.I) or not term:
            other.append(path)
            why = "hidden from search" if term else "no visible text without JavaScript"
            todo.append(f"{path} is listed under 'other' because it has {why}.")
            continue
        public[path] = term[:80].rsplit(" ", 1)[0] if len(term) > 80 else term
        link = doc.select_one('link[rel~="canonical" i][href]')
        if link and urljoin(base + path, link["href"]) != base + path:
            canonical[path] = urljoin(base + path, link["href"])
        for tag, attr in (("script", "src"), ("img", "src"), ("link", "href")):
            for x in doc.find_all(tag):
                if tag == "link" and "stylesheet" not in (x.get("rel") or []):
                    continue
                asset = urljoin(base + path, x.get(attr) or "")
                if urlsplit(asset).scheme == "https" and origin_of(asset) != base:
                    assets.add(origin_of(asset))
    if not public:
        raise ValueError(
            "No indexable page with visible text was found at this address"
        )
    for path, (status, to) in crawl.redirects.items():
        target = to[len(base) :] if to.startswith(base + "/") else None
        if target and re.search(r"log-?in|sign-?in|auth", target, re.I):
            private[path] = {"status": status, "login": target}
        elif target in public and status in (301, 302, 307, 308):
            moves[path] = [status, target]
        else:
            todo.append(
                f"{path} redirects to {to.split('?')[0]}. Classify it yourself."
            )
    for path, status in crawl.failed.items():
        if status in (401, 403):
            private[path] = status
        else:
            source = crawl.linked_from.get(path, "the sitemap")
            todo.append(f"{path} returned {status}. It is linked from {source}.")
    placed = {*public, *private, *moves, *other}
    links = [
        link
        for path in public
        for link in internal_links(crawl.pages[path][1], base + path)
        if link not in placed and link not in crawl.failed
    ]
    links = list(dict.fromkeys(links))
    for link in links[:100]:
        status = status_of(link)
        if status == 200:
            other.append(link)
        elif status in (401, 403):
            private[link] = status
        else:
            todo.append(f"{link.split('?')[0]} returned {status}. Fix or classify it.")
    if len(links) > 100:
        todo.append(f"{len(links) - 100} more links were not requested. Classify them.")
    missing = "/discovery-missing-page"
    if status_of(missing) not in (404, 410):
        todo.append("Unknown addresses do not return 404. The audit will report this.")
    profile = {
        "origin": base,
        "public": public,
        "seeds": [start if start in public else next(iter(public))],
        "private": private,
        "errors": {missing: 410 if status_of(missing) == 410 else 404},
        "moves": moves,
        "canary": "CANARY-" + secrets.token_hex(8),
        "crawlers": access,
        "sitemap": None,
        "other": other,
        "asset_origins": sorted(assets),
        "answers": {},
        "facts": {},
        "forbidden": {},
    }
    if canonical:
        profile["canonical"] = canonical
    if robots_text:
        profile["robots"] = robots_text.splitlines()
    todo += [
        "Check that every page under 'public' should be public.",
        "Add private pages that nothing links to, such as dashboards and exports.",
        "Put the 'canary' text in a private test record, so a leak can be spotted.",
        "Add 'answers' and 'facts' that you have confirmed yourself.",
    ]
    return profile, todo
