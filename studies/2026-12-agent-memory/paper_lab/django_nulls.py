"""Replay the conditional-expression chain in disposable in-memory databases."""

import argparse
import ast
import io
import json
import tarfile
import tempfile
import textwrap
from pathlib import Path

from field_lab.history import digest, git, show
from replay_lab.controls import restricted
from replay_lab.validate import EMBEDDED, normalized
from review.citation_frame import PAPER

from .score import lines

REPO = Path(".cache/public/django.git").resolve()
JAN = "00c690efbc"
FEB = "0bf412111b"
JUN = "c1fa3fdd04"
FIX = "104cbfd44b"
TIP = "75c356457b"
FILE = "django/db/models/expressions.py"
HISTORY = [JAN + "^", JAN, FEB + "^", FEB, JUN + "^", JUN, FIX + "^", FIX, TIP]
MODELS = [
    ("composite_pk/models/tenant", ["Tenant", "AbstractUser", "User", "Comment"]),
    ("queries/models", ["JSONFieldNullable"]),
    ("expressions/models", ["JSONFieldModel"]),
]
METHODS = [
    (JAN, "composite_pk/test_filter", "CompositePKFilterTests", "test_filter_case_when"),
    (JUN, "queries/test_bulk_update", "BulkUpdateTests", "test_json_field_sql_null"),
    (
        FIX,
        "expressions/tests",
        "BasicExpressionsTests",
        "test_update_jsonfield_case_when_key_is_null",
    ),
]
PROGRAM = r"""
import json,resource,sys,sqlite3,unittest,traceback,subprocess
from pathlib import Path
from importlib.metadata import version
resource.setrlimit(resource.RLIMIT_CPU,(35,35))
resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
root=Path.cwd()
sys.path.insert(0,str(root))
# The package is exported without a .git directory. A development build
# asks for the committer date during import. Supply only that pinned value.
def version_stamp(cmd, **kwargs):
    assert cmd=="git log --pretty=format:%ct --quiet -1 HEAD"
    return subprocess.CompletedProcess(cmd,0,stdout=sys.argv[1],stderr="")
subprocess.run=version_stamp
import django
assert Path(django.__file__).resolve()==root/"django/__init__.py"
from django.conf import settings
settings.configure(
    INSTALLED_APPS=["labmodels"],
    DATABASES={"default":{"ENGINE":"django.db.backends.sqlite3","NAME":":memory:"}},
    SECRET_KEY="test-only",
    USE_TZ=True,
)
django.setup()
from django.db import connection
from django.db.models import Value, JSONField, Case, When
from django.db.models.functions import Coalesce
from django.test import TestCase,skipUnlessDBFeature
from labmodels.models import Comment, JSONFieldModel, JSONFieldNullable
Q = JSONFieldNullable
D = JSONFieldModel
assert connection.features.supports_json_field
with connection.schema_editor() as editor:
    for model in (Q,D):
        editor.create_model(model)
out = dict(django=django.get_version(), python=sys.version.split()[0],
           sqlite=sqlite3.sqlite_version, asgiref=version("asgiref"), sqlparse=version("sqlparse"))
def failure(err):
    end=traceback.extract_tb(err.__traceback__)[-1]
    return dict(error=type(err).__name__,text=str(err),file=Path(end.filename).name,line=end.lineno)

exec(compile(Path("cases.py").read_text(),"cases.py","exec"))
out['methods']={}
for name in sorted(k for k in vars(Selected) if k.startswith('test_')):
    result = unittest.TestResult()
    Selected(name).run(result)
    assert result.testsRun==1 and not result.skipped and not result.unexpectedSuccesses
    failed=[dict(test=str(test),detail=text.strip().splitlines()[-1])
            for test,text in result.errors + result.failures]
    out['methods'][name]=failed
    Q.objects.all().delete()
    D.objects.all().delete()
out['composite']={}
for key,case in [('when',Case(When(text="",then="pk"))),
                 ('case',Case(When(text="",then="text"),default="pk"))]:
    try:
        Comment.objects.filter(text=case)
        value='accepted'
    except Exception as ex:
        value=failure(ex)
    out['composite'][key]=value

def stored(model):
    table=connection.ops.quote_name(model._meta.db_table)
    field=connection.ops.quote_name('data' if model is D else 'json_field')
    with connection.cursor() as c:
        c.execute(f"SELECT typeof({field}), {field}, {field} IS NULL FROM {table}")
        [(kind,val,isnull)]=c.fetchall()
    return dict(storage=kind,value=val,sql_null=isnull)

for key,v in [('none',None),('expression',Coalesce(None,None))]:
    Q.objects.all().delete()
    obj=Q.objects.create(json_field={})
    try:
        obj.json_field=v
        Q.objects.bulk_update([obj],fields=['json_field'])
        out[key]=stored(Q)
    except Exception as ex:
        out[key]=failure(ex)
for key,initial in [('match',{'key':None}),('other',{'key':'different'})]:
    D.objects.all().delete()
    obj=D.objects.create(data=initial)
    try:
        updated = D.objects.update(data=Case(When(
            data__key=Value(None,JSONField()),
            then=Value({'key':'something'},JSONField()))))
        out[key]=dict(updated=updated,**stored(D))
    except Exception as ex:
        out[key]=failure(ex)
print("__DB__"+json.dumps(out,sort_keys=True))
"""


