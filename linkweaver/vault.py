"""Read an Obsidian vault and describe each published note as a link target."""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

SKIP_DIRS = {".obsidian", ".trash", ".git"}
URL_RE = re.compile(r"https?://[^\s)\]>\"'|]+")


@dataclass
class Note:
    title: str
    rel_path: str  # vault-relative, without .md, forward slashes
    url: str
    aliases: list[str] = field(default_factory=list)
    outbound_urls: list[str] = field(default_factory=list)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Minimal YAML front-matter reader: scalars, inline lists and dash lists.

    Good enough for Obsidian properties like aliases/publish/permalink without
    pulling in a YAML dependency.
    """
    if not text.startswith("---"):
        return {}, text
    lines = text.split("\n")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return {}, text
    data: dict = {}
    key = None
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        dash = re.match(r"^\s*-\s*(.*)$", line)
        if dash and key is not None:
            if not isinstance(data.get(key), list):
                data[key] = []
            data[key].append(_scalar(dash.group(1)))
            continue
        kv = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
        if not kv:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        if value.startswith("[") and value.endswith("]"):
            data[key] = [_scalar(v) for v in _split_inline_list(value[1:-1])]
        elif value == "":
            data[key] = None
        else:
            data[key] = _scalar(value)
    return data, "\n".join(lines[end + 1:])


def _split_inline_list(s: str) -> list[str]:
    out, buf, quote_ch = [], [], None
    for ch in s:
        if quote_ch:
            buf.append(ch)
            if ch == quote_ch:
                quote_ch = None
        elif ch in "\"'":
            quote_ch = ch
            buf.append(ch)
        elif ch == ",":
            out.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        out.append("".join(buf).strip())
    return out


def _scalar(v: str):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    low = v.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    return v


def publish_url(base_url: str, rel_path: str, permalink: str | None = None) -> str:
    """Obsidian Publish style URL: spaces become '+', other characters are percent-encoded."""
    path = permalink.strip("/") if permalink else rel_path
    encoded = "/".join(quote(seg.replace(" ", "+"), safe="+()") for seg in path.split("/"))
    return f"{base_url.rstrip('/')}/{encoded}"


def load_vault(
    vault_dir: str | Path,
    base_url: str,
    exclude: list[str] | None = None,
    require_publish_flag: bool = False,
) -> list[Note]:
    """Load notes that would appear on the published site.

    Notes with `publish: false` are always skipped. With require_publish_flag,
    only notes with `publish: true` are kept (for vaults that opt in per note).
    `exclude` takes glob patterns matched against the vault-relative path.
    """
    root = Path(vault_dir)
    if not root.is_dir():
        raise FileNotFoundError(f"Vault folder not found: {root}")
    exclude = exclude or []
    notes: list[Note] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        rel_str = rel.with_suffix("").as_posix()
        if any(fnmatch.fnmatch(rel.as_posix(), pat) or fnmatch.fnmatch(rel_str, pat) for pat in exclude):
            continue
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        publish = meta.get("publish")
        if publish is False or (require_publish_flag and publish is not True):
            continue
        aliases = meta.get("aliases") or meta.get("alias") or []
        if isinstance(aliases, str):
            aliases = [aliases]
        permalink = meta.get("permalink") if isinstance(meta.get("permalink"), str) else None
        notes.append(Note(
            title=path.stem,
            rel_path=rel_str,
            url=publish_url(base_url, rel_str, permalink),
            aliases=[str(a) for a in aliases if str(a).strip()],
            outbound_urls=URL_RE.findall(body),
        ))
    return notes
