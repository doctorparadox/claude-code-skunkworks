"""Where blog posts come from: the WordPress REST API, a local folder, or a JSON cache."""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from html import unescape
from pathlib import Path
from urllib.parse import urlencode

USER_AGENT = "linkweaver/0.1 (+https://github.com/doctorparadox/claude-code-skunkworks)"


@dataclass
class Post:
    id: str
    title: str
    url: str
    html: str
    date: str = ""


def _get_json(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8")), resp.headers


def fetch_wordpress(base_url: str, post_types=("posts",), per_page: int = 100, log=None) -> list[Post]:
    """Page through /wp-json/wp/v2/<type>. Falls back to ?rest_route= when
    pretty permalinks are off and /wp-json/ 404s."""
    log = log or (lambda msg: print(msg, file=sys.stderr))
    base = base_url.rstrip("/")
    fields = "id,link,title,content,date"
    posts: list[Post] = []
    for ptype in post_types:
        styles = [
            lambda q: f"{base}/wp-json/wp/v2/{ptype}?{urlencode(q)}",
            lambda q: f"{base}/?{urlencode({'rest_route': f'/wp/v2/{ptype}', **q})}",
        ]
        for i, build in enumerate(styles):
            try:
                page, total_pages = 1, 1
                while page <= total_pages:
                    data, headers = _get_json(build({"per_page": per_page, "page": page, "_fields": fields}))
                    total_pages = int(headers.get("X-WP-TotalPages") or 1)
                    for item in data:
                        posts.append(Post(
                            id=f"{ptype}:{item['id']}",
                            title=unescape(item.get("title", {}).get("rendered", "")),
                            url=item.get("link", ""),
                            html=item.get("content", {}).get("rendered", ""),
                            date=item.get("date", ""),
                        ))
                    log(f"  {ptype}: page {page}/{total_pages}")
                    page += 1
                break
            except urllib.error.HTTPError as e:
                if e.code == 404 and i == 0:
                    log(f"  /wp-json/ returned 404, trying ?rest_route= instead")
                    continue
                raise
    return posts


_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)


def load_local_posts(folder: str | Path, base_url: str = "") -> list[Post]:
    """Read .html/.htm/.md files. Markdown is passed through as-is (its
    [text](url) links are converted so they count as existing links)."""
    root = Path(folder)
    posts = []
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in (".html", ".htm", ".md"):
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(root).with_suffix("").as_posix()
        if path.suffix.lower() == ".md":
            title = next((l[2:].strip() for l in raw.splitlines() if l.startswith("# ")), path.stem)
            html = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', raw)
            html = "\n".join(f"<p>{para}</p>" for para in html.split("\n\n"))
        else:
            m = _H1_RE.search(raw) or _TITLE_RE.search(raw)
            title = unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else path.stem
            html = raw
        url = f"{base_url.rstrip('/')}/{rel}/" if base_url else path.as_posix()
        posts.append(Post(id=f"file:{rel}", title=title, url=url, html=html))
    return posts


def save_cache(posts: list[Post], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps([asdict(p) for p in posts], ensure_ascii=False, indent=1), encoding="utf-8")


def load_cache(path: str | Path) -> list[Post]:
    return [Post(**p) for p in json.loads(Path(path).read_text(encoding="utf-8"))]
