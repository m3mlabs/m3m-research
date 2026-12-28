"""Retrospective source evidence, independent of the reason returned by m3m.

Choose a concrete clue in each later parent. Match all selected lines in a
single ordinary tool result per clue. Ignore same-batch, post-edit and memory
results. No match in the retained excerpt gives no evidence of absence.
"""

import argparse
from pathlib import Path

from field_lab.assess import normalize
from native_lab.bundle import require

from .read import tasks
from .reader_archive import before
from .setup import sample

# The facts in articulation.py concern earlier reviews. These are source clues
# available to later readers. A clue need not imply the entire fact or its use.
CLUES = {
    3: [
        (
            "Validate before masking",
            "src/black/__init__.py",
            {
                1103: "validate_cell(src, mode)",
                1108: "masked_src, replacements = mask_cell(src_without_trailing_semicolon)",
            },
        ),
        (
            "Reject unsupported cell magics",
            "src/black/handle_ipynb_magics.py",
            {
                92: "not in PYTHON_CELL_MAGICS | mode.python_cell_magics",
                94: "raise NothingChanged",
            },
        ),
    ],
    4: [
        (
            "A real nested class takes precedence over method spacing",
            "src/black/lines.py",
            {
                644: "Preview.blank_line_after_nested_stub_class in self.mode",
                646: "and not previous_def.is_stub_class",
                649: "elif depth and not current_line.is_def and self.previous_line.is_def:",
            },
        ),
    ],
    5: [
        (
            "A directive may share a comment",
            "src/black/comments.py",
            {
                387: "Checks if the given comment contains FMT_SKIP alone or paired with other comments.",
                407: "return any(comment in FMT_SKIP for comment in semantic_comment_blocks)",
            },
        ),
    ],
    6: [
        (
            "Replace the preview examples and keep the key distinction",
            "tests/test_black.py",
            {
                2352: 'elif field.name == "enabled_features":',
                2354: "# replace it with any other feature.",
                2369: "assert len(set(keys)) == len(modes)",
            },
        ),
    ],
    8: [
        (
            "The old rule checks ancestors",
            "src/black/parsing.py",
            {
                226: "and isinstance(parent_stack[-1], ast.Expr)",
                229: "(ast.FunctionDef, ast.AsyncFunctionDef, ast.Module, ast.ClassDef),",
            },
        ),
        (
            "Assigned spaces must survive",
            "tests/test_black.py",
            {
                2854: """self.check_ast_equivalence('x = "x"', 'x = " x "', should_fail=True)""",
            },
        ),
    ],
    13: [
        (
            "Context.exit closes callbacks",
            "src/click/core.py",
            {
                706: "Force closing of callbacks registered with",
                709: "self.close()",
                710: "raise Exit(code)",
            },
        ),
    ],
    17: [
        (
            "A broken pipe differs from a producer exception",
            "src/click/_termui_impl.py",
            {
                430: "except BrokenPipeError:",
                438: "c.terminate()",
                439: "raise e",
            },
        ),
    ],
    19: [
        (
            "Error hints read the explicit setting",
            "src/click/core.py",
            {
                2556: "if self.show_envvar:",
                2557: '''result += f" (env var: '{self.envvar}')"''',
            },
        ),
        (
            "An automatic prefix can generate a different name",
            "src/click/core.py",
            {
                2847: 'envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"',
                2848: "rv = os.environ.get(envvar)",
            },
        ),
    ],
    25: [
        (
            "The Sphinx build reuses a fixed output directory",
            "tox.ini",
            {
                35: "commands = sphinx-build -W -b dirhtml docs docs/_build/dirhtml",
            },
        ),
    ],
    27: [
        (
            "Both type checkers name the same directory",
            "pyproject.toml",
            {
                82: 'files = ["src/flask", "tests/typing"]',
                98: 'include = ["src/flask", "tests/typing"]',
            },
        ),
    ],
    36: [
        (
            "The lock updater pins its interpreter",
            "tox.ini",
            {
                48: "[testenv:update-requirements]",
                49: "base_python = 3.8",
            },
        ),
        (
            "The supported floor needs a conditional backport",
            "pyproject.toml",
            {
                22: 'requires-python = ">=3.8"',
                29: """"importlib-metadata>=3.6.0; python_version < '3.10'",""",
            },
        ),
    ],
}


def verify(source):
    cases = {t["case"]: t for t in tasks() if not t["control"]}
    origins = sample()
    require(set(cases) == set(CLUES), "Account for every matched task")
    for i, task in cases.items():
        project = origins[i]["project"]
        repo = source / (project + ".git")
        for _, path, points in CLUES[i]:
            text = before(repo, task["parent"], path).splitlines()
            for n, line in points.items():
                require(text[n - 1].strip() == line, f"Changed line {i} {path}:{n}")
                require(normalize(line) not in normalize(task["request"]), "Already in request")


def position(row, path, points, edit):
    native = row["tools"]
    batch = native[edit - 1]["batch"] if edit else None
    for k, t in enumerate(native[: edit - 1 if edit else None], 1):
        if (batch and t["batch"] == batch) or t["error"]:
            continue
        action = t["action"]
        if t["tool"] not in ("Bash", "Read", "Grep") or "m3m" in action:
            continue
        if Path(path).name not in action + "\n" + t["result"]:
            continue
        text = normalize(t["result"])
        if all(normalize(v) in text for v in points.values()):
            return k
    return None


def evidence(row, edit):
    return [
        dict(
            name=title,
            path=path,
            points=points,
            result=position(row, path, points, edit),
        )
        for title, path, points in CLUES.get(row["case"], [])
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    verify(p.parse_args().source)
    print("Verified source clues on", len(CLUES), "historical parents")
