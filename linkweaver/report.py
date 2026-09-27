"""Write the analysis as Markdown (readable in Obsidian), CSV and JSON."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path

from .matcher import Analysis


def _cell(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def to_markdown(a: Analysis, n_notes: int, n_posts: int, top: int | None = None) -> str:
    opps = a.opportunities[:top] if top else a.opportunities
    out = [
        f"# Link opportunities — {date.today().isoformat()}",
        "",
        f"Scanned **{n_posts}** blog posts against **{n_notes}** Foundations pages.",
        "",
        f"- **{len(a.opportunities)}** unlinked mentions across "
        f"**{len({o.post.url for o in a.opportunities})}** posts",
        f"- **{sum(len(v) for v in a.existing.values())}** existing blog → Foundations links",
        f"- **{len(a.orphans)}** Foundations pages with no blog connection yet",
        f"- **{len(a.gaps)}** recurring names/phrases with no Foundations page",
        "",
        "Score = rarity across the blog × how often the post mentions it × phrase length. "
        "Link the first mention; higher scores first.",
        "",
        "## Blog → Foundations: links to add",
        "",
    ]
    by_post = defaultdict(list)
    for o in opps:
        by_post[o.post.url].append(o)
    ranked_posts = sorted(by_post.values(), key=lambda os: -max(o.score for o in os))
    for group in ranked_posts:
        p = group[0].post
        out += [f"### [{_cell(p.title) or p.url}]({p.url})", "",
                "| Score | Mentions | Link text | → Foundations page | Context |",
                "|---:|---:|---|---|---|"]
        for o in group:
            out.append(f"| {o.score} | {o.mentions} | {_cell(o.matched_text)} | "
                       f"[{_cell(o.note.title)}]({o.note.url}) | {_cell(o.context)} |")
        out.append("")

    out += ["## Foundations → Blog: posts each page could point to", "",
            "Pages whose topic comes up in posts they don't link to yet.", ""]
    by_note = defaultdict(list)
    for o in a.opportunities:
        by_note[o.note.url].append(o)
    for url, group in sorted(by_note.items(), key=lambda kv: -len(kv[1])):
        note = group[0].note
        already = {p.url for p in a.backlinked.get(url, [])}
        posts = [o.post for o in sorted(group, key=lambda o: -o.score) if o.post.url not in already]
        if not posts:
            continue
        out.append(f"- **[{_cell(note.title)}]({note.url})** — {len(posts)} post(s): " +
                   ", ".join(f"[{_cell(p.title)}]({p.url})" for p in posts[:8]) +
                   (" …" if len(posts) > 8 else ""))
    out.append("")

    out += ["## Orphans: Foundations pages no post mentions or links to", ""]
    out += [f"- [{_cell(n.title)}]({n.url})" for n in sorted(a.orphans, key=lambda n: n.rel_path)] or ["_None._"]
    out += ["", "## Gaps: recurring names/phrases without a Foundations page", "",
            "Capitalized phrases that show up in several posts. Candidates for new pages "
            "(or for aliases on existing ones).", "",
            "| Phrase | Posts |", "|---|---:|"]
    out += [f"| {_cell(p)} | {c} |" for p, c in a.gaps] or ["| _none_ | |"]
    if a.ambiguous:
        out += ["", "## Ambiguous terms (skipped)", "",
                "These titles/aliases belong to more than one page, so they aren't matched:", ""]
        out += [f"- `{t}` → " + ", ".join(n.rel_path for n in ns) for t, ns in sorted(a.ambiguous.items())]
    out.append("")
    return "\n".join(out)


def write_reports(a: Analysis, out_dir: str | Path, n_notes: int, n_posts: int, top: int | None = None) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"markdown": out / "link-opportunities.md", "csv": out / "link-opportunities.csv",
             "json": out / "link-opportunities.json"}
    paths["markdown"].write_text(to_markdown(a, n_notes, n_posts, top), encoding="utf-8")
    with paths["csv"].open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["score", "mentions", "post_title", "post_url", "link_text", "foundations_title",
                    "foundations_url", "context"])
        for o in a.opportunities:
            w.writerow([o.score, o.mentions, o.post.title, o.post.url, o.matched_text, o.note.title,
                        o.note.url, o.context])
    paths["json"].write_text(json.dumps({
        "opportunities": [{
            "score": o.score, "mentions": o.mentions, "post_title": o.post.title, "post_url": o.post.url,
            "link_text": o.matched_text, "term": o.term, "foundations_title": o.note.title,
            "foundations_url": o.note.url, "context": o.context,
        } for o in a.opportunities],
        "existing_links": {u: [p.url for p in ps] for u, ps in a.existing.items()},
        "orphans": [n.url for n in a.orphans],
        "gaps": [{"phrase": p, "posts": c} for p, c in a.gaps],
        "ambiguous": {t: [n.rel_path for n in ns] for t, ns in a.ambiguous.items()},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return paths
