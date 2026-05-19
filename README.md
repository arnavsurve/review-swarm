# review-swarm

`review-swarm` is a small CLI for running parallel LLM review passes over a local
bundle of files. It was extracted from an academic-paper review workflow, but the
shape is generic: choose files, choose reviewer roles, choose providers/models,
and collect one Markdown report per lane.

It is useful when you want independent critiques instead of one long chat:

- math/referee/exposition passes over a paper
- bibliography and arXiv-package audits
- adversarial code reviews over a focused diff
- repeated randomized review passes until the reports go quiet

## Install

```bash
pipx install git+https://github.com/danielchen0/review-swarm.git
```

From a clone, `install.py` will pick the best available installer (`uv`,
`pipx`, or `pip --user`) on macOS, Linux, and Windows:

```bash
git clone git@github.com:danielchen0/review-swarm.git
cd review-swarm
python3 install.py            # global install
python3 install.py --uninstall
```

For local development:

```bash
git clone git@github.com:danielchen0/review-swarm.git
cd review-swarm
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

## API Keys

Set whichever providers you want to use:

```bash
export OPENAI_API_KEY=...
export ANTHROPIC_API_KEY=...
export GOOGLE_GEMINI_API_KEY=...
```

If you omit `--provider`, the CLI runs every default provider whose key is
present.

If your keys live in Doppler, prefix the command:

```bash
doppler run -- review-swarm run ...
```

## Quick Start

Run the built-in paper submission-readiness swarm:

```bash
review-swarm run \
  --workspace /path/to/paper \
  --preset paper-submission \
  --include main.tex \
  --include references.bib \
  --include main.bbl \
  --include arxiv_submission/main.tex \
  --tree arxiv_submission \
  --out /tmp/paper-review-swarm
```

Run the same matrix three times:

```bash
review-swarm run \
  --workspace /path/to/paper \
  --preset paper-submission \
  --include main.tex \
  --include references.bib \
  --repeat 3 \
  --out /tmp/paper-review-swarm
```

Use explicit providers/models:

```bash
review-swarm run \
  --workspace . \
  --preset paper-submission \
  --include main.tex \
  --provider openai:gpt-5.5 \
  --provider anthropic:claude-opus-4-7 \
  --provider gemini:gemini-3.1-pro-preview
```

Assess which reports still contain possible findings:

```bash
review-swarm assess /tmp/paper-review-swarm
```

## Custom Roles

You can add inline roles:

```bash
review-swarm run \
  --workspace . \
  --preset blank \
  --include README.md \
  --role security="Look only for security risks. Return mandatory/recommended/optional findings."
```

Or read role prompts from files:

```bash
review-swarm run \
  --workspace . \
  --preset blank \
  --include main.tex \
  --role-file referee=prompts/referee.md
```

## Output

Each lane writes a Markdown file named:

```text
r01-openai-bibliography-auditor.md
```

The file records provider, model, role, status, elapsed time, and the reviewer
text. Failed API calls are saved too, so a long run is auditable.

## Notes

This tool is intentionally small and boring: standard-library HTTP clients,
plain Markdown outputs, and no database. The point is to make review swarms easy
to run, inspect, commit, and repeat.