def read(rev, path=FILE):
    return git(REPO, "cat-file", "blob", rev + ":" + path)


def fragment(data, cls, method=None):
    target = [n for n in ast.parse(data).body if isinstance(n, ast.ClassDef) and n.name == cls]
    (node,) = target
    if method:
        (node,) = [n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == method]
    start = min([node.lineno] + [x.lineno for x in node.decorator_list])
    chunk = b"".join(data.splitlines(keepends=True)[start - 1 : node.end_lineno])
    return chunk, dict(start=start, end=node.end_lineno, digest=digest(chunk))


def fixture(root):
    records = {}
    package = root / "labmodels"
    package.mkdir()
    (package / "__init__.py").touch()
    with (package / "models.py").open("wb") as f:
        f.write(b"from django.db import models\n\n")
        for file, names in MODELS:
            data = read(FIX, "tests/" + file + ".py")
            for name in names:
                chunk, records[name] = fragment(data, name)
                f.write(chunk + b"\n\n")
    with (root / "cases.py").open("wb") as f:
        f.write(b"class Selected(TestCase):\n")
        for rev, file, name, method in METHODS:
            chunk, records[method] = fragment(read(rev, "tests/" + file + ".py"), name, method)
            f.write(chunk + b"\n")
    return records


def package(rev, root):
    raw = git(REPO, "archive", "--format=tar", rev, "--", "django")
    files = set()
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        for entry in tf:
            path = entry.name
            assert path.split("/")[0] == "django" and (entry.isdir() or entry.isfile())
            assert all(
                normalized(v) not in (".git", ".", "..", "") and v.encode() not in EMBEDDED
                for v in path.split("/")
            )
            assert normalized(path) not in files
            files.add(normalized(path))
        tf.extractall(root, filter="data")
    return dict(files=len(files), archive=digest(raw))


def replace_once(data, before, after):
    assert data.count(before) == 1
    return data.replace(before, after)


def insert(data, name, method):
    part = fragment(data, name)[0]
    assert b"def resolve_expression(" not in part
    marker = b"    def as_sql(" if name == "When" else b"    def copy("
    return replace_once(data, part, replace_once(part, marker, method + b"\n" + marker))


def variant(data, action):
    if action == "original":
        return data
    real = fragment(read(FIX), "When", "resolve_expression")[0]
    if action == "landing":
        assert data == read(FIX + "^")
        return read(FIX)
    if action == "remove":
        assert replace_once(data, real + b"\n", b"") == read(FIX + "^")
        return read(FIX + "^")
    if action == "undo":
        new = b"expr.resolve_expression(query, allow_joins, reuse, summarize, for_save)\n"
        old = new.replace(b", for_save)", b")")
        assert replace_once(read(JUN), new, old) == read(JUN + "^")
        return replace_once(data, new, old)
    if action == "january":
        for cls in ("When", "Case"):
            saved = fragment(read(JAN + "^"), cls, "resolve_expression")[0]
            data = insert(data, cls, saved)
        return data
    assert action in ("00", "01", "10", "11")
    definition = real.split(b"        if for_save")[0]
    for key, flag in zip(("condition", "result"), action):
        if flag == "0":
            definition += f"""        if for_save and c.{key} is not None:
            c.{key} = self.{key}.resolve_expression(
                query, allow_joins, reuse, summarize, for_save=False
            )
""".encode()
    definition += b"        return c\n"
    if action == "01":

        def structure(source):
            return ast.dump(ast.parse(textwrap.dedent(source.decode())))

        assert structure(definition) == structure(real)
    return insert(data, "When", definition)


def run(venv, key, change):
    rev = show(REPO, "rev-parse", key)
    with tempfile.TemporaryDirectory(prefix="conditional-") as d:
        root = Path(d).resolve()
        archive = package(rev, root)
        snippets = fixture(root)
        path = root / FILE
        data = path.read_bytes()
        assert data == read(rev)
        modified = variant(data, change)
        path.write_bytes(modified)
        p = restricted(venv, root, PROGRAM, show(REPO, "log", "-1", "--format=%ct", rev))
        if p.returncode or b"__DB__" not in p.stdout:
            raise RuntimeError(
                (key, change, p.returncode, p.stderr.decode(errors="replace")[-1400:])
            )
        results = json.loads(p.stdout.split(b"__DB__")[-1])
        assert len(results["methods"]) == 3
        return dict(
            key=key,
            head=rev,
            variant=change,
            source=digest(data),
            run=digest(modified),
            **archive,
            fixture=snippets,
            results=results,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--venv", type=Path, required=True)
    p.add_argument("--tip-only", action="store_true", help="also check the newest asgiref minimum")
    args = p.parse_args()
    order = (
        [(r, "original") for r in HISTORY]
        + [(FIX + "^", k) for k in ("undo", "00", "01", "10", "11", "landing", "january")]
        + [(FIX, "remove")]
    )
    if args.tip_only:
        order = [(TIP, "original")]
    result = []
    for n in range(2):
        output = []
        for key, action in order:
            record = run(args.venv.resolve(), key, action)
            print(n + 1, key, action, "complete", flush=True)
            output.append(record)
        if n:
            assert output == result
        result = output
    lines(PAPER / ("django-tip.jsonl" if args.tip_only else "django-nulls.jsonl"), result)
