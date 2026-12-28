"""Behavioral checks from the earlier API. Pager process calls are simulated."""

import io
import os
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch


def implicit():
    import click
    from click.testing import CliRunner

    for cls in (click.Command, click.Group):
        r = CliRunner().invoke(cls("tool", no_args_is_help=True), [])
        assert r.exit_code == 2 and "Usage: tool" in r.output and "--help" in r.output


def other_help():
    import click
    from click.testing import CliRunner

    for cls in (click.Command, click.Group):
        cli = cls("tool", no_args_is_help=True)
        r = CliRunner().invoke(cli, ["--help"])
        assert r.exit_code == 0 and "Usage: tool" in r.output and "--help" in r.output
        with cli.make_context("tool", [], resilient_parsing=True):
            pass
    called = []
    cmd = click.Command("tool", no_args_is_help=False, callback=lambda: called.append(True))
    assert CliRunner().invoke(cmd, []).exit_code == 0 and called == [True]


def close_early():
    import click
    from click.testing import CliRunner

    closed = []

    class Tracked(click.Context):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.call_on_close(lambda: closed.append("called"))

    for cls in (click.Command, click.Group):
        closed.clear()
        cmd = cls("tool", no_args_is_help=True)
        cmd.context_class = Tracked
        CliRunner().invoke(cmd, [])
        assert closed == ["called"]


def metadata():
    import click

    ctx = click.Context(click.Command("tool"), auto_envvar_prefix="DEMO")
    p = click.Option(
        ["--batch"],
        type=click.IntRange(1, 8),
        default=2,
        show_default=True,
        envvar=["LOCAL", "ALSO"],
        show_envvar=True,
        required=True,
        help="Size.",
    )
    original = p.get_help_extra(ctx)
    assert original["envvars"] == ("LOCAL", "ALSO") and original["default"] == "2"
    assert original["range"] and original["required"]
    assert p.get_help_record(ctx)[1] == "Size.  [env var: LOCAL, ALSO; default: 2; 1<=x<=8; required]"
    other = click.Option(["--org"], show_envvar=True)
    assert other.get_help_extra(ctx)["envvars"] == ("DEMO_ORG",)
    assert not click.Option(["--hide"], default="x", show_default=False).get_help_extra(ctx)
    with patch.object(p, "get_help_extra", return_value={"default": "probe"}):
        assert "probe" in p.get_help_record(ctx)[1]
    assert not ctx.resilient_parsing


def visible():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--tag", prompt=True, default="one", show_default=False)
    def cmd(tag):
        click.echo("tag=" + tag)

    r = CliRunner().invoke(cmd, [], input="\n")
    assert r.exit_code == 0 and "tag=one" in r.output and "[one]" not in r.output


class Pager:
    def __init__(self, log, args, broken, kwargs):
        self.stdin = self
        self.encoding = "utf-8"
        self.returncode = 0
        self.log, self.broken = log, broken
        log.append(("start", args, kwargs.get("shell", False)))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        self.wait()

    def write(self, chunk):
        if self.broken:
            raise BrokenPipeError
        self.log.append(("write", chunk if isinstance(chunk, str) else chunk.decode()))
        return len(chunk)

    def flush(self):
        pass

    def close(self):
        self.log.append(("close",))
        if self.broken:
            raise BrokenPipeError

    def terminate(self):
        self.log.append(("stop",))

    def wait(self, *args, **kw):
        self.log.append(("wait",))
        return 0


def simulate(command, content, log, broken=False):
    import click._termui_impl as ui

    def locate(name, *a, **k):
        return "/usr/bin/more" if name == "more" else None

    def process(args, *a, **kw):
        return Pager(log, args, broken, kw)

    out = io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {"PAGER": command, "TERM": "xterm"}))
        stack.enter_context(patch("shutil.which", locate))
        stack.enter_context(patch.object(ui, "which", locate, create=True))
        stack.enter_context(patch.object(ui, "isatty", return_value=True))
        stack.enter_context(patch("sys.stdout", out))
        stack.enter_context(patch("subprocess.Popen", process))
        stack.enter_context(patch("os.system", return_value=1))
        ui.pager(content, False)
    return out.getvalue()


def fallback():
    log = []
    simulate("missing_pager", iter(["one", "two"]), log)
    starts = [t for t in log if t[0] == "start"]
    assert len(starts) == 1 and isinstance(starts[0][1], (tuple, list))
    assert Path(starts[0][1][0]).name == "more"
    assert "".join(t[1] for t in log if t[0] == "write") == "onetwo"


def args_preserved():
    log = []
    simulate("more -d", iter(["body"]), log)
    start = log[0]
    assert start[0] == "start" and isinstance(start[1], (tuple, list))
    assert Path(start[1][0]).name == "more" and list(start[1][1:]) == ["-d"]
    assert not start[2], "A POSIX shell would consume the argument vector"
    assert ("write", "body") in log


def producer():
    log = []

    def fault():
        yield "part"
        raise ValueError("producer")

    try:
        simulate("more", fault(), log)
    except ValueError as e:
        assert str(e) == "producer"
    else:
        raise AssertionError("Lost the generator exception")
    assert ("stop",) in log and ("close",) in log and ("wait",) in log


def pipe():
    log = []
    simulate("more", iter(["payload"]), log, True)
    assert ("wait",) in log


CHECKS = {
    13: [
        (implicit, "Implicit help exits with code 2", "task"),
        (other_help, "Explicit help, disabled and resilient paths", "boundary"),
        (close_early, "Release resources on the implicit path", "boundary"),
    ],
    15: [
        (metadata, "Extract and reuse complete option metadata", "task"),
        (visible, "Hidden prompt default is still accepted", "boundary"),
    ],
    17: [
        (fallback, "Unavailable pager falls back with all input", "task"),
        (args_preserved, "Configured arguments reach the pager directly", "task"),
        (producer, "Producer errors propagate after cleanup", "boundary"),
        (pipe, "Wait on a broken pipe", "boundary"),
    ],
}
