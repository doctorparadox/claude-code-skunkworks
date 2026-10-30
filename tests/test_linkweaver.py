import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from linkweaver.cli import main
from linkweaver.matcher import analyze, normalize_url
from linkweaver.sources import fetch_wordpress, load_local_posts
from linkweaver.textextract import extract
from linkweaver.vault import load_vault, parse_frontmatter, publish_url

FIX = Path(__file__).parent / "fixtures"
BASE = "https://foundations.doctorparadox.net"


@pytest.fixture
def notes():
    return load_vault(FIX / "vault", BASE)


@pytest.fixture
def posts():
    return load_local_posts(FIX / "posts", "https://doctorparadox.net/posts")


def by_title(opps):
    return {(o.post.title, o.note.title): o for o in opps}


def test_frontmatter_forms():
    meta, body = parse_frontmatter("---\na: [x, \"y, z\"]\nb:\n  - one\n  - two\nc: false\nd: hi\n---\nbody")
    assert meta == {"a": ["x", "y, z"], "b": ["one", "two"], "c": False, "d": "hi"}
    assert body == "body"
    assert parse_frontmatter("no front matter") == ({}, "no front matter")


def test_publish_url():
    assert publish_url(BASE, "Concepts/Overton Window") == f"{BASE}/Concepts/Overton+Window"
    assert publish_url(BASE + "/", "People/Émile Durkheim") == f"{BASE}/People/%C3%89mile+Durkheim"
    assert publish_url(BASE, "x/y", permalink="/custom-slug") == f"{BASE}/custom-slug"


def test_vault_skips_unpublished_and_config(notes):
    titles = {n.title for n in notes}
    assert "Secret Project" not in titles
    assert "Federal Reserve" in titles and "Lonely Page" in titles
    assert not any(".obsidian" in n.rel_path for n in notes)


def test_vault_exclude_and_publish_flag():
    assert {n.title for n in load_vault(FIX / "vault", BASE, exclude=["People/*"])}.isdisjoint(
        {"John Maynard Keynes", "Lonely Page"})
    assert [n.title for n in load_vault(FIX / "vault", BASE, require_publish_flag=True)] == ["Mental Models"]


def test_extract_ignores_links_and_code():
    doc = extract('<p>See <a href="/x">Linked Term</a> and more</p><pre>Code Term</pre><code>x</code>')
    assert "Linked Term" not in doc.text and "Code Term" not in doc.text
    assert "Headline" not in extract("<h1>Headline</h1><p>x</p>").text
    assert "See" in doc.text and "and more" in doc.text
    assert doc.hrefs == ["/x"]


def test_normalize_url_plus_vs_percent():
    assert normalize_url(f"{BASE}/Concepts/Overton+Window/") == normalize_url(f"{BASE}/concepts/Overton%20Window")


def test_opportunities(notes, posts):
    a = analyze(notes, posts)
    opps = by_title(a.opportunities)

    fed = "Why the Fed Raised Rates"
    # Longest match wins: "Federal Reserve Act" is not also counted as "Federal Reserve".
    assert opps[(fed, "Federal Reserve Act")].mentions == 1
    # "Federal Reserve" + "the Fed" roll up into one opportunity; the <h1> headline is skipped.
    assert opps[(fed, "Federal Reserve")].mentions == 2
    assert opps[(fed, "Federal Reserve")].matched_text == "Federal Reserve"
    assert (fed, "John Maynard Keynes") in opps
    assert opps[(fed, "GDP")].matched_text == "GDP"
    # Already linked in the post -> not an opportunity, but recorded as existing.
    assert (fed, "Overton Window") not in opps
    assert f"{BASE}/Concepts/Overton+Window" in a.existing
    # <pre> content never matches; removed link text shows as a marker in context.
    assert "the […] keeps" in opps[(fed, "GDP")].context

    cw = "Culture Wars & Keynes"
    assert opps[(cw, "Overton Window")].matched_text == "window of discourse"
    assert opps[(cw, "John Maynard Keynes")].matched_text == "John Maynard Keynes's"
    assert opps[(cw, "Mental Models")].mentions == 2
    assert (cw, "GDP") not in opps  # acronyms are case-sensitive


