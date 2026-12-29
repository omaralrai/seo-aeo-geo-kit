"""Score AI answers that you collected. This tool never contacts an AI provider."""

import csv
import io
import re
from collections import defaultdict
from urllib.parse import urlsplit

COLUMNS = (
    "date,surface,country,prompt_id,prompt,branded,run,status,answer,links,claims"
).split(",")
EXAMPLE = (
    (
        "2026-01-05",
        "ChatGPT search",
        "JO",
        "q1",
        "Which tools export records as CSV?",
        "no",
        "1",
        "valid",
        "Paste the full answer here",
        "https://example.com/page",
        "supported",
    ),
    (
        "2026-01-05",
        "ChatGPT search",
        "JO",
        "q1",
        "Which tools export records as CSV?",
        "no",
        "2",
        "missing",
        "",
        "",
        "",
    ),
)


def template():
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(EXAMPLE)
    return out.getvalue()


def read_runs(raw):
    """Accept comma or semicolon files, with or without Excel's byte-order mark."""
    text = raw.decode("utf-8-sig")
    first = text.split("\n", 1)[0]
    delimiter = ";" if first.count(";") > first.count(",") else ","
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter))
    needed = {"surface", "prompt", "branded", "run", "status", "answer", "links"}
    absent = needed - set(rows[0] if rows else first.strip().split(delimiter))
    if absent:
        raise ValueError("Missing columns: " + ", ".join(sorted(absent)))
    if not rows:
        raise ValueError("The file has no runs")
    problems = []
    for i, row in enumerate(rows, 2):
        for k in list(row):
            row[k] = row[k].strip() if isinstance(row[k], str) else ""
        row["status"] = row["status"].lower()
        row["branded"] = row["branded"].lower()
        row["claims"] = row.get("claims", "").lower()
        if row["status"] not in ("valid", "missing"):
            problems.append(f"row {i}: status must be valid or missing")
        if row["branded"] not in ("yes", "no"):
            problems.append(f"row {i}: branded must be yes or no")
        if row["status"] == "valid" and not row["answer"]:
            problems.append(f"row {i}: a valid run needs its answer")
        if row["claims"] not in ("", "supported", "contradicted", "unclear"):
            problems.append(
                f"row {i}: claims must be supported, contradicted or unclear"
            )
    if problems:
        raise ValueError("Fix these rows:\n  - " + "\n  - ".join(problems[:20]))
    return rows


def mentions(name, text):
    return bool(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I))


def owns(domain, text):
    domain = domain.lower().removeprefix("www.")
    for url in re.findall(r"https?://[^\s<>\"')\];,|]+", text):
        try:
            host = (urlsplit(url).hostname or "").lower()
        except ValueError:
            continue
        if host == domain or host.endswith("." + domain):
            return True
    return False


def share(n, total):
    return {
        "count": n,
        "of": total,
        "percent": round(100 * n / total, 1) if total else None,
    }


def score(rows, brands, domain, competitors=()):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["surface"], row["branded"])].append(row)
    out = []
    for (surface, branded), runs in sorted(groups.items()):
        valid = [r for r in runs if r["status"] == "valid"]
        named = [r for r in valid if any(mentions(b, r["answer"]) for b in brands)]
        linked = [r for r in valid if owns(domain, r["links"] + " " + r["answer"])]
        reviewed = [r for r in valid if r["claims"]]
        prompts = defaultdict(list)
        for r in valid:
            prompts[r["prompt"]].append(r in named)
        out.append(
            {
                "surface": surface,
                "prompts": "Name the brand" if branded == "yes" else "Do not name it",
                "attempts": len(runs),
                "missing": share(len(runs) - len(valid), len(runs)),
                "mentioned": share(len(named), len(valid)),
                "linked": share(len(linked), len(valid)),
                "supported": share(
                    sum(r["claims"] == "supported" for r in reviewed), len(reviewed)
                ),
                "inconsistent_prompts": sum(len(set(v)) > 1 for v in prompts.values()),
                "competitors": {
                    c: share(sum(mentions(c, r["answer"]) for r in valid), len(valid))
                    for c in competitors
                },
            }
        )
    return {
        "mode": "citations",
        "brands": list(brands),
        "domain": domain,
        "groups": out,
        "limits": [
            "These are the answers you recorded, not all answers people see.",
            "Repeated runs of one prompt are related, so small changes mean little.",
            "Prompts that name the brand are kept apart because they inflate mentions.",
        ],
    }


def as_text(d):
    def show(x):
        if x["percent"] is None:
            return "none recorded"
        return f"{x['count']} of {x['of']} ({x['percent']}%)"

    lines = []
    for g in d["groups"]:
        lines += [
            f"{g['surface']}, prompts that {g['prompts'][0].lower() + g['prompts'][1:]}",
            f"  Mentioned:        {show(g['mentioned'])}",
            f"  Linked to you:    {show(g['linked'])}",
            f"  Claims supported: {show(g['supported'])}",
            f"  Missing runs:     {show(g['missing'])}",
            f"  Prompts whose runs disagree: {g['inconsistent_prompts']}",
        ]
        lines += [f"  {c}: {show(x)}" for c, x in g["competitors"].items()]
        lines.append("")
    return "\n".join(lines + ["Limits"] + ["  " + x for x in d["limits"]])
