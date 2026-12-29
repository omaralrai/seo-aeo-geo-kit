"""Checks on answers and claims. They find what to review, not what is true."""

import json
import re

QUESTION = re.compile(
    r"^(how|what|why|when|where|who|which|can|does|do|is|are|should|will)\b", re.I
)
DEPENDS = re.compile(
    r"^(yes[,.]?\s+|no[,.]?\s+)?\(?(as (we )?(mentioned|noted|discussed|stated|explained)"
    r"|(as|see|same as|refer to|read) (the )?(above|below|previous|earlier))\b",
    re.I,
)
CLAIMS = (
    (
        "price",
        re.compile(r"[$€£]\s?\d|\b(USD|EUR|GBP|JOD)\s?\d|\d\s?(USD|EUR|GBP|JOD)\b"),
    ),
    (
        "number",
        re.compile(
            r"\d\s?%|\b\d+(\.\d+)?x\b|\b\d[\d,.]*\+?\s?(k|million|billion)?\s(customers|users|companies|teams|clients|countries|reviews)\b",
            re.I,
        ),
    ),
    (
        "ranking",
        re.compile(
            r"#1\b|\b(number one|best|leading|fastest|cheapest|largest|top-rated|most trusted|world-class|award-winning)\b",
            re.I,
        ),
    ),
    (
        "promise",
        re.compile(
            r"\b(guarantee[ds]?|always|never|unlimited|free forever|risk-free|certified|compliant)\b",
            re.I,
        ),
    ),
)
NUMBER = r"\d(?:[\d,.]*\d)?"


def is_question(text):
    text = text.strip()
    return text.endswith(("?", "\u061f")) or (
        bool(QUESTION.match(text)) and 3 <= len(text.split()) <= 20
    )


def outline(doc, text_of):
    """Yield each heading with the text up to the next heading of its level."""
    names = ["h1", "h2", "h3", "h4", "h5", "h6"]
    for h in doc.find_all(names):
        nodes = []
        for node in h.next_elements:
            if getattr(node, "name", None) in names and node.name <= h.name:
                break
            if h not in node.parents:
                nodes.append(node)
        yield text_of(h.descendants), text_of(nodes)
    for s in doc.select("details > summary"):
        if not s.find(names):
            rest = [
                n for n in s.parent.descendants if n is not s and s not in n.parents
            ]
            yield text_of(s.descendants), text_of(rest)


def check_answers(test, note, doc, text_of):
    questions = [(q, a) for q, a in outline(doc, text_of) if is_question(q)]
    if not questions:
        note("D22", "No question headings, so the answer checks had nothing to read.")
        return
    empty = [q for q, a in questions if not a]
    test(
        "D22",
        "questions have answers",
        not empty,
        "Answer each question in visible text directly under its heading.",
        "warning",
        f"No text under: {empty[0]}" if empty else f"{len(questions)} answered",
        "Text under every question",
    )
    weak = [q for q, a in questions if a and (DEPENDS.match(a) or len(a) < 15)]
    test(
        "D22",
        "answers stand alone",
        not weak,
        "State the answer in full, so it makes sense when quoted by itself.",
        "warning",
        f"Relies on other text, or is only a word or two: {weak[0]}"
        if weak
        else "No answer points elsewhere",
        "A complete answer under each question",
    )


def json_ld_items(doc):
    """Every object in valid JSON-LD blocks, however deeply nested."""
    pending = []
    for tag in doc.select('script[type="application/ld+json" i]'):
        try:
            pending.append(json.loads(tag.get_text()))
        except ValueError:
            continue
    while pending:
        x = pending.pop()
        if isinstance(x, dict):
            yield x
            pending.extend(x.values())
        elif isinstance(x, list):
            pending.extend(x)


def plain(value):
    return " ".join(re.sub(r"<[^>]+>", " ", str(value)).split()).lower()


def amounts(text):
    out = set()
    for n in re.findall(NUMBER, text):
        try:
            out.add(float(n.replace(",", "")))
        except ValueError:
            continue
    return out


def check_markup_matches(test, doc, page_text):
    """Structured data must describe what readers can see on the page."""
    page = plain(page_text)
    questions, prices = [], []
    for x in json_ld_items(doc):
        kind = x.get("@type")
        kind = kind if isinstance(kind, list) else [kind]
        if "Question" in kind and x.get("name"):
            answer = x.get("acceptedAnswer")
            answer = answer.get("text", "") if isinstance(answer, dict) else ""
            questions.append((plain(x["name"]), plain(answer)[:80]))
        if "Offer" in kind and x.get("price") not in (None, ""):
            prices.append(str(x["price"]))
    if questions:
        absent = [q for q, a in questions if q not in page or a not in page]
        test(
            "D19",
            "FAQ markup matches page",
            not absent,
            "Show the same questions and answers on the page, or remove the markup.",
            "warning",
            f"Not on the page as written: {absent[0]}"
            if absent
            else f"{len(questions)} questions match",
            "Every marked-up question and answer is on the page",
        )
    if prices:
        shown = amounts(page_text)
        absent = [p for p in prices if not amounts(p) <= shown]
        test(
            "D19",
            "price markup matches page",
            not absent,
            "Use one source for the page price and the markup price.",
            "warning",
            f"{absent[0]} is in the markup but not on the page"
            if absent
            else "Prices match",
            "Every marked-up price is on the page",
        )


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?\u061f])\s+", text) if s.strip()]


def find_claims(blocks, approved=(), limit=20):
    """Sentences a reviewer should confirm, and whether approved wording covers them."""
    out = []
    for sentence in dict.fromkeys(s for b in blocks for s in sentences(b)):
        kinds = [name for name, pattern in CLAIMS if pattern.search(sentence)]
        if kinds:
            out.append(
                {
                    "text": sentence[:300],
                    "kinds": kinds,
                    "matches_approved_fact": any(a in sentence for a in approved),
                }
            )
    return out[:limit]


def other_numbers(fact, text):
    """Find the approved wording used with a different number."""
    if not re.search(NUMBER, fact):
        return []
    parts = re.split(f"({NUMBER})", fact)
    pattern = "".join(NUMBER if i % 2 else re.escape(x) for i, x in enumerate(parts))
    found = re.findall(rf"(?<![\d.,]){pattern}(?![\d])", text, re.I)
    return [x for x in dict.fromkeys(found) if x.lower() != fact.lower()]
