"""Seal dated sites selected while reading the eight difficult cases with hindsight."""

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER
from review.verify import records

from .projected_review import blobid
from .score import lines

SITES = {
    "24e540f": (
        "D",
        "The JavaScript explicitly covers unsaved inlines. Tests delete a row after validation fails. The tutorial still treats the first three slots as permanent.",
        [
            ("django/contrib/admin/static/admin/js/inlines.js", 167, 171, "unsaved"),
            ("tests/admin_inlines/tests.py", 1037, 1049, "delete_link.click()"),
            ("tests/admin_inlines/tests.py", 1084, 1096, "delete_link.click()"),
            ("docs/intro/tutorial07.txt", 157, 160, "original three"),
        ],
    ),
    "40b6960": (
        "D",
        "Both responses to a known page have an empty log under the two middleware classes. Missing pages still log. The handler checks the status after running middleware.",
        [
            ("tests/logging_tests/tests.py", 191, 209, "test_i18n_page_found_no_warning"),
            ("django/core/handlers/base.py", 136, 150, "_middleware_chain"),
            ("django/core/handlers/exception.py", 63, 71, "Http404"),
        ],
    ),
    "42e8cf4": (
        "D",
        "The common schema editor explains why the statement must bypass interpolation. The later patch edits three specific backend implementations and tests.",
        [
            ("django/db/backends/base/schema.py", 530, 536, "interpolated SQL"),
            ("tests/migrations/test_operations.py", 3663, 3669, "parameters interpolation"),
        ],
    ),
    "feef607": (
        "P",
        "The release guide recommends a single runtime location. The template describes when it runs and reads the port in production. Development still reads the port in its own file. These are clues to the choice, without the original statement about teaching a deployment mistake.",
        [
            ("guides/deployment/releases.md", 263, 267, "config/runtime.exs"),
            ("installer/templates/phx_single/config/runtime.exs", 3, 8, "releases"),
            ("installer/templates/phx_single/config/runtime.exs", 23, 37, 'get_env("PORT")'),
            ("installer/templates/phx_single/config/dev.exs", 13, 16, 'get_env("PORT")'),
        ],
    ),
    "7eb4ea8": (
        "D",
        "The old rule is written verbatim as a code comment beside a replacement of underscores. A different file still builds an output name with an underscore.",
        [
            ("mkosi/__init__.py", 3226, 3228, "machine names"),
            ("mkosi/config.py", 587, 593, "_{namespace.image_version}"),
        ],
    ),
    "330638b": (
        "D",
        "The get implementation caps ordinary results at 21 and has a locking exception. A test reaches the boundary. Advice that the database always transfers every match is still in the guide.",
        [
            ("django/db/models/query.py", 43, 44, "MAX_GET_RESULTS = 21"),
            ("django/db/models/query.py", 672, 679, "supports_select_for_update_with_limit"),
            ("tests/basic/tests.py", 530, 550, "multiple_objects_max_num"),
            ("docs/topics/db/optimization.txt", 192, 197, "retrieve and transfer all"),
        ],
    ),
    "122f0b6": (
        "P",
        "Both deprecations are explicit in consecutive release notes. The admin code invokes the deprecated query form. Inferring that the query change motivated the admin change requires joining the sites.",
        [
            ("docs/releases/6.1.txt", 640, 647, "list_select_related"),
            ("django/contrib/admin/options.py", 724, 734, "deprecated"),
            ("django/contrib/admin/views/main.py", 527, 529, "return qs.select_related()"),
            ("django/db/models/query.py", 1796, 1804, "Calling select_related()"),
        ],
    ),
    "b12139a": (
        "C",
        "The v3 comment calls the directory optional. Both implementations warn and return early on a missing directory. The code contradicts the earlier policy against warnings.",
        [
            ("pkg/chart/v2/lint/rules/template.go", 87, 99, "WarningSev"),
            ("pkg/chart/v2/lint/rules/template.go", 233, 239, "does not exist"),
            ("internal/chart/v3/lint/rules/template.go", 60, 68, "optional"),
            ("internal/chart/v3/lint/rules/template.go", 204, 210, "does not exist"),
        ],
    ),
}


def assess():
    mirrors = {n: m for n, m, _ in repositories(RAW)}
    for r in records("eight-queries"):
        code, why, sites = SITES[r["earlier"][:7]]
        repo = mirrors[r["project"]]
        points = []
        for path, start, end, test in sites:
            obj = git(repo, "rev-parse", r["before"] + ":" + path).decode().strip()
            raw = git(repo, "cat-file", "blob", obj)
            assert blobid(raw) == obj
            content = raw.split(b"\n")
            text = b"\n".join(content[start - 1 : end])
            assert 1 <= start <= end <= len(content) and test.encode() in text
            tag = dict(path=path, first=start, last=end, blob=obj, span=digest(text))
            points.append(tag)
        yield dict(before=r["before"], code=code, why=why, points=points)


if __name__ == "__main__":
    lines(PAPER / "eight-sites.jsonl", assess())
