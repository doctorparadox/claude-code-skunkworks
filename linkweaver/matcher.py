"""Find unlinked mentions of Foundations terms in blog posts, and score them."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from urllib.parse import unquote, urlsplit

from .sources import Post
from .textextract import extract
from .vault import Note

DEFAULT_STOPLIST = {
    "home", "index", "readme", "untitled", "about", "notes", "note", "todo",
    "inbox", "template", "templates", "the", "and", "this", "that", "with",
}
MIN_TERM_LEN = 4


@dataclass
class Opportunity:
    post: Post
    note: Note
    term: str  # the title/alias that matched
    matched_text: str  # the text as it appears in the post
    mentions: int
    context: str
    score: float = 0.0


@dataclass
class Analysis:
    opportunities: list[Opportunity]
    existing: dict[str, list[Post]]  # note url -> posts already linking to it
    backlinked: dict[str, list[Post]]  # note url -> posts the note already links to
    orphans: list[Note]
    gaps: list[tuple[str, int]]  # (phrase, number of posts) with no Foundations page
    ambiguous: dict[str, list[Note]] = field(default_factory=dict)
    skipped_terms: list[str] = field(default_factory=list)


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = unquote(parts.path.replace("+", " ")).rstrip("/").lower()
    host = parts.netloc.lower().removeprefix("www.")
    return f"{host}{path}"


def _is_acronym(term: str) -> bool:
    letters = [c for c in term if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters) and " " not in term


def derived_variants(title: str) -> list[str]:
    """Shorter names a post is likely to use for a page title, e.g.
    "artificial intelligence (AI)" -> "artificial intelligence", "AI";
    "The New Deal" -> "New Deal"; "World War II Timeline" -> "World War II"."""
    return [v for tier in _derived_tiers(title) for v in tier]


def _derived_tiers(title: str) -> tuple[list[str], list[str]]:
    # Second tier: names borrowed from a timeline page, which lose to any other
    # page's claim ("New Deal" means "The New Deal", not "New Deal Timeline").
    main, timeline = [], []
    m = re.match(r"^(.*\S)\s*\(([^)]+)\)$", title)
    if m:
        main.append(m.group(1))
        if _is_acronym(m.group(2)):
            main.append(m.group(2))
    for base in [title, *main]:
        if base.lower().startswith("the ") and len(base) > 4:
            main.append(base[4:])
    for base in [title, *main]:
        if base.lower().endswith(" timeline") and len(base) > 9:
            timeline.append(base[:-9])
    dedupe = lambda xs, seen: [x for x in dict.fromkeys(xs) if x != title and x not in seen]
    main = dedupe(main, ())
    return main, dedupe(timeline, main)


def build_terms(notes: list[Note], stoplist: set[str], min_len: int = MIN_TERM_LEN):
    """Map lowercased term -> (term, note). Titles and aliases come first; derived
    variants only fill in names nobody claimed explicitly. Acronyms (e.g. GDP)
    are kept even if short and are matched case-sensitively."""
    terms: dict[str, tuple[str, Note]] = {}
    ambiguous: dict[str, list[Note]] = defaultdict(list)
    skipped: list[str] = []
    explicit = [(n, t) for n in notes for t in [n.title, *n.aliases]]
    tiers = [_derived_tiers(" ".join(n.title.split())) for n in notes]
    proper = {(t.lower(), id(n)) for n, (main, tl) in zip(notes, tiers) if n.title.lower().startswith("the ")
              for t in [*main, *tl] if t[:1].isupper()}
    derived = [(n, t) for n, (main, _) in zip(notes, tiers) for t in main]
    from_timelines = [(n, t) for n, (_, tl) in zip(notes, tiers) for t in tl]
    for pass_no, candidates in enumerate((explicit, derived, from_timelines)):
        claimed = set(terms) | set(ambiguous)
        for note, term in candidates:
            term = " ".join(term.split())
            key = term.lower()
            if not term or key in stoplist or (len(term) < min_len and not _is_acronym(term)):
                skipped.append(term)
                continue
            if pass_no > 0 and key in claimed:
                continue
            if key in ambiguous:
                if note not in ambiguous[key]:
                    ambiguous[key].append(note)
                continue
            if key in terms and terms[key][1] is not note:
                ambiguous[key] = [terms.pop(key)[1], note]
                continue
            terms[key] = (term, note)
    proper_keys = {key for key, (_, note) in terms.items() if (key, id(note)) in proper}
    return terms, dict(ambiguous), skipped, proper_keys


def _compile(terms: dict[str, tuple[str, Note]], proper: set[str] = frozenset()):
    def alternation(keys):
        keys = sorted(keys, key=len, reverse=True)
        return "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in keys)

    suffix = r"(?:'s|’s|s|es)?"
    # "Donald Trump Jr" is a different person from "Donald Trump".
    bound_l, bound_r = r"(?<![\w\-])", r"(?![\w\-])(?!,?\s+(?:Jr|Sr)\b)"
    # Terms match any capitalization ("Communism" / "communism"), except the
    # short form of a "The ..." title: that "The" marks a proper noun, so
    # "Enlightenment" (from "The Enlightenment") skips "spiritual enlightenment".
    acr = [original for original, _ in terms.values() if _is_acronym(original)]
    cased = [original for key, (original, _) in terms.items() if key in proper and not _is_acronym(original)]
    rest = [key for key, (original, _) in terms.items() if key not in proper and not _is_acronym(original)]
    patterns = []
    if rest:
        patterns.append(re.compile(f"{bound_l}({alternation(rest)}){suffix}{bound_r}", re.I))
    if cased:
        patterns.append(re.compile(f"{bound_l}({alternation(cased)}){suffix}{bound_r}"))
    if acr:
        patterns.append(re.compile(f"{bound_l}({alternation(acr)})s?{bound_r}"))
    return patterns


_NEXT_CAPITALIZED = re.compile(r"[ \t]+[A-Z][a-z]")


def _find_mentions(text: str, patterns, terms) -> dict[str, list[re.Match]]:
    hits = []
    for pat in patterns:
        hits.extend(pat.finditer(text))
    # Longest match wins where matches overlap ("Federal Reserve Act" over "Federal Reserve").
    hits.sort(key=lambda m: (m.start(), -(m.end() - m.start())))
    by_term: dict[str, list[re.Match]] = defaultdict(list)
    last_end = -1
    for m in hits:
        if m.start() < last_end:
            continue
        key = " ".join(m.group(1).split()).lower()
        # A dictionary term that opens a longer capitalized name is part of that
        # name: "voting rights" in "Voting Rights Act", "civil rights" in "Civil Rights Division".
        if key in terms and terms[key][0] == key and m.group(0)[0].isupper() \
                and _NEXT_CAPITALIZED.match(text, m.end()):
            continue
        if key in terms:
            by_term[key].append(m)
            last_end = m.end()
    return by_term


def _context(text: str, m: re.Match, width: int = 70) -> str:
    start, end = max(0, m.start() - width), min(len(text), m.end() + width)
    snippet = text[start:m.start()] + "**" + m.group(0) + "**" + text[m.end():end]
    snippet = " ".join(snippet.split())
    return ("…" if start > 0 else "") + snippet + ("…" if end < len(text) else "")


_PHRASE_RE = re.compile(
    r"(?<![\w.])((?:[A-Z][a-z]+|[A-Z]{2,})(?:\s+(?:of|the|and|for|on|in|de|von)){0,1}"
    r"(?:\s+(?:[A-Z][a-z]+|[A-Z]{2,})){1,3})(?![\w])"
)
_PHRASE_NOISE = {"The", "A", "An", "This", "That", "In", "On", "And", "But", "It", "I", "We", "If", "So", "My"}
# Job titles in front of names ("President Trump") and on their own aren't topics.
_ROLE_PREFIX = re.compile(
    r"^(?:(?:Former|Acting|Then)\s+)?(?:President|Vice\s+President|Senator|Sen|Rep|Representative|Gov|Governor|"
    r"Judge|Justice|Chief\s+Justice|Secretary|Attorney\s+General|Special\s+Counsel|General|Speaker|"
    r"Mr|Mrs|Ms|Dr|Prime\s+Minister|Leader)(?:\s+|$)"
)


def _candidate_phrases(text: str) -> set[str]:
    out = set()
    for line in text.split("\n"):
        for m in _PHRASE_RE.finditer(line):
            words = m.group(1).split()
            while words and words[0] in _PHRASE_NOISE:
                words = words[1:]
            words = _ROLE_PREFIX.sub("", " ".join(words)).split()
            if len(words) >= 2:
                out.add(" ".join(words))
    return out


def analyze(
    notes: list[Note],
    posts: list[Post],
    stoplist: set[str] | None = None,
    min_len: int = MIN_TERM_LEN,
    gap_min_posts: int = 2,
    gap_limit: int = 50,
) -> Analysis:
    stoplist = {s.lower() for s in (stoplist if stoplist is not None else DEFAULT_STOPLIST)}
    terms, ambiguous, skipped, proper = build_terms(notes, stoplist, min_len)
    patterns = _compile(terms, proper)
    note_by_url = {normalize_url(n.url): n for n in notes}
    post_by_url = {normalize_url(p.url): p for p in posts if p.url}

    raw: list[Opportunity] = []
    existing: dict[str, list[Post]] = defaultdict(list)
    df: Counter = Counter()  # term -> number of posts mentioning it (for IDF)
    phrase_df: Counter = Counter()

    for post in posts:
        doc = extract(post.html)
        linked = {note_by_url[u].url for u in {normalize_url(h) for h in doc.hrefs} if u in note_by_url}
        for url in linked:
            existing[url].append(post)
        phrase_df.update(_candidate_phrases(doc.text))
        # One opportunity per target page per post, even if several aliases match.
        per_note: dict[str, Opportunity] = {}
        for key, matches in _find_mentions(doc.text, patterns, terms).items():
            df[key] += 1
            original, note = terms[key]
            if note.url in linked:
                continue
            opp = per_note.get(note.url)
            if opp is None:
                per_note[note.url] = Opportunity(
                    post=post, note=note, term=original, matched_text=matches[0].group(0),
                    mentions=len(matches), context=_context(doc.text, matches[0]),
                )
            else:
                opp.mentions += len(matches)
        raw.extend(per_note.values())

    n_posts = max(1, len(posts))
    for opp in raw:
        key = opp.term.lower()
        idf = math.log((n_posts + 1) / (df[key] + 1)) + 1
        specificity = 1 + 0.25 * (len(key.split()) - 1)
        # A one-word lowercase title ("ideology") is a dictionary word: it shows
        # up constantly and is a weaker link than a name or a phrase.
        if " " not in key and opp.term == opp.term.lower():
            specificity *= 0.6
        opp.score = round(idf * (1 + 0.5 * math.log(min(opp.mentions, 10))) * specificity, 2)
    raw.sort(key=lambda o: (-o.score, o.post.title, o.note.title))

    backlinked: dict[str, list[Post]] = {}
    for note in notes:
        linked = [post_by_url[u] for u in {normalize_url(x) for x in note.outbound_urls} if u in post_by_url]
        if linked:
            backlinked[note.url] = linked

    touched = {o.note.url for o in raw} | set(existing) | set(backlinked)
    orphans = [n for n in notes if n.url not in touched]

    known = set(terms) | set(ambiguous) | {s.lower() for s in skipped}
    gaps = [(p, c) for p, c in phrase_df.most_common() if c >= gap_min_posts and p.lower() not in known]

    return Analysis(
        opportunities=raw, existing=dict(existing), backlinked=backlinked, orphans=orphans,
        gaps=gaps[:gap_limit], ambiguous=ambiguous, skipped_terms=skipped,
    )
