"""Effective robots.txt permissions, following RFC 9309 matching rules."""

import re

from requests.utils import requote_uri

# Search visibility and model training are separate decisions. See research.md.
SEARCH_BOTS = ("Googlebot", "Bingbot", "OAI-SearchBot")
TRAINING_BOTS = ("GPTBot", "Google-Extended")


def rule_for(bot):
    return "D05" if bot.lower() in ("googlebot", "bingbot") else "D26"


def encoded(address):
    """One spelling for an address, since Arabic letters, %d8 and %D8 can be equal."""
    return re.sub("%[0-9a-fA-F]{2}", lambda m: m[0].upper(), requote_uri(address))


def parse_robots(text):
    """Map each lower-case crawler token to its set of (allow, pattern) rules."""
    groups = {}
    agents = []
    reading_rules = False
    for line in text.lstrip("\ufeff").splitlines():
        key, colon, value = line.split("#", 1)[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if not colon:
            continue
        if key == "user-agent":
            if reading_rules:
                agents, reading_rules = [], False
            token = re.match(r"\*|[a-z_-]+", value.lower())
            if token:
                agents.append(token[0])
                groups.setdefault(token[0], set())
        elif key in ("allow", "disallow"):
            reading_rules = True
            if value:
                for agent in agents:
                    groups[agent].add((key == "allow", encoded(value)))
    return groups


def allowed(groups, bot, path):
    """The longest matching pattern wins, and Allow wins a tie."""
    rules = groups.get(bot.lower(), groups.get("*", set()))
    path = encoded(path)
    best = (-1, True)
    for allow, pattern in rules:
        end = pattern.endswith("$")
        body = pattern[:-1] if end else pattern
        regex = ".*".join(re.escape(x) for x in body.split("*")) + ("$" if end else "")
        if re.match(regex, path):
            best = max(best, (len(pattern), allow))
    return best[1]


def policy(text):
    """Comparable policy that ignores comments, order, case of names and spacing."""
    return {
        agent: frozenset(rules) if any(not allow for allow, _ in rules) else frozenset()
        for agent, rules in parse_robots(text).items()
    }


def header_directives(values, bot="googlebot"):
    """Directives in X-Robots-Tag values that apply to everyone or to one bot."""
    valued = ("max-snippet", "max-image-preview", "max-video-preview")
    found = []
    for value in values:
        agent = ""
        for part in value.lower().split(","):
            part = part.strip()
            name, colon, rest = part.partition(":")
            name = name.strip()
            if colon and name not in valued and name != "unavailable_after":
                agent, part = name, rest.strip()
            if agent in ("", "*", bot):
                found.append(part)
    return found
