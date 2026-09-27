# claude-code-skunkworks

Small experimental tools. First up: **linkweaver**.

## linkweaver: interlink the blog and Foundations

Finds places where [doctorparadox.net](https://doctorparadox.net/) posts mention a
[Foundations](https://foundations.doctorparadox.net/Home) page without linking to it,
and writes a ranked to-do list.

**What the report contains**

1. **Blog → Foundations: links to add.** For each post: which terms to link, where to link them,
   how often the term appears and a snippet showing the first mention.
2. **Foundations → Blog.** For each Foundations page, the posts that discuss its topic, so the page
   can link back to them.
3. **Orphans.** Foundations pages that no post mentions or links to.
4. **Gaps.** Names and phrases (e.g. "Elon Musk", "Silicon Valley") that recur across posts but have
   no Foundations page. These are ideas for new pages or aliases.

The report comes as `link-opportunities.md`, which is readable in Obsidian, plus `.csv` for a
spreadsheet and `.json` for scripts.

### How it works

- **Link targets** come from your **local Obsidian vault**: every note's title plus its `aliases`
  property. Adding aliases to a page (`aliases: [the Fed, Fed]`) is how you teach the tool other names
  for it. Notes with `publish: false` are skipped. Use `--exclude 'Private/*'` for folders you
  don't publish, or `--require-publish-flag` if you mark published notes with `publish: true`.
- **Page URLs** follow the Obsidian Publish pattern
  `https://foundations.doctorparadox.net/Folder/Note+Title`. A `permalink` property overrides it.
- **Blog posts** come from the WordPress REST API (`/wp-json/wp/v2/posts`, with a `?rest_route=`
  fallback). They're cached in `.linkweaver/posts.json`, so later runs work offline; use `--refresh`
  to re-fetch.
- **Matching** is case-insensitive, whole-word, and tolerates plurals and possessives ("Keynes's").
  The longest phrase wins ("Federal Reserve Act" beats "Federal Reserve"). All-caps terms such as
  `GDP` are case-sensitive. Text that's already a link, code blocks and the post headline are ignored.
  A post that already links to a page never gets that page suggested again.
- **Score** is higher when a term is rare across the blog, when the post mentions it several times,
  and when it's a multi-word phrase. Generic terms that appear everywhere sink to the bottom.

### Usage

Requires Python 3.10+ and nothing else (standard library only).

```bash
# First run: fetch posts and write reports/ (adjust the vault path)
python -m linkweaver \
  --vault ~/Obsidian/Foundations \
  --blog-wp https://doctorparadox.net

# Later runs reuse the cache; add --refresh after publishing new posts
python -m linkweaver --vault ~/Obsidian/Foundations --blog-wp https://doctorparadox.net --refresh

# Handy options
#   --exclude 'Templates/*'   skip vault folders (repeatable)
#   --stoplist stop.txt       terms never to match, one per line
#   --min-score 2             hide weak suggestions
#   --top 100                 cap the Markdown list (CSV/JSON keep everything)
#   --include-pages           scan WordPress pages too, not just posts
#   --out ~/Obsidian/Foundations/_meta   write the report straight into the vault
```

You can also scan a folder of exported `.html`/`.md` posts:
`--blog-dir ./export --blog-url https://doctorparadox.net`.

Or install it as a command: `pip install -e .` and then run `linkweaver --help`.

### Tests

```bash
pip install pytest && python -m pytest
```

The tests use a small fixture vault and posts in `tests/fixtures/`, plus a fake local WordPress
server that checks pagination and the `?rest_route=` fallback.

### Known limits / ideas for v2

- It hasn't been run against the live sites yet: the development sandbox couldn't reach
  doctorparadox.net. The first real run is the real test. Expect to tune the stoplist and aliases.
- It reads Foundations from the vault, not the live Publish site. If the vault contains notes you don't
  publish, exclude them or they'll be suggested as links to pages that 404.
- One-word titles that are common English words (e.g. a note called "Power") will produce noise.
  Put them in a stoplist, or rely on the score pushing them down.
- Possible next steps: a weekly scheduled run that only reports new posts, auto-inserting links via
  the WordPress API (with review), and automatically adding the "posts that mention this" backlinks
  to Foundations notes.
