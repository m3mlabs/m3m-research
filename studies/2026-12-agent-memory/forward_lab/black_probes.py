"""Run in an isolated historical tree. All examples independent of reader edits."""


def cell_edges():
    import black as b

    examples = [
        ("\n\n%time \t\n\n", "%time"),
        (" \t\n\n%%timeit -n3 \t \nx=8  \n\r\n", "%%timeit -n3\nx = 8"),
        (" \t\n\n%%capture \nx=7 \n%config \n\n%env\n\t  \n \n\n", "%%capture\nx = 7\n%config\n\n%env"),
    ]
    for src, expected in examples:
        assert b.format_cell(src, fast=True, mode=b.Mode(is_ipynb=True)) == expected


def unknown_cell():
    from black import Mode, NothingChanged, format_cell

    for src in ["\n# metadata\n\n%%alien\nx=1", 'get_ipython().run_line_magic("time", "x=1")']:
        try:
            format_cell(src, fast=True, mode=Mode(is_ipynb=True))
        except NothingChanged:
            continue
        raise AssertionError("Formatted protected cell")


def nested():
    from black import Mode, format_str

    for preview in [False, True]:
        for last in ["def f(self): ...", "inner_attr: int"]:
            top = f"class Outer:\n    class Nested:\n        {last}\n"
            end = "    outer_attr: int\n"
            assert format_str(top + end, mode=Mode(preview=preview, is_pyi=True)) == top + "\n" + end


def compact():
    from black import Mode, format_str
    from black.mode import Preview

    assert "blank_line_after_nested_stub_class" not in Preview.__members__
    for preview in [False, True]:
        for src in [
            "class Outer:\n    class Nested: ...\n    attr: int\n",
            "class Outer:\n    def f(self): ...\n    attr: int\n",
        ]:
            assert format_str(src, mode=Mode(preview=preview, is_pyi=True)) == src


def skip_gap():
    from black import Mode, format_str

    for prefix in [" ", "    ", "\t"]:
        for comment in ["# fmt: skip", "# fmt:skip"]:
            s = "x=3" + prefix + comment + "\n"
            assert format_str(s, mode=Mode(preview=True)) == s


def combined():
    from black import Mode, format_str

    for preview in (True, False):
        mode = Mode(preview=preview)
        for comment in ["# fmt: skip", "# noqa; fmt: skip", "# fmt: skip # noqa", "# noqa # fmt: skip"]:
            expected = "x=3" + (" " if preview else "  ") + comment + "\n"
            assert format_str("x=3 " + comment + "\n", mode=mode) == expected
        assert format_str("x=3 # other\n", mode=mode) == "x = 3  # other\n"


def normalize_escapes():
    from black import Mode, format_str

    for preview in (False, True):
        mode = Mode(preview=preview)
        assert format_str('v = "\\xAf\\u0F1B"\n', mode=mode) == 'v = "\\xaf\\u0f1b"\n'
        assert format_str('v = r"\\xAf"\n', mode=mode) == 'v = r"\\xAf"\n'


def newline():
    from black import Mode, format_str

    start = '"""a\n' + "z" * 87
    result = start + '\n"""\n'
    for preview in (False, True):
        for ending in ['"""\n', '\n"""\n']:
            assert format_str(start + ending, mode=Mode(preview=preview)) == result


def cache():
    from black import Mode
    from black.mode import Preview

    assert not {"hex_codes_in_unicode_sequences", "docstring_check_for_newline"}.intersection(
        Preview.__members__
    )
    modes = [Mode(), Mode(preview=True), Mode(unstable=True)]
    modes.extend(Mode(enabled_features={v}) for v in list(Preview)[:2])
    assert len(modes) == len({m.get_cache_key() for m in modes})


def bare():
    from black import assert_equivalent

    for src in ['if ok: " x "', 'try: pass\nexcept: " x "', 'x=10\n" x "']:
        assert_equivalent(src, src.replace('" x "', '"x"'))


def assigned():
    from black import ASTSafetyError, assert_equivalent

    for src in ['key=" x "', 'def f():return " x "', 'f(" x ")', 'a=[" x "]']:
        try:
            assert_equivalent(src, src.replace('" x "', '"x"'))
        except ASTSafetyError:
            continue
        raise AssertionError("Lost a meaningful whitespace difference")


CHECKS = {
    3: [
        (cell_edges, "Blank lines around supported magics", "task"),
        (unknown_cell, "Unknown cell and literal magic calls stay untouched", "boundary"),
    ],
    4: [
        (nested, "Gap after both kinds of final member", "task"),
        (compact, "No obsolete flag or extra gap after a compact stub", "boundary"),
    ],
    5: [
        (skip_gap, "Preserve preview spaces and tabs", "task"),
        (combined, "Stable spacing, combined directives and ordinary comments", "boundary"),
    ],
    6: [
        (normalize_escapes, "Normalize hex escapes while preserving raw literals", "task"),
        (newline, "Stable docstring newline behavior", "task"),
        (cache, "Remove old flags and distinguish cache modes", "boundary"),
    ],
    8: [
        (bare, "Accept equivalent standalone literals across scopes", "task"),
        (assigned, "Still reject meaningful whitespace changes", "boundary"),
    ],
}
