from __future__ import annotations

import argparse
import concurrent.futures
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import __version__
from .context import ContextBundle
from .presets import PRESETS, load_preset
from .providers import ProviderSpec, call_provider, default_provider_specs


DEFAULT_SYSTEM_PROMPT = (
    "You are a careful, adversarial reviewer. Be specific, prioritize concrete "
    "actionable findings, and do not invent issues."
)

DEFAULT_PAPER_FILES = (
    "main.tex",
    "references.bib",
    "main.bbl",
    "arxiv_submission/main.tex",
)

DEFAULT_PAPER_TREES = ("arxiv_submission",)


@dataclass(frozen=True)
class Job:
    repeat: int
    provider: ProviderSpec
    role_name: str
    role_prompt: str


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "run":
        run_command(args)
    elif args.command == "assess":
        assess_command(args)
    elif args.command == "presets":
        presets_command()
    else:
        parser.print_help()
        raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="review-swarm",
        description="Run parallel LLM review swarms over local files.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    run = subparsers.add_parser("run", help="run a review swarm")
    run.add_argument("--workspace", type=Path, default=Path.cwd(), help="root directory for input files")
    run.add_argument("--out", type=Path, help="output directory for Markdown reports")
    run.add_argument(
        "--preset",
        default="paper-submission",
        choices=sorted(PRESETS),
        help="built-in reviewer role preset",
    )
    run.add_argument("--include", action="append", default=[], help="file path relative to workspace")
    run.add_argument("--tree", action="append", default=[], help="directory inventory relative to workspace")
    run.add_argument("--context-file", action="append", default=[], type=Path, help="extra prompt context file")
    run.add_argument("--context-title", default="", help="introductory context text")
    run.add_argument("--role", action="append", default=[], help="custom role as name=prompt")
    run.add_argument("--role-file", action="append", default=[], help="custom role as name=path/to/prompt.md")
    run.add_argument(
        "--provider",
        action="append",
        default=[],
        help="provider or provider:model; providers are openai, anthropic, gemini",
    )
    run.add_argument("--repeat", type=int, default=1, help="number of times to repeat the provider/role matrix")
    run.add_argument("--max-workers", type=int, default=6, help="parallel API calls")
    run.add_argument("--max-output-tokens", type=int, default=5000, help="per-lane output token cap")
    run.add_argument("--timeout", type=int, default=240, help="per-request timeout in seconds")
    run.add_argument("--system", default=DEFAULT_SYSTEM_PROMPT, help="system prompt for every lane")
    run.add_argument("--dry-run", action="store_true", help="print planned jobs without calling APIs")

    assess = subparsers.add_parser("assess", help="summarize a swarm output directory")
    assess.add_argument("out", type=Path, help="directory containing Markdown reports")

    subparsers.add_parser("presets", help="list built-in presets")
    return parser


def run_command(args: argparse.Namespace) -> None:
    workspace = args.workspace.resolve()
    if not workspace.exists():
        raise SystemExit(f"workspace does not exist: {workspace}")

    roles = load_preset(args.preset)
    roles.update(parse_inline_roles(args.role))
    roles.update(parse_role_files(args.role_file, workspace))
    if not roles:
        raise SystemExit("no reviewer roles selected; use --preset or --role")

    providers = [ProviderSpec.parse(value) for value in args.provider]
    if not providers:
        providers = default_provider_specs()
    if not providers:
        raise SystemExit("no providers selected and no provider API keys found in the environment")

    files = tuple(args.include)
    trees = tuple(args.tree)
    if args.preset.startswith("paper-") and not files and not trees:
        files = DEFAULT_PAPER_FILES
        trees = DEFAULT_PAPER_TREES

    extra_text = tuple(read_extra_context(path, workspace) for path in args.context_file)
    title = args.context_title or (
        "You are reviewing the following local project bundle. Treat missing files "
        "as signal when relevant, and ground all comments in the provided context."
    )
    context = ContextBundle(
        workspace=workspace,
        title=title,
        files=files,
        trees=trees,
        extra_text=extra_text,
    ).render()

    jobs = [
        Job(repeat, provider, role_name, role_prompt)
        for repeat in range(1, args.repeat + 1)
        for provider in providers
        for role_name, role_prompt in roles.items()
    ]
    out = args.out or Path("swarm-reviews") / datetime.now().strftime("%Y%m%d-%H%M%S")
    out = out.resolve()

    print(f"Workspace: {workspace}")
    print(f"Output:    {out}")
    print(f"Providers: {', '.join(provider.label for provider in providers)}")
    print(f"Roles:     {', '.join(roles)}")
    print(f"Repeats:   {args.repeat}")
    print(f"Jobs:      {len(jobs)}")

    if args.dry_run:
        print("\nDry run only; no API calls made.")
        return

    out.mkdir(parents=True, exist_ok=True)
    ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.max_workers)) as pool:
        futures = [
            pool.submit(run_one_job, job, context, args.system, args.max_output_tokens, args.timeout, out)
            for job in jobs
        ]
        for future in concurrent.futures.as_completed(futures):
            status = future.result()
            if status == "ok":
                ok += 1

    print(f"Completed: {ok}/{len(jobs)} ok")
    if ok != len(jobs):
        raise SystemExit(1)