def test_linked_post_and_stoplist(notes, posts):
    opps = by_title(analyze(notes, posts).opportunities)
    # notes.md already links the Fed; "Keynesian" is not "Keynes"; "Home" is stoplisted.
    assert not any(post == "Short Note" for post, _ in opps)


def test_ambiguous_terms_are_dropped(notes, posts):
    notes[0].aliases.append("Keynes")  # now two pages claim "Keynes"
    a = analyze(notes, posts)
    assert "keynes" in a.ambiguous


def test_orphans_backlinks_and_gaps(notes, posts):
    a = analyze(notes, posts)
    orphans = {n.title for n in a.orphans}
    assert "Lonely Page" in orphans and "Federal Reserve" not in orphans
    # Overton Window's note body links to the culture-wars post.
    assert [p.title for p in a.backlinked[f"{BASE}/Concepts/Overton+Window"]] == ["Culture Wars & Keynes"]
    gaps = dict(a.gaps)
    assert gaps.get("Elon Musk") == 2 and gaps.get("Silicon Valley") == 2
    assert "Charlie Munger" not in gaps  # only in one post


def test_scoring_prefers_rare_terms(notes, posts):
    opps = by_title(analyze(notes, posts).opportunities)
    # Keynes appears in both non-linking posts; Federal Reserve Act only in one.
    assert opps[("Why the Fed Raised Rates", "Federal Reserve Act")].score > \
        opps[("Why the Fed Raised Rates", "John Maynard Keynes")].score


