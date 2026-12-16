"""Command-line entry point:  tldr <github-url>"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import keystore
from .fetch import FetchError, fetch_repo
from .select import DEFAULT_TOKEN_BUDGET, select_files
from .summarize import DEFAULT_MODEL, SummarizeError, build_prompt, summarize
from .url_parser import InvalidRepoURL, parse_github_url


def _log(msg: str, quiet: bool) -> None:
    if not quiet:
        print(msg, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="tldr", description="Summarize a public GitHub repo.")
    ap.add_argument("url", nargs="?", help="GitHub repo link, e.g. https://github.com/owner/repo")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Claude model (default: {DEFAULT_MODEL})")
    ap.add_argument("--budget", type=int, default=DEFAULT_TOKEN_BUDGET,
                    help=f"approx. tokens of file content to send (default: {DEFAULT_TOKEN_BUDGET})")
    ap.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    ap.add_argument("-o", "--out", type=Path, help="also write the summary to this file")
    ap.add_argument("--dry-run", action="store_true",
                    help="don't call the API; print the prompt that would be sent")
    ap.add_argument("-q", "--quiet", action="store_true", help="hide progress messages")
    keys = ap.add_argument_group("API key")
    keys.add_argument("--set-key", action="store_true",
                      help="enter and save a new API key (replaces any saved key)")
    keys.add_argument("--forget-key", action="store_true", help="delete the saved API key")
    args = ap.parse_args(argv)

    if args.forget_key:
        removed = keystore.forget_key()
        print("Saved API key deleted." if removed else "No saved API key to delete.", file=sys.stderr)
        if not args.url:
            return 0
    if args.set_key:
        try:
            keystore.prompt_for_key()
        except keystore.ApiKeyError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 4
        if not args.url:
            return 0
    if not args.url:
        ap.error("a GitHub repo link is required")

    try:
        ref = parse_github_url(args.url)
    except InvalidRepoURL as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

    api_key = None
    if not args.dry_run:
        # Ask for the key up front, so the user isn't prompted after waiting on a clone.
        try:
            api_key = keystore.get_api_key()
        except keystore.ApiKeyError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 4

    _log(f"Cloning {ref.full_name}{' @ ' + ref.branch if ref.branch else ''}...", args.quiet)
    try:
        repo = fetch_repo(ref)
    except FetchError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 3

    with repo:
        ctx = select_files(repo.path, focus=repo.subpath, token_budget=args.budget)
        _log(f"Selected {len(ctx.files)} of {ctx.total_files} files "
             f"(~{ctx.approx_tokens:,} tokens) at {repo.commit[:7]}.", args.quiet)

        if args.dry_run:
            print(build_prompt(ref.full_name, ctx, repo.subpath))
            return 0

        _log(f"Summarizing with {args.model}...", args.quiet)
        try:
            summary = summarize(ref.full_name, ctx, focus=repo.subpath, model=args.model,
                                api_key=api_key)
        except SummarizeError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 4

    text = json.dumps(summary.to_dict(), indent=2) if args.json else summary.to_markdown()
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        _log(f"Saved to {args.out}", args.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())