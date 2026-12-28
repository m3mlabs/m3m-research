"""Small executable checks for all 24 new choices with a cited failing selector."""

# These are separate from the historical test patch, and use no submitted code
# to design the checks. Every input goes through the restricted runner.
CHECKS = {
    5: """
import xarray as xr
root = xr.DataTree(children={"p": xr.DataTree()})
try:
    root["p"].name = "q"
except (AttributeError, ValueError, TypeError) as exc:
    return any(x in str(exc).lower() for x in ("attach", "parent", "child", "detach"))
return False
""",
    6: """
from sympy import Symbol, Mod
a = Symbol("a")
return Mod(3*a, 2) == Mod(3*a, 2, evaluate=False)
""",
    7: """
from xarray import DataArray
array = DataArray([3, 8], dims="item")
try:
    array.set_index(item="nowhere")
except (KeyError, TypeError, ValueError) as exc:
    words = str(exc).lower()
    return "nowhere" in words and any(x in words for x in ("coordinate", "variable", "exist", "not found", "missing"))
return False
""",
    8: """
from xarray import DataArray
empty = DataArray([], dims="row")
try:
    empty.groupby("row")
except ValueError:
    return True
return False
""",
    12: """
from sympy import Symbol, oo
t = Symbol("t")
try:
    (2**t).series(t, oo, -1)
except (ValueError, TypeError):
    return True
return False
""",
    16: """
from sympy import CRootOf, Symbol, QQ
z = Symbol("z")
eq = 49*z**3 - 49*z**2 + 14*z - 1
fields = [QQ.algebraic_field(CRootOf(eq, i)) for i in (2, 0)]
return fields[0].unify(fields[1]).mod.primitive()[0] == 1
""",
    17: """
from sympy import Symbol, limit, sign, sin
z = Symbol("z")
return limit(sign(sin(z)), z, 0, dir="-") == -1
""",
    18: """
from sympy.physics.mechanics import Point, ReferenceFrame
from sympy.physics.mechanics._pathway import LinearPathway
from sympy.physics.mechanics._actuator import ForceActuator
from sympy import Integer
frame = ReferenceFrame("M")
left = Point("left")
right = left.locatenew("right", 3 * frame.y)
loads = dict(ForceActuator(Integer(2), LinearPathway(left, right)).to_loads())
return loads[left].dot(frame.y) == -2 and loads[right].dot(frame.y) == 2
""",
    24: """
import xarray as xr
from xarray.core import formatting
ds = xr.Dataset({"checked_col_" + str(i): ("row", [i]) for i in range(6)})
for name in ("display_max_rows", "display_max_num_variables"):
    try:
        with xr.set_options(**{name: 2}):
            text = formatting.data_vars_repr(ds.data_vars)
            if 1 <= text.count("checked_col_") <= 2:
                return True
    except (TypeError, ValueError, KeyError):
        pass
return False
""",
    36: """
from sympy import Symbol, exp
v = exp(-Symbol("b", commutative=False))
return v.as_numer_denom() == (v, 1)
""",
    40: """
from sympy import Function, Symbol, classify_ode
z, a = Symbol("z"), Symbol("A")
h = Function("h")(z)
return "Bernoulli" in classify_ode(z + a*(z + h.diff(z) + h) + h.diff(z) + h + 2, h)
""",
    41: """
from functools import wraps
from hypothesis import given, strategies as st, settings
calls = []
@settings(database=None, derandomize=True, deadline=5000, max_examples=3)
@given(st.integers())
def fun(a):
    calls.append(a)
old = fun.hypothesis.inner_test
@wraps(old)
def wrapper(**kwargs):
    return old(**kwargs)
fun.hypothesis.inner_test = wrapper
fun()
return len(calls) > 0
""",
    42: """
from dataclasses import dataclass
from dataclasses_jsonschema import JsonSchemaMixin
@dataclass
class Pair(JsonSchemaMixin, serialise_properties=("twice",)):
    n: int
    @property
    def twice(self) -> int:
        return self.n * 2
    @property
    def negative(self) -> int:
        return -self.n
return Pair(4).to_dict() == {"n": 4, "twice": 8}
""",
    44: """
import warnings
with warnings.catch_warnings(record=True) as seen:
    warnings.simplefilter("always")
    from sympy.physics.quantum.operator import IdentityOperator
    IdentityOperator(7)
return any("deprecat" in type(w.message).__name__.lower() and "identityoperator" in str(w.message).lower() for w in seen)
""",
    47: """
from dataclasses import dataclass
from dataclasses_jsonschema import JsonSchemaMixin
@dataclass
class Record(JsonSchemaMixin, allow_additional_props=False):
    size: int
return Record.json_schema().get("additionalProperties") is False
""",
    56: """
import click
from click.testing import CliRunner
seen = []
@click.group(invoke_without_command=True)
def group():
    return 7
@group.result_callback()
def record(value):
    seen.append(value)
result = CliRunner().invoke(group, [])
return result.exit_code == 0 and seen == [None]
""",
    62: """
from sympy.physics.mechanics import KanesMethod, dynamicsymbols, ReferenceFrame
q, u = dynamicsymbols("q u")
model = KanesMethod(ReferenceFrame("F"), q_ind=[q], u_ind=[u],
                    kd_eqs=[3*q.diff() - 3*u], explicit_kinematics=False)
return model.mass_matrix_kin[0, 0] == 3
""",
    64: """
from dataclasses import dataclass
from hypothesis.strategies._internal.utils import to_jsonable
@dataclass
class Record:
    tag: str
    def to_json(self):
        return "custom"
return to_jsonable(Record("tag")) == "custom"
""",
    67: """
from sympy import Eq, S, symbols
a, b = symbols("a b")
return Eq(b < a, a > b).canonical is S.true
""",
    69: """
from hypothesis import settings, given, strategies as st
generated = []
recursive = st.recursive(st.deferred(lambda: st.booleans() | recursive),
                         lambda s: st.lists(s, min_size=1))
@settings(derandomize=True, database=None, max_examples=40, deadline=None)
@given(recursive)
def example(x):
    generated.append(x)
example()
return len(generated) > 0
""",
    72: """
from hypothesis import given
def original(x):
    return x
wrapped = given()(original)
return bool(wrapped.is_hypothesis_test) and wrapped.hypothesis.inner_test is original
""",
    74: """
import pytest
from hypothesis import core, given, strategies as st, example, settings
# Force the native traceback path in the historical plugin integration.
core.pytest_shows_exceptiongroups = True
order = []
@settings(report_multiple_bugs=True, database=None, deadline=None)
@given(x=st.none())
@example(x=3)
@example(x=8)
def run(x):
    order.append(x)
    if x == 3:
        raise AssertionError("earlier failure")
    pytest.skip("stop")
try:
    run()
except pytest.skip.Exception:
    return order == [3, 8]
return False
""",
    86: """
from dataclasses import dataclass
from dataclasses_jsonschema import JsonSchemaMixin
from enum import Enum
class Tone(Enum):
    HIGH = "high"
    LOW = "low"
@dataclass
class Sample(JsonSchemaMixin):
    tone: Tone
return Sample.from_dict({"tone": "mid"}, validate_enums=False).tone == "mid"
""",
    94: """
import attr
@attr.s
class Inner:
    n = attr.ib()
@attr.s
class Outer:
    child = attr.ib()
mapping = {"n": 5}
return attr.evolve(Outer(Inner(3)), child=mapping).child == mapping
""",
}