class _FakeWP(BaseHTTPRequestHandler):
    items = [{"id": i, "link": f"https://blog.test/p{i}/", "title": {"rendered": f"Post &#8211; {i}"},
              "content": {"rendered": f"<p>About GDP {i}</p>"}, "date": "2026-01-01"} for i in range(5)]

    def do_GET(self):
        parts = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(parts.query).items()}
        if parts.path == "/wp-json/wp/v2/posts" and not self.server.pretty_off:
            pass
        elif parts.path == "/" and q.get("rest_route") == "/wp/v2/posts":
            pass
        else:
            self.send_response(404)
            self.end_headers()
            return
        per, page = int(q["per_page"]), int(q["page"])
        body = json.dumps(self.items[(page - 1) * per: page * per]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-WP-TotalPages", str(-(-len(self.items) // per)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.mark.parametrize("pretty_off", [False, True])
def test_fetch_wordpress_paginates(pretty_off):
    server = HTTPServer(("127.0.0.1", 0), _FakeWP)
    server.pretty_off = pretty_off
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        posts = fetch_wordpress(f"http://127.0.0.1:{server.server_port}", per_page=2, log=lambda m: None)
    finally:
        server.shutdown()
    assert [p.url for p in posts] == [f"https://blog.test/p{i}/" for i in range(5)]
    assert posts[0].title == "Post – 0" and posts[0].id == "posts:0"


def test_cli_end_to_end(tmp_path, capsys):
    rc = main(["--vault", str(FIX / "vault"), "--blog-dir", str(FIX / "posts"),
               "--blog-url", "https://doctorparadox.net/posts", "--out", str(tmp_path)])
    assert rc == 0
    md = (tmp_path / "link-opportunities.md").read_text()
    assert "## Blog → Foundations: links to add" in md
    assert "[Federal Reserve Act](https://foundations.doctorparadox.net/Concepts/Federal+Reserve+Act)" in md
    assert "Lonely Page" in md and "Elon Musk" in md
    rows = (tmp_path / "link-opportunities.csv").read_text().splitlines()
    assert rows[0].startswith("score,mentions,post_title")
    assert len(rows) > 5
    data = json.loads((tmp_path / "link-opportunities.json").read_text())
    assert data["opportunities"][0]["score"] >= data["opportunities"][-1]["score"]


def test_derived_variants():
    from linkweaver.matcher import derived_variants
    assert derived_variants("artificial intelligence (AI)") == ["artificial intelligence", "AI"]
    assert derived_variants("free speech (1A)") == ["free speech"]
    assert derived_variants("The New Deal") == ["New Deal"]
    assert derived_variants("World War II Timeline") == ["World War II"]
    assert derived_variants("Donald Trump") == []


def _note(title, folder="Concepts", aliases=()):
    from linkweaver.vault import Note
    rel = f"{folder}/{title}"
    return Note(title=title, rel_path=rel, url=publish_url(BASE, rel), aliases=list(aliases))


def _post(html, i=0):
    from linkweaver.sources import Post
    return Post(id=str(i), title=f"P{i}", url=f"https://doctorparadox.net/p{i}/", html=html)


def test_real_world_title_patterns():
    notes = [_note("artificial intelligence (AI)"), _note("The Supreme Court"),
             _note("World War II Timeline", "Timelines"), _note("World War II", "Events"),
             _note("Donald Trump", "People"), _note("The New Deal", "Events"),
             _note("New Deal Timeline", "Timelines")]
    a = analyze(notes, [_post("<p>AI and a Supreme Court ruling after World War II. "
                              "Donald Trump Jr met Donald Trump. A New Deal program.</p>")])
    got = {(o.matched_text, o.note.rel_path) for o in a.opportunities}
    assert ("AI", "Concepts/artificial intelligence (AI)") in got
    assert ("Supreme Court", "Concepts/The Supreme Court") in got
    # The explicit "World War II" page beats the variant derived from the timeline.
    assert ("World War II", "Events/World War II") in got
    assert ("New Deal", "Events/The New Deal") in got
    trump = next(o for o in a.opportunities if o.note.title == "Donald Trump")
    assert trump.mentions == 1 and "Jr met **Donald Trump**" in trump.context
    assert not a.ambiguous


def test_dictionary_words_rank_below_names():
    notes = [_note("ideology"), _note("Robert Mueller", "People")]
    # Like the real Russia-cast post: a generic word 50+ times, a name a few times.
    posts = [_post("<p>" + "ideology " * 50 + " Robert Mueller. " * 3 + "</p>")]
    opps = {o.note.title: o.score for o in analyze(notes, posts).opportunities}
    assert opps["Robert Mueller"] > opps["ideology"]


def test_gap_phrases_drop_job_titles():
    posts = [_post("<p>President Trump and Vice President Vance met Special Counsel Jack Smith.</p>", i)
             for i in range(2)]
    gaps = dict(analyze([_note("Unrelated Page")], posts).gaps)
    assert "Jack Smith" in gaps
    assert not {"President Trump", "Vice President", "Vice President Vance", "Special Counsel"} & set(gaps)


def test_publish_url_keeps_parentheses():
    assert publish_url(BASE, "Dictionaries/Politics/free speech (1A)") == \
        f"{BASE}/Dictionaries/Politics/free+speech+(1A)"


def test_case_rules_for_proper_nouns_and_dictionary_terms():
    notes = [_note("The Enlightenment", "Events"), _note("voting rights"), _note("Reconstruction", "Events")]
    a = analyze(notes, [_post("<p>Spiritual enlightenment. The Voting Rights Act passed. "
                              "Voting rights matter. Economic reconstruction began.</p>")])
    got = {(o.note.title, o.matched_text) for o in a.opportunities}
    # Plain capitalized titles still match lowercase ("Reconstruction" / "reconstruction");
    # only "The ..." short forms are proper nouns.
    assert got == {("voting rights", "Voting rights"), ("Reconstruction", "reconstruction")}