def run_one_job(
    job: Job,
    context: str,
    system_prompt: str,
    max_output_tokens: int,
    timeout: int,
    out: Path,
) -> str:
    user_prompt = (
        context
        + "\n\nYour assigned role is "
        + job.role_name
        + ":\n\n"
        + job.role_prompt.strip()
    )
    start = time.time()
    result = call_provider(
        job.provider,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        max_output_tokens=max_output_tokens,
        timeout=timeout,
    )
    elapsed = time.time() - start
    path = write_result(out, job, result.status, elapsed, result.text)
    print(
        f"{result.status:5s} r{job.repeat:02d} {job.provider.provider:9s} "
        f"{job.role_name:28s} {elapsed:6.1f}s -> {path}",
        flush=True,
    )
    return result.status


def write_result(out: Path, job: Job, status: str, elapsed: float, text: str) -> Path:
    path = out / (
        f"r{job.repeat:02d}-"
        f"{safe_slug(job.provider.provider)}-"
        f"{safe_slug(job.provider.model)}-"
        f"{safe_slug(job.role_name)}.md"
    )
    path.write_text(
        f"# r{job.repeat:02d} {job.provider.provider} {job.role_name}\n\n"
        f"Provider: {job.provider.provider}\n"
        f"Model: {job.provider.model}\n"
        f"Role: {job.role_name}\n"
        f"Status: {status}\n"
        f"Elapsed: {elapsed:.1f}s\n\n"
        f"{text.strip()}\n",
        encoding="utf-8",
    )
    return path


def assess_command(args: argparse.Namespace) -> None:
    out = args.out.resolve()
    if not out.exists():
        raise SystemExit(f"output directory does not exist: {out}")
    reports = sorted(out.glob("*.md"))
    if not reports:
        raise SystemExit(f"no Markdown reports found in {out}")

    errors = []
    clear = []
    needs_review = []
    for report in reports:
        text = report.read_text(errors="replace")
        if re.search(r"^Status:\s*error\b", text, re.MULTILINE):
            errors.append(report)
        elif "No mandatory or recommended issues." in text:
            clear.append(report)
        else:
            needs_review.append(report)

    print(f"Reports:      {len(reports)}")
    print(f"Clear:        {len(clear)}")
    print(f"Needs review: {len(needs_review)}")
    print(f"Errors:       {len(errors)}")
    if needs_review:
        print("\nPossible findings:")
        for path in needs_review:
            print(f"  {path}")
    if errors:
        print("\nErrors:")
        for path in errors:
            print(f"  {path}")


def presets_command() -> None:
    for name, roles in PRESETS.items():
        print(f"{name}: {len(roles)} role(s)")
        for role in roles:
            print(f"  - {role}")


def parse_inline_roles(values: list[str]) -> dict[str, str]:
    roles = {}
    for value in values:
        if "=" not in value:
            raise SystemExit(f"--role must be name=prompt, got: {value}")
        name, prompt = value.split("=", 1)
        name = name.strip()
        if not name or not prompt.strip():
            raise SystemExit(f"--role must be name=prompt, got: {value}")
        roles[name] = prompt.strip()
    return roles


def parse_role_files(values: list[str], workspace: Path) -> dict[str, str]:
    roles = {}
    for value in values:
        if "=" not in value:
            raise SystemExit(f"--role-file must be name=path, got: {value}")
        name, path_text = value.split("=", 1)
        name = name.strip()
        if not name:
            raise SystemExit(f"--role-file must be name=path, got: {value}")
        path = Path(path_text)
        if not path.is_absolute():
            path = workspace / path
        roles[name] = path.read_text(errors="replace").strip()
    return roles


def read_extra_context(path: Path, workspace: Path) -> str:
    if not path.is_absolute():
        path = workspace / path
    return path.read_text(errors="replace")


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")
    return slug or "item"


if __name__ == "__main__":
    main(sys.argv[1:])
