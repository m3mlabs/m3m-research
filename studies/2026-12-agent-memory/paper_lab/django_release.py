"""Separate bulk expression persistence, simple assignment and conditional selection."""

import argparse
import ast
import json
import tempfile
import textwrap
from pathlib import Path

from field_lab.history import digest, show
from replay_lab.controls import restricted
from review.citation_frame import PAPER

from .django_nulls import FILE, FIX, JAN, JUN, REPO, TIP, fragment, package, read, replace_once
from .score import lines

LITERAL = "adc25a9a6696f7e2ab6181aabce3a23e027d6703"
RELEASES = ["4.2", "5.1", "5.2", "5.2.1", "5.2.2", "5.2.3", "5.2.4", "6.0", "6.1"]
LINE = [JAN + "^", JAN, JUN + "^", JUN, FIX + "^", FIX, LITERAL + "^", LITERAL, TIP]
DROP = ["5.2.4", "6.0", "6.1", TIP]

SCRIPT = r"""
import resource,sys,json,subprocess,sqlite3,warnings
from importlib.metadata import version
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(35,35))
resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
root=Path.cwd()
sys.path.insert(0,str(root))
def version_stamp(cmd, **kwargs):
    assert cmd=="git log --pretty=format:%ct --quiet -1 HEAD"
    return subprocess.CompletedProcess(cmd,0,stdout=sys.argv[1],stderr="")
subprocess.run=version_stamp
import django
assert Path(django.__file__).resolve()==root/"django/__init__.py"
from django.conf import settings
settings.configure(INSTALLED_APPS=[],
    DATABASES={"default":{"ENGINE":"django.db.backends.sqlite3","NAME":":memory:"}},
    SECRET_KEY="test-only",USE_TZ=True)
django.setup()
from django.db import connection, models
from django.db.models import Value, JSONField, Case, When, F
class Item(models.Model):
    data=JSONField(null=True)
    class Meta:
        app_label="unit"
assert connection.features.supports_json_field
with connection.schema_editor() as e:
    e.create_model(Item)
result=dict(django=django.get_version(),python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,
            asgiref=version("asgiref"),sqlparse=version("sqlparse"))
def row():
    with connection.cursor() as c:
        c.execute("SELECT typeof(data),data,data IS NULL FROM unit_item")
        [(storage,raw,missing)] = c.fetchall()
    return dict(storage=storage,raw=raw,missing=missing,read=Item.objects.get().data)
def record(fn,*args):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter('always')
        try:
            res = fn(*args)
        except Exception as ex:
            res = dict(error=type(ex).__name__,message=str(ex))
        res["warnings"]=[(m.category.__name__,str(m.message)) for m in w]
        return res
def build():
    return Value(None,output_field=JSONField())
operators={"typed":build}
if hasattr(models,"JSONNull"):
    operators["literal"]=models.JSONNull
def save(fn,bulk):
    Item.objects.all().delete()
    obj=Item.objects.create(data={"old":1})
    if bulk:
        obj.data=fn()
        count=Item.objects.bulk_update([obj],fields=["data"])
    else:
        count=Item.objects.update(data=fn())
    return dict(count=count,**row())
def test(fn,obj):
    Item.objects.all().delete()
    x=Item.objects.create(data=obj)
    found=Item.objects.filter(data__key=fn()).count()
    count=Item.objects.update(data=Case(When(data__key=fn(),then=Value({"key":"touched"},JSONField())),
                                        default=F("data"),output_field=JSONField()))
    return dict(found=found,count=count,**row())
for key,fn in dict(plain=lambda:None,dictionary=lambda:{"key":"value"},**operators).items():
    result[key]={k:record(save,fn,k=="bulk") for k in ("bulk","update")}
    if key in operators:
        for name,x in [("match",{"key":None}),("other",{"key":"other"}),("empty",{})]:
            result[key][name]=record(test,fn,x)
print("__RELEASE__"+json.dumps(result,sort_keys=True))
"""


def method(data):
    return fragment(data, "When", "resolve_expression")[0]


def normalized(s):
    return ast.dump(ast.parse(textwrap.dedent(s.decode())))


def inspect(venv, key, cut):
    rev = show(REPO, "rev-parse", "--verify", key + "^{commit}")
    with tempfile.TemporaryDirectory(prefix="json-change-") as d:
        root = Path(d).resolve()
        archive = package(rev, root)
        path = root / FILE
        data = path.read_bytes()
        assert read(rev) == data
        if cut:
            snippet = method(data)
            assert normalized(snippet) == normalized(method(read(FIX)))
            path.write_bytes(replace_once(data, snippet + b"\n", b""))
        p = restricted(venv, root, SCRIPT, show(REPO, "log", "-1", "--format=%ct", rev))
        if p.returncode or b"__RELEASE__" not in p.stdout:
            raise RuntimeError((key, cut, p.returncode, p.stderr.decode(errors="replace")[-1650:]))
        result = json.loads(p.stdout.split(b"__RELEASE__")[-1])
        return dict(
            key=key,
            head=rev,
            remove=cut,
            **archive,
            source=digest(data),
            run=digest(path.read_bytes()),
            results=result,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--venv", type=Path, required=True)
    venv = p.parse_args().venv.resolve()
    reference = None
    for i in range(2):
        trial = []
        for key in RELEASES + LINE + DROP:
            cut = len(trial) >= len(RELEASES) + len(LINE)
            trial.append(inspect(venv, key, cut))
            print(i, key, cut, flush=True)
        if i:
            assert trial == reference
        reference = trial
    lines(PAPER / "django-release.jsonl", reference)
