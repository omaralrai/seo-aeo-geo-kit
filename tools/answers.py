"""Checks on answers and claims. They find what to review, not what is true."""

import json
import re

if __package__:
    from . import arabic
    from .arabic import fold
else:
    import arabic
    from arabic import fold

QUESTION = re.compile(
    r"^(how|what|why|when|where|who|which|can|does|do|is|are|should|will)\b", re.I
)
ARABIC_QUESTION = re.compile(f"^(?:{arabic.QUESTION})")
DEPENDS = re.compile(
    r"^(yes[,.]?\s+|no[,.]?\s+)?\(?(as (we )?(mentioned|noted|discussed|stated|explained)"
    r"|(as|see|same as|refer to|read) (the )?(above|below|previous|earlier))\b"
    f"|^{arabic.DEPENDS}",
    re.I,
)
SYMBOL = "[$\u00a3\u00a5\u20a0-\u20cf\ufdfc]"
CURRENCY = "(?:USD|EUR|GBP|JOD|JD|SAR|AED|QAR|KWD|BHD|OMR|EGP)"
CLAIMS = (
    (
        "price",
        re.compile(
            rf"{SYMBOL}\s?\d|(?<![A-Za-z_^\\.,\d])\d[\d,.]*\s?{SYMBOL}(?!\w)"
            rf"|\b{CURRENCY}\s?\d|\d\s?{CURRENCY}\b"
            r"|\d\s?((thousand|million|billion)\s)?([A-Z]\w+\s)?"
            r"(?i:dollars?|euros?|dinars?|riyals?|dirhams?)\b"
            f"|{arabic.PRICE}"
        ),
    ),
    (
        "number",
        re.compile(
            r"\d\s?(%|percent\b)|\b\d+(\.\d+)?x\b"
            # The limit on digits keeps long lists of numbers from slowing the search.
            r"|\b\d[\d,.]{0,20}\+?\s?(k|million|billion)?\s"
            r"(customers|users|companies|teams|clients|countries|reviews)\b"
            f"|{arabic.NUMBER}",
            re.I,
        ),
    ),
    (
        "ranking",
        re.compile(
            r"#1\b|\b(number one|best|leading|fastest|cheapest|largest|top-rated"
            r"|most trusted|world-class|award-winning)\b"
            f"|{arabic.RANKING}",
            re.I,
        ),
    ),
    (
        "promise",
        re.compile(
            r"\b(guarantee[ds]?|always|never|unlimited|free forever|risk-free|certified"
            r"|compliant)\b"
            f"|{arabic.PROMISE}",
            re.I,
        ),
    ),
)
# Common phrases that use the same words without claiming anything. A phrase that could
# also be a claim does not belong here. Missing a claim is worse than listing too much.
WAY = "(best|fastest|cheapest) way"
IDIOMS = re.compile(
    # "What is the best way to export" and "The best way to export is a file" are fine.
    # "Our app is the best way to export" is a claim, and so is the slogan on its own.
    rf"\b{WAY}s\b|\bwhat(['\u2019]s| is) the {WAY}\b"
    rf"|(?<!is the )(?<!['\u2019]s the )(?<!^the )\b{WAY}\b"
    rf"|^the {WAY}\b(?=.* (is|was|depends)\b)"
    r"|\b(best|largest) (practices|regards|wishes|guess|bet"
    r"|(parts?|times?|things?|moments?|days?|practice)"
    r"(?= (to|of|for|is|are|was|about|in|on|at|and|or|when|we|you|i|that)\b|[.,:;!?)]|$)"
    r")(?![\w-])"
    r"|(?<!the )\bbest (of luck|to|if|when)(?![\w-])"
    r"|\b(works?|fits?|suits?)( the| you| them| us| me)? best(?![\w-])"
    r"|\b(my|our|your|his|her|its|their) (very )?best(?= to\b|[.,;!?]|$)"
    r"|\bleading (to|up|zeros?|spaces?|causes?)\b"
    r"|\b(step|question|example|table|figure|page|rule|order|invoice|issue|ticket|task"
    r"|lesson|chapter|section|part|item|option|version|day|week) (#1|number one)\b"
    # Everyday trouble, such as repairs that never get done, is not a promise.
    r"|\bnever (gets?|got|getting) (done|fixed|finished|made|started|built|launched"
    r"|answered|written|solved|updated|there|around)\b"
    r"|\b(was|were) never (done|fixed|finished|started|built|launched|solved)\b"
    r"|\bnever (match(es)?|agrees?|adds? up)(?=[.,;!?]|$)"
    r"|\bnever (ending|enough|easy|ready|sure|seems?|mind)\b|\bnever-ending\b"
    r"|\byou never know\b|\bas always\b"
    r"|\balways (gets? |getting )?(late|lost|delayed|postponed|stuck|forgotten|broken"
    r"|missing|breaks?|forgets?)\b"
    # A disclaimer is the opposite of a promise, unless it says "not only".
    r"|(\bnot|n['\u2019]t|\bcannot) always\b|\bno guarantees?\b"
    r"|(\bnot|n['\u2019]t|\bcannot|\bnever) "
    r"((?!(just|only|simply|merely|worry|we|i|our) )\w+ ){0,2}guarantee[ds]?\b"
    f"|{arabic.IDIOMS}",
    re.I,
)
NUMBER = "\\d(?:[\\d,.\u066b\u066c]*\\d)?"


def is_question(text):
    text = fold(text).strip()
    size = len(text.split())
    # Arabic joins small words to their neighbor, so "How we work" is two words.
    return (
        text.endswith(("?", "\u061f"))
        or (bool(QUESTION.match(text)) and 3 <= size <= 20)
        or (bool(ARABIC_QUESTION.match(text)) and 2 <= size <= 20)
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
    weak = [
        q for q, a in questions if a and (DEPENDS.match(fold(a)) or len(fold(a)) < 15)
    ]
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
    for n in re.findall(NUMBER, fold(text)):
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
    # Keep the Arabic short forms for dinar, riyal and doctor with the next word.
    parts = re.split(r"(?<=[.!?\u061f])(?<!\b[\u062f\u0631]\.)\s+", text)
    return [s.strip() for s in parts if s.strip()]


def find_claims(blocks, approved=(), limit=20):
    """Sentences a reviewer should confirm, and whether approved wording covers them."""
    out = []
    for sentence in dict.fromkeys(s for b in blocks for s in sentences(b)):
        text = IDIOMS.sub(" ", fold(sentence))
        kinds = [name for name, pattern in CLAIMS if pattern.search(text)]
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
    return [x for x in dict.fromkeys(found) if fold(x).lower() != fold(fact).lower()]
