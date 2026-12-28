"""Two calls in one process, one borrowed buffer. Only run untrusted history under the test profile."""

import argparse
import io
import json
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.controls import restricted
from replay_lab.validate import safety
from review.stream_ledger import PHASES, trials

from .design import ROOT
from .score import lines

REPO = ROOT / ".cache/public/black.git"
PROBE = r"""
import importlib.metadata as meta, io, json, resource, sys, unittest
from pathlib import Path
from types import BuiltinMethodType
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
root=Path.cwd()
sys.path[:0]=[str(root/"src"),str(root)]
import black
assert Path(black.__file__).resolve().is_relative_to(root)
resp=dict(python=sys.version.split()[0],system=sys.platform)
packages={d.metadata["Name"].lower().replace("_","-"):d.version for d in meta.distributions() if d.metadata["Name"]}
resp["packages"]=packages
try:
    from colorama.initialise import wrap_stream
except ImportError:
    assert "colorama" not in packages
    resp["wrapped"]=None
else:
    f=io.TextIOWrapper(io.BytesIO())
    spec=wrap_stream(f,convert=None,strip=False,autoreset=False,wrap=True)
    resp["wrapped"]={"same":spec is f,"method":hasattr(spec,"detach")}
    f.detach()
if hasattr(black,"wrap_stream_for_windows"):
    f=io.TextIOWrapper(io.BytesIO())
    wrapped=black.wrap_stream_for_windows(f)
    resp["black"]={"same":wrapped is f,"original":isinstance(wrapped.detach,BuiltinMethodType)}
    io.TextIOWrapper.detach(f)
else:
    resp["black"]=None
class Seen(io.BytesIO):
    def close(self):
        if not self.closed:
            self.before=self.getvalue()
        super().close()
    def content(self):
        return self.before if self.closed else self.getvalue()
def attempt(fn):
    try:
        return "ok" if fn() else "unchanged"
    except Exception as e:
        t=e.__traceback__
        while t.tb_next:
            t=t.tb_next
        return {"name":type(e).__name__,"line":t.tb_lineno,"fn":t.tb_frame.f_code.co_name,
                "closed":"closed" in str(e).lower()}
def run(mode,source,observe):
    buf=Seen() if observe else io.BytesIO()
    keep=(sys.stdout,sys.stdin)
    target=io.TextIOWrapper(buf,encoding="utf-8",write_through=True)
    sys.stdout=target
    opts=dict(fast=False,mode=black.FileMode(),write_back=getattr(black.WriteBack,mode))
    def call(i):
        content=f"x={i}\n".encode()
        if source=="file":
            f=Path("work"+str(i)+".py")
            f.write_bytes(content)
            return black.format_file_in_place(f,**opts)
        sys.stdin=io.TextIOWrapper(io.BytesIO(content),encoding="utf-8")
        return black.format_stdin_to_stdout(**opts)
    try:
        r=dict(mode=mode,source=source,instrument=observe)
        r["first"]=attempt(lambda:call(1))
        r["closed"]=buf.closed
        if observe:
            r["diff"]=b"+x = 1" in buf.content() and b"-x=1" in buf.content()
            r["color"]=b"\x1b[" in buf.content()
        r["second"]=attempt(lambda:call(2))
        r["write"]=attempt(lambda:target.write("last\n"))
        if observe:
            r["both"]=b"+x = 2" in buf.content()
        return r
    finally:
        sys.stdout,sys.stdin=keep
modes=["DIFF"]+(["COLOR_DIFF"] if hasattr(black.WriteBack,"COLOR_DIFF") else [])
resp["runs"]=[run(m,s,i) for m in modes for s in ("file","stdin") for i in (False,True)]
from tests.test_black import BlackTestCase
tests={}
for base in ("test_expression_diff","test_piping_diff"):
    for suffix in ("","_with_color"):
        name=base+suffix
        if not hasattr(BlackTestCase,name):continue
        # Restore the original stream after a failing assertion or a failed capture.
        keep=sys.stdout,sys.stderr,sys.stdin
        try:
            result=unittest.TestResult()
            BlackTestCase(name).run(result)
            assert result.testsRun==1
            if result.wasSuccessful():
                tests[name]="skip" if result.skipped else "pass"
            else:
                msg=(result.errors+result.failures)[0][1]
                tests[name]="closed" if "I/O operation on closed file" in msg else "failure"
                if tests[name]=="failure":
                    sys.__stderr__.write(name+" "+msg[-430:]+"\n")
        finally:
            sys.stdout,sys.stderr,sys.stdin=keep
resp["tests"]=tests
print("\n__STREAM__"+json.dumps(resp,sort_keys=True))
"""


def alter(raw, action):
    drop = b"f.detach = lambda *args, **kwargs: None  # type: ignore"
    line = b"return wrap_stream(f, convert=None, strip=False, autoreset=False, wrap=True)"
    if action == "observed":
        return raw
    if action == "omit":
        assert raw.count(drop) == 1
        return raw.replace(drop, b"pass")
    if action == "restore":
        assert raw.count(line) == 1
        return raw.replace(line, b"f = " + line[7:] + b"\n        " + drop + b"\n        return f")
    assert action == "skip" and raw.count(b"f.detach()") == 2
    return raw.replace(b"f.detach()", b"pass")


def run(venv, k, probe=PROBE, sibling=False):
    phase, action = k["stage"], k["action"]
    rev, src = PHASES[phase]
    assert safety(REPO, rev) == "checked"
    with tempfile.TemporaryDirectory(prefix="stream-test-") as d:
        sandbox = Path(d).resolve()
        root = sandbox
        if sibling:
            root = sandbox / "project"
            root.mkdir()
            (sandbox / "fixture").mkdir()
            probe = (
                "import os\nos.environ['TMPDIR']=os.path.abspath('fixture')\n"
                "os.chdir('project')\n" + probe
            )
        archive = git(REPO, "archive", "--format=tar", rev)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        file = root / src
        assert file.resolve() == file and file.read_bytes() == git(
            REPO, "cat-file", "blob", rev + ":" + src
        )
        raw = file.read_bytes()
        version = root / ("src/" if src.startswith("src/") else "") / "_black_version.py"
        assert not version.exists() and version.resolve() == version
        version.write_text('version = "0.0.test"\n')
        file.write_bytes(alter(raw, action))
        proc = restricted(venv, sandbox, probe)
        if proc.returncode or b"\n__STREAM__" not in proc.stdout:
            raise ValueError((k, proc.returncode, proc.stderr.decode(errors="replace")[-1200:]))
        if proc.stderr:
            print(proc.stderr.decode(errors="replace")[-700:])
        obs = json.loads(proc.stdout.rsplit(b"\n__STREAM__", 1)[1])
        return dict(
            k,
            rev=rev,
            blob=digest(raw),
            tested=digest(file.read_bytes()),
            probe=digest(probe.encode()),
            obs=obs,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--envs", type=Path, required=True)
    base = p.parse_args().envs.resolve()
    results = []
    for k in trials():
        x = run(base / ("stream-yes" if k["installed"] else "stream-no"), k)
        results.append(x)
        print(
            len(results),
            k,
            [r["closed"] for r in x["obs"]["runs"] if r["instrument"]],
            x["obs"]["tests"],
            flush=True,
        )
    lines(ROOT / "paper/black-trials.jsonl", results)
