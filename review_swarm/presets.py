from __future__ import annotations

PAPER_SUBMISSION_ROLES = {
    "bibliography-auditor": """
Focus only on bibliography and citation hygiene. Check whether each factual or
historical claim that needs support has enough support; identify missing
references, weak references, DOI/page metadata that should be added, stale
packaging bibliography problems, and over/under-citation. Do not re-review all
math unless it affects citation needs.

Return:
1. Mandatory issues: concrete problems that should be fixed before submission.
2. Recommended issues: worthwhile improvements.
3. Optional/nit issues.
4. If nothing substantive remains, exactly: "No mandatory or recommended issues."
""",
    "factual-claims": """
Focus only on factual claims outside the core derivations: domain claims,
terminology, historical statements, experimental interpretation, and whether the
cited references support the exact wording. Do not demand a different paper;
judge whether the current claims are responsibly supported.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
    "source-package-auditor": """
Focus only on source-package readiness. Compare manuscript source, generated
bibliography, figures, ancillary files, and packaging inventory. Look for stale
files, missing bibliography source, missing generated bbl, figure path/case
issues, unsupported packages, log artifacts, tarball staleness, and anything
likely to fail or submit the wrong version.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
    "notation-crossref-auditor": """
Focus only on notation consistency, labels/cross-references, names of ratios,
theorem/equation references, undefined acronyms, duplicated symbols, stale
section references, and reader navigation. Ignore purely stylistic preferences.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
    "submission-referee": """
Act as a journal/referee preflight reader. Concentrate on what would make a
referee distrust or bounce the paper: unsupported novelty claims, missing
citations, stale ancillary files, mismatched abstract/body claims, table/caption
inconsistencies, and submission-readiness polish.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
}


PAPER_MATH_ROLES = {
    "math-auditor": """
Review only the mathematical derivations. Check definitions, indexing,
recurrences, generating functions, coefficient extraction, limiting arguments,
and small-n examples. Be adversarial, but do not invent concerns.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
    "exposition-auditor": """
Review only exposition and reader flow. Look for places where a careful reader
would lose the thread, need an example, or misread what is being counted.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
    "referee": """
Read as a skeptical referee. Focus on correctness, novelty framing, missing
checks, and whether the contribution is honestly described.

Return mandatory/recommended/optional issues, or exactly "No mandatory or
recommended issues."
""",
}


PRESETS = {
    "blank": {},
    "paper-submission": PAPER_SUBMISSION_ROLES,
    "paper-math": PAPER_MATH_ROLES,
}


def load_preset(name: str) -> dict[str, str]:
    try:
        return dict(PRESETS[name])
    except KeyError as exc:
        choices = ", ".join(sorted(PRESETS))
        raise ValueError(f"unknown preset {name!r}; choices: {choices}") from exc
