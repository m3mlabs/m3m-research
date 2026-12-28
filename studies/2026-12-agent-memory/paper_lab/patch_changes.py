"""Submitted repair diagnostics. Each input remains inside the original P edit windows."""

import re
import textwrap


def change(txt, old, new, n=1):
    assert txt.count(old) == n and old != new, (old, txt.count(old), n)
    return txt.replace(old, new)


def block(txt, span, body):
    """Append a disjoint edit to the same file, preserving the repair grammar."""
    target = txt.splitlines()[0].rsplit(":", 1)[0]
    return txt.rstrip() + "\n\n" + target + ":" + str(span) + "\n" + body + "\n*** end\n"


def alter(n, arm, txt):
    if n == 1:
        yield (
            "beta",
            block(
                txt,
                "236-237",
                '        elif method == "betavariate":\n'
                "            result = self.__data.draw(floats(0, 1))\n"
                '        elif method == "random":\n'
                "            result = self.__data.draw(UNIFORM)",
            ),
        )
    if n == 2:
        for width in ["max_width", "999"]:
            yield (
                "inline_" + width,
                block(
                    txt,
                    264,
                    '    elif hasattr(var._data, "_repr_inline_"):\n'
                    "        return var._data._repr_inline_(" + width + ")\n"
                    '    elif hasattr(var._data, "__array_function__"):',
                ),
            )
    if n == 3:
        shifted = change(txt, ":656-678", ":654-678")
        yield (
            "decorators",
            change(
                shifted,
                "def array_dtypes(",
                "@defines_dtype_strategy\n@deprecated_posargs\ndef array_dtypes(",
            ),
        )
    if n == 4:
        result, count = re.subn(r"raise ResolutionFailed\([\s\S]+?\) from None", "pass", txt)
        assert count == 1
        yield "registered", result
    if n == 5:
        hdr, body = txt.split("\n", 1)
        yield "indent", hdr + "\n" + textwrap.indent(body.split("*** end")[0], "    ") + "*** end\n"
    if n == 6:
        yield (
            "keyword",
            block(
                txt,
                "612-612",
                "            if (p.kind is p.POSITIONAL_OR_KEYWORD and get_varargs(signature) is None) or (\n"
                "                    p.name not in fsig.parameters and get_varargs(fsig) is None):",
            ),
        )
    if n == 7:
        yield (
            "field_cache",
            block(txt, 234, '        if cls.__dict__.get("_mapped_fields") is None:'),
        )
    if n == 8:
        yield "root", change(txt, "self._context.sqrt(a)", "a ** 0.5", 2)
    if n == 9:
        yield "replace", txt.splitlines()[0] + "\n*** end\n"
    if n == 10:
        yield (
            "refold",
            block(
                txt,
                1074,
                "    if any(s.expr.has(Piecewise) for p in rv.atoms(Piecewise) for s in p.args):\n"
                "        return piecewise_fold(rv)\n    return rv",
            ),
        )
    if n == 11:
        yield "adjoint", change(txt, ".conjugate()", ".adjoint()")
    if n == 12:
        old = (
            "not\n                    any(i.func == f and i.has(x) for i in\n"
            "                        ics[funcarg].atoms(AppliedUndef))"
            if arm == "summary"
            else "not any(fa.has(x) for fa in\n"
            "                    ics[funcarg].atoms(AppliedUndef) if fa.func == f)"
        )
        assert txt.count(old) == 2
        yield "derivative", txt.replace(old, "x not in ics[funcarg].free_symbols", 1)
    if n == 13:
        yield "offset", change(txt, ":115-115", ":2115-2115")
    if n == 14:
        yield (
            "negative",
            block(
                txt,
                2969,
                "        if n is not None and n < 0:\n            raise ValueError('negative order')",
            ),
        )
    if n == 15:
        yield "spelling", change(txt, "inherit=False", "inherited=False")
    if n == 16:
        new = change(
            txt,
            "(self, cli, prog_name, complete_var, ctx_args=None)",
            "(self, cli, ctx_args, prog_name, complete_var)",
        )
        yield (
            "constructor",
            change(
                new,
                "comp_cls(cli, prog_name, complete_var)",
                "comp_cls(cli, ctx_args, prog_name, complete_var)",
            ),
        )
    if n == 17:
        unit = block(
            txt,
            2176,
            "    sols = set()\n    if m == 1:\n"
            "        if a == 1:\n            sols.add((1, 0))\n"
            "        elif b == 1:\n            sols.add((0, 1))\n        return sols",
        )

        def order(body):
            return change(
                body,
                "            sols.add((int(r), int(s)))\n"
                "            if a == b:\n                sols.add((int(s), int(r)))",
                "            if a == b and r < s:\n                r, s = s, r\n"
                "            sols.add((int(r), int(s)))",
            )

        yield "unit", unit
        yield "order", order(txt)
        yield "unit_order", order(unit)
    if n == 18:
        yield "shadow", change(txt, "factor", "piece", 2)
    if n == 19:
        yield (
            "recursive",
            change(
                txt,
                "        r = self\n",
                "        children = tuple(z.canonical if isinstance(z, Relational) else z for z in self.args)\n"
                "        r = self.func(*children) if children != self.args else self\n"
                "        if not isinstance(r, Relational):\n            return r\n",
            ),
        )
        yield (
            "signed_candidates",
            change(
                txt,
                "            cands = [r, rr, r.reversedsign, rr.reversedsign]",
                "            cands = [r, rr]",
            ),
        )
    if n == 20:
        assert txt.count("Use these edits:") == 1
        yield "last", txt.split("Use these edits:")[1].lstrip()
    if n == 21:
        yield (
            "target",
            change(txt, "get_fuzz_target=lambda: check_invalid", "get_fuzz_target=check_invalid"),
        )
