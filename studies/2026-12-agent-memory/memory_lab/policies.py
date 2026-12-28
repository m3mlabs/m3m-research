"""A tiny bounded evaluator for the experiment's pure functions.

The model can edit source text. Nothing coming from the model is executed by
Python, a shell or Git. The evaluator handles values, branching and local calls.
"""

import ast
import operator
import re

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
    ast.BitOr: operator.or_,
}
BUILTINS = {"str": str, "int": int, "len": len, "min": min, "max": max, "dict": dict}
METHODS = {
    "get",
    "strip",
    "lower",
    "upper",
    "casefold",
    "copy",
    "append",
    "extend",
    "update",
    "setdefault",
}


class Policies:
    def __init__(self, source):
        if len(source) > 6000:
            raise ValueError("Module exceeds 6,000 characters")
        self.functions = {}
        self.globals = {}
        self.steps = 0
        for node in ast.parse(source).body:
            if isinstance(node, ast.FunctionDef) and not node.decorator_list:
                self.functions[node.name] = node
            elif (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                self.globals[node.targets[0].id] = ast.literal_eval(node.value)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
                pass
            else:
                raise ValueError("Policy files accept functions and literal constants only")

    def call(self, name, *args, **kwargs):
        fn = self.functions[name]
        names = [x.arg for x in fn.args.args]
        if len(args) > len(names) or any(k not in names[len(args) :] for k in kwargs):
            raise TypeError(f"Incompatible arguments for {name}")
        env = {**self.globals, **dict(zip(names, args)), **kwargs}
        if any(k not in env for k in names):
            raise TypeError(f"Missing argument for {name}")
        return self.block(fn.body, env)[1]

    def block(self, nodes, env):
        for node in nodes:
            if isinstance(node, ast.Return):
                return True, self.value(node.value, env)
            if isinstance(node, ast.If):
                branch = node.body if self.value(node.test, env) else node.orelse
                done, result = self.block(branch, env)
                if done:
                    return True, result
            elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                target = node.targets[0] if isinstance(node, ast.Assign) else node.target
                val = self.value(node.value, env)
                if isinstance(node, ast.AugAssign):
                    val = OPS[type(node.op)](self.value(target, env), val)
                if isinstance(target, ast.Name):
                    env[target.id] = val
                elif isinstance(target, ast.Subscript):
                    self.value(target.value, env)[self.value(target.slice, env)] = val
                else:
                    raise ValueError("Unsupported assignment")
            elif isinstance(node, ast.Expr):
                self.value(node.value, env)
            elif not isinstance(node, ast.Pass):
                raise ValueError(f"Unsupported statement {type(node).__name__}")
        return False, None

    def value(self, node, env):
        self.steps += 1
        if self.steps > 500:
            raise ValueError("Policy step budget exceeded")
        out = self.compute(node, lambda n: self.value(n, env), env)
        if isinstance(out, (str, tuple, list, dict, set)) and len(out) > 8192:
            raise ValueError("Policy value too large")
        return out

    def compute(self, n, v, env):
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return env[n.id]
        if isinstance(n, ast.Subscript):
            return v(n.value)[v(n.slice)]
        if isinstance(n, ast.Slice):
            return slice(*[v(i) if i else None for i in (n.lower, n.upper, n.step)])
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            return {ast.List: list, ast.Tuple: tuple, ast.Set: set}[type(n)](map(v, n.elts))
        if isinstance(n, ast.Dict):
            out = {}
            for k, val in zip(n.keys, n.values):
                if k is None:
                    out.update(v(val))
                else:
                    out[v(k)] = v(val)
            return out
        if isinstance(n, ast.BinOp):
            return OPS[type(n.op)](v(n.left), v(n.right))
        if isinstance(n, ast.UnaryOp):
            return {ast.Not: operator.not_, ast.USub: operator.neg}[type(n.op)](v(n.operand))
        if isinstance(n, ast.IfExp):
            return v(n.body if v(n.test) else n.orelse)
        if isinstance(n, ast.BoolOp):
            for item in n.values:
                result = v(item)
                if bool(result) == isinstance(n.op, ast.Or):
                    break
            return result
        if isinstance(n, ast.Compare):
            left = v(n.left)
            for op, expr in zip(n.ops, n.comparators):
                right = v(expr)
                if not OPS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.JoinedStr):
            return "".join(map(v, n.values))
        if isinstance(n, ast.FormattedValue):
            val = v(n.value)
            if type(val) not in (int, float, str, bool):
                raise ValueError("Only scalar formatting is supported")
            return str(val)
        if isinstance(n, ast.Call):
            args = [v(a) for a in n.args]
            kw = {k.arg: v(k.value) for k in n.keywords}
            if isinstance(n.func, ast.Name):
                name = n.func.id
                if name in BUILTINS:
                    if name == "str" and args and isinstance(args[0], (list, dict, tuple, set)):
                        raise ValueError("Only scalar string conversion is supported")
                    return BUILTINS[name](*args, **kw)
                return self.call(name, *args, **kw)
            if isinstance(n.func, ast.Attribute):
                method = n.func.attr
                obj = v(n.func.value)
                if method in METHODS:
                    return getattr(obj, method)(*args, **kw)
                if (
                    method == "format"
                    and isinstance(obj, str)
                    and not re.search(r"[{}]", re.sub(r"\{\w*\}", "", obj))
                ):
                    if all(isinstance(x, (str, int, float)) for x in [*args, *kw.values()]):
                        return obj.format(*args, **kw)
        raise ValueError(f"Unsupported expression {type(n).__name__}")
