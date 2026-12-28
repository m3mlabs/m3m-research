"""Locked variants for J. Modify submissions only inside the original visible windows."""

from .patch_changes import alter, block, change

GAINS = (12, 41, 67, 74, 86)
NEGATIVE = """        if len(dir) != 1 or dir not in '+-':
            raise ValueError("Dir must be '+' or '-'")

        if n is not None and n < 0:
            raise ValueError("Number of terms should be nonnegative")"""
RECURSE = """        children = tuple(z.canonical if isinstance(z, Relational) else z for z in self.args)
        r = self.func(*children) if children != self.args else self
        if not isinstance(r, Relational):
            return r
        seen = []"""
KEEP_SKIP = """                assert len(errors) == 1 or state.settings.report_multiple_bugs
                if _is_skip_exception(errors[-1][1]):
                    del errors[:-1]"""
ARG = "    def from_dict(cls: Type[T], data: JsonDict, validate=True, validate_enums=True) -> T:"


def variations(n, arm, text):
    base = arm == "archive"
    if n == 12:
        if base:
            yield "reject", block(text, "2967-2968", NEGATIVE)
        else:
            # Keep any integer conversion. Preserve the indentation and target lines.
            head, _ = text.split('raise ValueError("Number of terms should be nonnegative")')
            assert "n < 0:" in head
            yield "accept", head + "pass\n*** end\n"
    elif n == 41:
        if base:
            yield "keyword", dict(alter(6, arm, text))["keyword"]
        elif arm == "source":
            yield "positional", change(text, "kind=P.KEYWORD_ONLY", "kind=P.POSITIONAL_OR_KEYWORD")
        else:
            yield (
                "positional",
                change(
                    text,
                    "must_pass_as_kwargs.append(p.name)\n            elif",
                    "invocation_parts.append(p.name)\n            elif",
                ),
            )
    elif n == 65:
        old, new = "if b:", "if b or isinstance(c, ctx.mpc):"
        if arm == "source":
            yield "type", change(text, old, new)
        else:
            assert arm == "summary"
            yield "zero", change(text, new, old)
    elif n == 67:
        if base:
            yield "recursive", change(text, "        r = self\n        seen = []", RECURSE)
        else:
            yield "unchanged", change(text, "i.canonical if isinstance(i, Relational) else i", "i")
    elif n == 72:
        first, second = "inner_test=wrapped_test,", "get_fuzz_target=lambda: wrapped_test,"
        assert text.count(first) == 1 and text.count(second) == (2 if arm == "summary" else 1)
        inner = change(text, first, "inner_test=test,")
        yield "inner", inner
        yield "fuzz", text.replace(second, "get_fuzz_target=wrapped_test,", 1)
        yield "both", inner.replace(second, "get_fuzz_target=wrapped_test,", 1)
    elif n == 74:
        if base:
            yield "discard", block(text, 1194, KEEP_SKIP)
        else:
            yield "retain", change(text, "del errors[:-1]", "pass")
    elif n == 86:
        if base:
            yield "keyword_only", block(text, 456, ARG)
        else:
            # Rename only the public keyword and references in its definition.
            prefix, head, body = text.partition("    def from_dict(")
            section, end, tail = body.partition("*** end")
            assert head and end and not tail.strip()
            assert "validate_enums: bool = True" in section
            yield (
                "renamed",
                prefix + head + section.replace("validate_enums", "check_enum_values") + end + tail,
            )
    else:
        raise ValueError(n)
