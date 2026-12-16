# repo-tldr

Give it a public GitHub repo link and get back a short summary covering:

1. What the project is about
2. The tech stack
3. How the code is laid out
4. How to run it
5. Key files and entry points

## Setup

Needs Python 3.10+ and `git` on your PATH.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
export ANTHROPIC_API_KEY=sk-ant-...                   # from console.anthropic.com
```

## Usage

```bash
tldr https://github.com/pallets/flask
tldr https://github.com/owner/repo/tree/dev/src/core   # branch + folder focus
tldr https://github.com/owner/repo --json -o tldr.json # JSON, saved to a file
tldr https://github.com/owner/repo --dry-run           # show the prompt, no API call
```

| Option | What it does |
|---|---|
| `--model NAME` | Claude model to use (default `claude-sonnet-5-5`, or set `TLDR_MODEL`) |
| `--budget N` | Approx. tokens of file content to send (default 40,000) |
| `--json` | Print JSON instead of Markdown |
| `-o FILE` | Also save the output to a file |
| `--dry-run` | Clone and select files, print the prompt, skip the API call |
| `-q` | Hide progress messages |

Exit codes: `0` ok, `2` bad link, `3` couldn't download the repo, `4` summarizing failed.

## How it works

```
URL ──► url_parser ──► fetch ──► select ──► summarize ──► output
        owner/repo     shallow   rank files  Claude API    Markdown
        branch/path    git clone + budget    → JSON        or JSON
```

1. **`url_parser.py`**: validates the link and pulls out owner, repo, branch, and folder.
2. **`fetch.py`**: `git clone --depth 1` into a temp folder (deleted afterwards). Branch
   names with `/` (like `feature/login`) are resolved against the remote's branch list.
3. **`select.py`**: skips noise (`node_modules`, lockfiles, binaries, build output), builds
   a directory tree, and ranks files: README → manifests (`pyproject.toml`, `package.json`,
   `Makefile`...) → entry points (`main`, `app`, `cli`...) → key docs → source. Tests,
   examples and docs folders rank lower. Files are added until the token budget runs out.
4. **`summarize.py`**: sends the tree + files to Claude, asks for a fixed JSON shape, and
   parses it. Repo content is marked as untrusted data in the prompt.
5. **`output.py`**: `RepoSummary` → Markdown or JSON.

## Tests

```bash
pytest
```

Tests don't need network or an API key (the model call is faked).

## Ideas for next steps

- Cache summaries by commit SHA so repeat runs are free
- Map-reduce for huge repos (summarize folders, then combine)
- Use the GitHub API instead of cloning for faster runs on large repos
- A small web UI (FastAPI) or a GitHub Action
