"""Command line: python -m linkweaver --vault ... --blog-wp ..."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .matcher import DEFAULT_STOPLIST, MIN_TERM_LEN, analyze
from .report import write_reports
from .sources import fetch_wordpress, load_cache, load_local_posts, save_cache
from .vault import load_vault


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="linkweaver",
        description="Find unlinked mentions of Foundations (Obsidian Publish) pages in blog posts.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    g = p.add_argument_group("Foundations (link targets)")
    g.add_argument("--vault", required=True, help="Path to the Obsidian vault (or the published subfolder)")
    g.add_argument("--foundations-url", default="https://foundations.doctorparadox.net",
                   help="Base URL of the Obsidian Publish site (default: %(default)s)")
    g.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                   help="Skip vault paths matching this glob, e.g. 'Private/*'. Repeatable.")
    g.add_argument("--require-publish-flag", action="store_true",
                   help="Only use notes with 'publish: true' in their properties")

    b = p.add_argument_group("Blog (where links go)")
    src = b.add_mutually_exclusive_group()
    src.add_argument("--blog-wp", metavar="URL", help="WordPress site to pull posts from via REST API")
    src.add_argument("--blog-dir", metavar="DIR", help="Folder of .html/.md posts instead of WordPress")
    b.add_argument("--blog-url", default="", help="With --blog-dir: base URL used to build post links")
    b.add_argument("--include-pages", action="store_true", help="With --blog-wp: also scan WordPress pages")
    b.add_argument("--cache", default=".linkweaver/posts.json",
                   help="Where fetched posts are cached (default: %(default)s)")
    b.add_argument("--refresh", action="store_true", help="Ignore the cache and re-fetch from WordPress")

    m = p.add_argument_group("Matching and output")
    m.add_argument("--stoplist", metavar="FILE", help="Extra terms to never match, one per line")
    m.add_argument("--min-term-length", type=int, default=MIN_TERM_LEN,
                   help="Ignore shorter titles/aliases unless they're acronyms (default: %(default)s)")
    m.add_argument("--min-score", type=float, default=0.0, help="Drop opportunities scoring below this")
    m.add_argument("--gap-min-posts", type=int, default=2,
                   help="A phrase must appear in this many posts to count as a gap (default: %(default)s)")
    m.add_argument("--top", type=int, help="Only list the top N opportunities in the Markdown report")
    m.add_argument("--out", default="reports", help="Output folder (default: %(default)s)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    log = lambda msg: print(msg, file=sys.stderr)

    notes = load_vault(args.vault, args.foundations_url, args.exclude, args.require_publish_flag)
    log(f"Foundations: {len(notes)} pages from {args.vault}")
    if not notes:
        log("No notes found; check --vault / --exclude / --require-publish-flag.")
        return 1

    cache = Path(args.cache)
    if args.blog_dir:
        posts = load_local_posts(args.blog_dir, args.blog_url)
        log(f"Blog: {len(posts)} posts from {args.blog_dir}")
    elif args.blog_wp and (args.refresh or not cache.exists()):
        log(f"Blog: fetching from {args.blog_wp} …")
        types = ("posts", "pages") if args.include_pages else ("posts",)
        posts = fetch_wordpress(args.blog_wp, types, log=log)
        save_cache(posts, cache)
        log(f"Blog: {len(posts)} posts (cached to {cache})")
    elif cache.exists():
        posts = load_cache(cache)
        log(f"Blog: {len(posts)} posts from cache {cache} (use --refresh to re-fetch)")
    else:
        log("Give --blog-wp URL or --blog-dir DIR (no cache found yet).")
        return 2

    stoplist = set(DEFAULT_STOPLIST)
    if args.stoplist:
        stoplist |= {l.strip().lower() for l in Path(args.stoplist).read_text().splitlines()
                     if l.strip() and not l.startswith("#")}

    result = analyze(notes, posts, stoplist, args.min_term_length, args.gap_min_posts)
    result.opportunities = [o for o in result.opportunities if o.score >= args.min_score]
    paths = write_reports(result, args.out, len(notes), len(posts), args.top)
    log(f"{len(result.opportunities)} link opportunities, {len(result.orphans)} orphans, "
        f"{len(result.gaps)} gaps")
    for kind, path in paths.items():
        log(f"  {kind}: {path}")
    return 0
