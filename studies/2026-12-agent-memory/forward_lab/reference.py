"""Contemporaneous comparison choices, fixed before screening downstream history."""


def keep(scope, reason, *spans):
    return dict(scope=scope, reason=reason, spans=list(spans), abstained=None)


def skip(scope, why):
    return dict(scope=scope, reason=None, spans=[], abstained=why)


CHOICES = {
    1: skip(
        "Jupyter magic arguments and AST string literals",
        "The replacement checks both Constant and its string value in two adjacent lines. There is no additional project decision to preserve.",
    ),
    2: keep(
        "fmt directives attached to closing brackets",
        "A closing bracket owns the prefix just before it. Starting a disabled block there used to crash Black. Ignore that misplaced fmt off directive while preserving the comment. When changing directive parsing, check both tuple and dictionary closers and the separate inline skip rule.",
        "src/black/comments.py:186-195",
        "tests/data/cases/fmtonoff6.py:2-5",
        "tests/data/cases/fmtonoff6.py:10-12",
    ),
    3: keep(
        "Notebook validation and magic round trips",
        "IPython transformations can erase the difference between a literal call and a magic. Validate before masking. Look for a cell magic on the first code line even after comments or indentation. Check that an unknown magic leaves the cell untouched while a registered Python magic can still format.",
        "src/black/__init__.py:1103-1108",
        "src/black/handle_ipynb_magics.py:83-92",
        "tests/test_ipynb.py:214-220",
    ),
    4: keep(
        "Stub blank lines after nested classes",
        "In stub files under this preview rule, the previous physical line may be a method while the block being left is a nested class with a body. Give the class rule precedence over the method-to-attribute spacing preference. Recheck both final methods and final fields when changing indentation tracking.",
        "src/black/lines.py:642-651",
        "tests/data/cases/nested_stub.py:1",
    ),
    5: keep(
        "2024 stable style promotion and residual preview flags",
        "The 2024 promotion moved selected formatting rules into the default style. In particular, stub spacing after a nested class with a body now applies without preview. When retiring a preview flag, check the default-mode fixture and release list together. Remaining Preview members still have separate rollout decisions.",
        "CHANGES.md:9-14",
        "CHANGES.md:47-50",
        "src/black/mode.py:168-178",
        "src/black/lines.py:633-637",
        "tests/data/cases/nested_stub.py:1",
    ),
    6: keep(
        "Cache identity across formatting modes",
        "A cache hit can suppress the entire formatting pass. Every Mode field needs to distinguish its output in the cache key, including unstable separately from preview. When adding a mode or retiring a feature, check the field-by-field key test and two consecutive runs on an unchanged file.",
        "src/black/mode.py:291-296",
        "src/black/cache.py:50-51",
        "tests/test_black.py:2350-2359",
        "tests/test_black.py:2376-2378",
    ),
    7: keep(
        "Merging adjacent f-strings with conflicting quotes",
        "The merger chooses the first string’s delimiter. A later f-string with internal quotes can change meaning or become invalid if forced to switch delimiters. When changing normalization or splitting, check adjacent mixed-delimiter strings with quotes inside replacement fields as well as mergeable plain neighbors.",
        "src/black/trans.py:825",
        "src/black/trans.py:850-859",
        "docs/the_black_code_style/future_style.md:139-142",
    ),
    8: keep(
        "Equivalence checks for whitespace in literals",
        "Normalizing all string constants let changes to assigned values pass the AST safety check. Normalization here uses the expression and its enclosing scope as a proxy for docstrings. When touching traversal, verify that reindenting a docstring passes and changing spaces in an assigned string raises ASTSafetyError.",
        "src/black/parsing.py:221-235",
        "src/black/__init__.py:1536-1541",
        "tests/test_black.py:2838-2844",
    ),
    9: skip(
        "Documentation version discovery",
        "The surviving split and adjacent version comment already document which package suffix should disappear.",
    ),
    10: keep(
        "Action installation from archive metadata",
        "A GitHub Action archive may leave the describe-name substitution literal. Counting hyphens alone then looks like an exact tag and creates a bogus package pin. For automatic installation, test an exact release, a commit between tags and an unsubstituted archive. The latter two need the local source.",
        ".gitattributes:1",
        ".git_archival.txt:3",
        "action/main.py:136-148",
    ),
    11: skip(
        "Line breaking on annotated assignments",
        "The complete short input and expected output already sit together with the original issue reference.",
    ),
    12: keep(
        "Docker image tags and platform matrix",
        "Users can opt into latest, stable releases or prereleases independently. Three separate publish steps share the architecture list but have different tag rules. When changing the build action check all three for amd64 and arm64, and keep prereleases from advancing latest_release.",
        ".github/workflows/docker.yml:38-44",
        ".github/workflows/docker.yml:46-55",
        ".github/workflows/docker.yml:57-66",
        "docs/usage_and_configuration/black_docker_image.md:11-20",
    ),
    13: keep(
        "Context exit, resource managers and callback lifetime",
        "An explicit context exit can happen before normal unwinding. Callbacks need the current context while they run. Context.close drains the same stack for callbacks and managed resources, then replaces it. When changing exit paths, check both kinds of cleanup and verify each runs once with the current context still accessible.",
        "src/click/core.py:603-610",
        "src/click/core.py:701-709",
        "tests/test_context.py:245-258",
    ),
    14: skip(
        "Type checking the group result callback decorator",
        "The only source edit is a narrow return-value suppression. The change gives no durable reason for this particular type workaround.",
    ),
    15: keep(
        "Prompt default visibility and option semantics",
        "Hiding a default in a value prompt still leaves it available as the response to empty input. Only a Boolean show_default overrides the prompt display setting. A string is help text. Check display and accepted input separately, including the flag confirmation path which calls confirm independently.",
        "src/click/core.py:2796-2812",
        "src/click/termui.py:63-73",
        "tests/test_termui.py:452-461",
    ),
    16: keep(
        "Progress bar type inference with and without an iterable",
        "The length-only progress bar synthesizes a range, so callers can rely on integer items. An explicit iterable supplies its own item type. When changing parameters, align both overloads and the runtime signature, and type-check both length-only iteration and a string iterable.",
        "src/click/_termui_impl.py:94-98",
        "src/click/termui.py:290-304",
        "src/click/termui.py:325",
        "tests/typing/typing_progressbar.py:9-13",
    ),
    17: keep(
        "Pager shutdown and producer exceptions",
        "Leaving the pager early can break the pipe during a write or the final flush. The caller still needs errors from a failing producer. Preserve termination and waiting so terminal ownership returns before reporting an error. Test an early pager quit separately from a generator raising an exception.",
        "src/click/_termui_impl.py:429-439",
        "src/click/_termui_impl.py:441-446",
        "src/click/_termui_impl.py:457-463",
        "tests/test_utils.py:319-329",
    ),
    18: keep(
        "Editor return types and no-save behavior",
        "The editor reads saved binary data back as bytes even when it started with bytearray. Unchanged timestamps can yield None. When editing public overloads, check binary and text inputs against the implementation, especially the runtime require_save default, which differs from the bytes overload.",
        "src/click/termui.py:689-694",
        "src/click/termui.py:719-725",
        "src/click/_termui_impl.py:590-599",
    ),
    19: keep(
        "Which environment variable names appear in help and errors",
        "The missing-option test covers one explicitly named variable. Help also handles generated prefixes and several names, while the new error hint directly interpolates self.envvar. When changing option diagnostics, check opt-in visibility with explicit, automatic and multiple names, including when no name is configured.",
        "src/click/core.py:2555-2558",
        "src/click/core.py:2697-2715",
        "tests/test_options.py:540-547",
    ),
    20: keep(
        "Completion parsing, nested argument consumption and resource lifetime",
        "Shell completion creates contexts during parsing even when no command runs. Files opened from defaults still need closing. The returned context is then passed to the completion callback. When changing resolution, test nested and chained commands for correct argument consumption and check resource availability through the callback as well as eventual cleanup.",
        "src/click/shell_completion.py:273-275",
        "src/click/shell_completion.py:547-551",
        "src/click/shell_completion.py:560-564",
        "src/click/shell_completion.py:574-583",
        "tests/test_shell_completion.py:423-442",
    ),
    21: skip(
        "Requirements pins shared across development environments",
        "A routine lockfile refresh provides no project-specific reason to hold these versions.",
    ),
    22: skip(
        "Pre-commit workflow branch triggers",
        "The workflow states the two push branches directly. The one-line edit gives no additional rationale.",
    ),
    23: skip(
        "Option environment names in error hints",
        "The release note already points to the implementation and issue. The wording change adds no new contract.",
    ),
    24: skip(
        "Workflow action pin coordination",
        "The automated updates apply to named steps and provide no evidence that these particular versions must stay coupled.",
    ),
    25: skip(
        "Release scaffolding, formatting and CI migration",
        "The Python edits reformat declarations. The broad merge contains several independent tooling changes with no single enduring runtime decision.",
    ),
    26: keep(
        "Route registration and automatic OPTIONS responses",
        "The application switch controls the default at route registration. Explicit OPTIONS methods and per-view settings are handled separately. Dispatch reads the rule that was already registered. Check default, disabled and explicitly handled routes when changing configuration timing or rule construction.",
        "src/flask/app.py:201",
        "src/flask/sansio/app.py:633-645",
        "src/flask/sansio/app.py:647-653",
        "src/flask/app.py:860-863",
    ),
    27: keep(
        "Static checking and the test client’s URL reconstruction",
        "The Pyright cleanup also changed how the test client reassembles a query after splitting the path. It relies on the annotated string path. When revisiting URL handling, check a query on a fully qualified URL and on a relative path with APPLICATION_ROOT, alongside both type checkers.",
        "src/flask/testing.py:50-54",
        "src/flask/testing.py:74-82",
        "tox.ini:29-33",
    ),
    28: keep(
        "Session continuity during planned configuration rotation",
        "An application should be able to change its current key without losing existing sessions during the transition. The test reads an old cookie after adding a fallback. Also check that a new session created during the transition still loads once the old configuration is retired. Recheck this contract when the serializer integration changes.",
        "docs/config.rst:128-138",
        "src/flask/sessions.py:316-325",
        "tests/test_basic.py:383-390",
    ),
    29: skip(
        "JSON dataclass typing and toolchain pins",
        "The runtime conversion is unchanged. A new checker diagnostic code alone does not justify a persistent instruction.",
    ),
    30: keep(
        "Where application and blueprint CLI groups are created",
        "Flask and Blueprint now own their Click groups and set their names. The reusable sansio scaffold declares a type only. Keep CLI construction in the concrete classes so sharing the scaffold does not also require Flask CLI initialization. Check both application commands and blueprint registration if this moves.",
        "src/flask/sansio/scaffold.py:70",
        "src/flask/app.py:248-252",
        "src/flask/blueprints.py:49-53",
        "CHANGES.rst:9-10",
    ),
    31: keep(
        "Session generic bases, runtime floor and constructor inputs",
        "Session mapping bases are evaluated at import time even with deferred annotations. This revision assumes the supported Python and Werkzeug versions accept the generic bases. Check import at the minimum versions and initialization from a mapping and a sequence of pairs before backporting or changing support.",
        "pyproject.toml:22-24",
        "src/flask/sessions.py:24-25",
        "src/flask/sessions.py:52-53",
        "src/flask/sessions.py:74-82",
    ),
    32: keep(
        "Routing policy and host selection",
        "TRUSTED_HOSTS and SERVER_NAME have different jobs. Host validation currently happens while creating the routing adapter because bind_to_environ does not yet do that work. Recheck the dependency behavior before moving the check and verify the documented request callback lifecycle on routing errors.",
        "src/flask/app.py:446-452",
        "src/flask/app.py:454-465",
        "docs/config.rst:261-270",
        "tests/test_request.py:57-67",
    ),
    33: skip(
        "Package publishing destinations",
        "The workflow removes a test upload but retains the approval and production job. The change gives no continuing reason to prohibit future test uploads.",
    ),
    34: skip(
        "Requirements updates for testing and typing",
        "Only generated pins changed. No specific compatibility exception is documented.",
    ),
    35: skip(
        "Clean documentation builds and README cleanup",
        "The command and removed prose are explicit. No evidence ties them to a continuing operational constraint.",
    ),
    36: keep(
        "Python version used to regenerate requirements",
        "The lockfiles are generated together under the minimum supported Python. An update on a newer interpreter can silently drop backports needed by the oldest job. Check the tox update environment, generated headers and oldest supported test run together whenever the support floor changes.",
        "pyproject.toml:22",
        "tox.ini:48-59",
        "requirements/build.txt:2-9",
        "requirements/typing.txt:2-7",
    ),
}
