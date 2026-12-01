"""Minimal interpreter for the subset of Siemens SCL used in plc/.

PURPOSE: run the OQ scenarios against the *SCL source text itself*, not only against the
hand-written Python twin, so a translation mistake between the two shows up as a failing test.

WHAT THIS IS NOT: a Siemens compiler. It does not check TIA Portal's type rules, block
attributes or instruction signatures, so "runs here" does not mean "compiles in TIA Portal".
That still has to be done in TIA Portal (docs/TIA_Portal_Setup.md).

How it works: each block body is translated into a Python function and run with exec().
Real values are numpy float32, like the 32-bit REAL in an S7 PLC, so rounding in timers and
the PI integrator behaves as it would on the CPU. Identifiers are case-insensitive, as in SCL.

Supported: FUNCTION_BLOCK, FUNCTION, ORGANIZATION_BLOCK, TYPE (STRUCT), DATA_BLOCK;
VAR_INPUT/OUTPUT/IN_OUT/TEMP, VAR, VAR CONSTANT; Bool, Int, UInt, DInt, Real, DWord,
Array[a..b] of T, named UDTs; IF/ELSIF/ELSE, FOR, RETURN, assignment, FB/FC calls;
AND OR XOR NOT, = <> < <= > >=, + - * /; LIMIT, SHL, INT_TO_UINT.
"""
import re

import numpy as np

F32 = np.float32

# ---------------------------------------------------------------- tokenizer
_TOKEN = re.compile(r"""
    (?P<ws>\s+) | (?P<comment>//[^\n]*|\(\*.*?\*\)) | (?P<attr>\{[^}]*\}) |
    (?P<qid>"[^"]+") | (?P<lid>\#[A-Za-z_]\w*) |
    (?P<hex>(?:[A-Za-z]+\#)?16\#[0-9A-Fa-f_]+) |
    (?P<real>\d+\.\d+(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+) | (?P<int>\d+) |
    (?P<str>'[^']*') | (?P<id>[A-Za-z_]\w*) |
    (?P<op>:=|<>|<=|>=|\.\.|[()\[\];:,.=<>+\-*/])
""", re.S | re.X)


def tokenize(text):
    toks, pos = [], 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise SyntaxError(f"unexpected character {text[pos]!r} at offset {pos}")
        pos = m.end()
        kind, val = m.lastgroup, m.group()
        if kind in ("ws", "comment", "attr", "str"):
            continue
        if kind == "qid":
            toks.append(("QID", val[1:-1].lower()))
        elif kind == "lid":
            toks.append(("LID", val[1:].lower()))
        elif kind == "hex":
            toks.append(("NUM", int(val.split("#")[-1].replace("_", ""), 16)))
        elif kind == "real":
            toks.append(("REAL", float(val)))
        elif kind == "int":
            toks.append(("NUM", int(val)))
        elif kind == "id":
            toks.append(("ID", val.upper()))
        else:
            toks.append(("OP", val))
    toks.append(("EOF", None))
    return toks


# ---------------------------------------------------------------- data model
class Struct(dict):
    """A struct / DB / FB instance: values keyed by lower-case name, plus their types."""
    def __init__(self, types=None):
        super().__init__()
        self.types = types or {}


class Arr(dict):
    def __init__(self, etype):
        super().__init__()
        self.etype = etype


_MASK = {"DWORD": 0xFFFFFFFF, "WORD": 0xFFFF, "UINT": 0xFFFF, "USINT": 0xFF, "UDINT": 0xFFFFFFFF, "BYTE": 0xFF}


def cast(t, v):
    """Convert a value to the declared elementary type t (as the PLC stores it)."""
    if not isinstance(t, str):
        return v                              # struct / array / instance: assigned by reference
    if t == "REAL":
        return F32(v)
    if t == "LREAL":
        return float(v)
    if t == "BOOL":
        return bool(v)
    if t in _MASK:
        return int(v) & _MASK[t]
    if t == "INT":
        return ((int(v) + 0x8000) & 0xFFFF) - 0x8000
    if t == "DINT":
        return ((int(v) + 0x80000000) & 0xFFFFFFFF) - 0x80000000
    raise TypeError(f"unsupported type {t}")


# ---------------------------------------------------------------- runtime helpers used by generated code
def _st(container, key, value):
    t = container.etype if isinstance(container, Arr) else container.types.get(key)
    if t is None:
        raise NameError(f"unknown variable {key!r}")
    container[key] = cast(t, value)


def _and(a, b):
    return (a and b) if isinstance(a, (bool, np.bool_)) else (a & b)


def _or(a, b):
    return (a or b) if isinstance(a, (bool, np.bool_)) else (a | b)


def _xor(a, b):
    return (bool(a) != bool(b)) if isinstance(a, (bool, np.bool_)) else (a ^ b)


def _not(a):
    return (not a) if isinstance(a, (bool, np.bool_)) else (~a & 0xFFFFFFFF)


def _div(a, b):
    if isinstance(a, int) and isinstance(b, int):
        return int(a / b)                     # SCL integer division truncates
    return a / b


def _limit(MN, IN, MX):
    return min(max(IN, MN), MX)


def _shl(IN, N):
    return (IN << N) & 0xFFFFFFFF


def _int_to_uint(IN):
    return IN & 0xFFFF


BUILTINS = {"LIMIT": "_limit", "SHL": "_shl", "INT_TO_UINT": "_int_to_uint"}


# ---------------------------------------------------------------- parser + code generator
class Parser:
    def __init__(self, toks):
        self.t, self.i = toks, 0
        self.consts = []                      # real literals, kept as float32 constants

    # -- token helpers
    def peek(self, k=0):
        return self.t[self.i + k]

    def next(self):
        tok = self.t[self.i]
        self.i += 1
        return tok

    def accept(self, kind, val=None):
        tok = self.peek()
        if tok[0] == kind and (val is None or tok[1] == val):
            self.i += 1
            return tok
        return None

    def expect(self, kind, val=None):
        tok = self.accept(kind, val)
        if not tok:
            raise SyntaxError(f"expected {val or kind}, got {self.peek()}")
        return tok

    # -- declarations
    def parse_type(self):
        if self.accept("ID", "ARRAY"):
            self.expect("OP", "[")
            lo = self.expect("NUM")[1]
            self.expect("OP", "..")
            hi = self.expect("NUM")[1]
            self.expect("OP", "]")
            self.expect("ID", "OF")
            return ("ARRAY", lo, hi, self.parse_type())
        if self.accept("ID", "STRUCT"):
            decls = self.parse_decls("END_STRUCT")
            return ("STRUCT", decls)
        tok = self.next()
        if tok[0] == "QID":
            return ("NAMED", tok[1])
        if tok[0] == "ID":
            return tok[1]
        raise SyntaxError(f"bad type {tok}")

    def parse_decls(self, end):
        """name : type [:= default]; ... until `end` keyword. Returns list of (name, type, default_src)."""
        decls = []
        while not self.accept("ID", end):
            name = self.next()[1].lower()
            self.expect("OP", ":")
            typ = self.parse_type()
            default = self.expr() if self.accept("OP", ":=") else None
            self.accept("OP", ";")
            decls.append((name, typ, default))
        return decls

    def parse_sections(self):
        """VAR_xxx ... END_VAR sections; returns dict section -> decls."""
        secs = {}
        while self.peek()[0] == "ID" and self.peek()[1].startswith("VAR"):
            kw = self.next()[1]
            if kw == "VAR" and self.peek() in (("ID", "CONSTANT"), ("ID", "RETAIN"), ("ID", "NON_RETAIN")):
                kw = "VAR_" + self.next()[1]
            secs.setdefault(kw, []).extend(self.parse_decls("END_VAR"))
        return secs

    def skip_header(self):
        while True:
            if self.accept("ID", "VERSION"):
                self.expect("OP", ":")
                self.next()
            elif self.accept("ID", "NON_RETAIN") or self.accept("ID", "TITLE"):
                pass
            else:
                return

    # -- statements -> python source lines
    def stmts(self, ends, ind):
        out = []
        while not (self.peek()[0] == "ID" and self.peek()[1] in ends):
            out += self.stmt(ind)
        return out or [ind + "pass"]

    def stmt(self, ind):
        if self.accept("ID", "IF"):
            out = [f"{ind}if {self.expr()}:"]
            self.expect("ID", "THEN")
            out += self.stmts(("ELSIF", "ELSE", "END_IF"), ind + "    ")
            while self.accept("ID", "ELSIF"):
                out.append(f"{ind}elif {self.expr()}:")
                self.expect("ID", "THEN")
                out += self.stmts(("ELSIF", "ELSE", "END_IF"), ind + "    ")
            if self.accept("ID", "ELSE"):
                out.append(f"{ind}else:")
                out += self.stmts(("END_IF",), ind + "    ")
            self.expect("ID", "END_IF")
            self.accept("OP", ";")
            return out
        if self.accept("ID", "FOR"):
            var = self.expect("LID")[1]
            self.expect("OP", ":=")
            lo = self.expr()
            self.expect("ID", "TO")
            hi = self.expr()
            step = self.expr() if self.accept("ID", "BY") else "1"
            self.expect("ID", "DO")
            out = [f"{ind}for _v in range({lo}, ({hi}) + 1, {step}):",
                   f"{ind}    _st(L, {var!r}, _v)"]
            out += self.stmts(("END_FOR",), ind + "    ")
            self.expect("ID", "END_FOR")
            self.accept("OP", ";")
            return out
        if self.accept("ID", "RETURN"):
            self.accept("OP", ";")
            return [ind + "return"]
        # call statement: "Instance"(...) or "FC"(...)
        if self.peek()[0] == "QID" and self.peek(1) == ("OP", "("):
            name = self.next()[1]
            args = self.call_args()
            self.accept("OP", ";")
            argsrc = ", ".join(f"{k!r}: {v}" for k, v in args)
            return [f"{ind}RT.call({name!r}, {{{argsrc}}})"]
        # assignment
        container, key = self.lvalue()
        self.expect("OP", ":=")
        val = self.expr()
        self.accept("OP", ";")
        return [f"{ind}_st({container}, {key}, {val})"]

    def call_args(self):
        self.expect("OP", "(")
        args = []
        while not self.accept("OP", ")"):
            if self.peek(1) == ("OP", ":="):          # named parameter: NAME := value
                name = self.next()[1].lower()
                self.next()
            else:                                     # single positional parameter, e.g. INT_TO_UINT(x)
                name = "in"
            args.append((name, self.expr()))
            self.accept("OP", ",")
        return args

    def path(self):
        """#a.b[c] or "DB".a.b -> list of python subscript strings starting with the base."""
        tok = self.next()
        parts = [f"L[{tok[1]!r}]" if tok[0] == "LID" else f"G[{tok[1]!r}]"]
        while True:
            if self.accept("OP", "."):
                parts.append(f"[{self.next()[1].lower()!r}]")
            elif self.accept("OP", "["):
                parts.append(f"[{self.expr()}]")
                self.expect("OP", "]")
            else:
                return parts

    def lvalue(self):
        parts = self.path()
        if len(parts) == 1:
            base = parts[0]
            return base[:1], base[2:-1]          # container "L"/"G", key literal
        return "".join(parts[:-1]), parts[-1][1:-1]

    # -- expressions (SCL precedence: OR < XOR < AND < =,<> < <,> < +,- < *,/ < unary)
    def expr(self):
        return self._binary(0)

    _LEVELS = [
        {"OR": "_or"}, {"XOR": "_xor"}, {"AND": "_and"},
        {"=": "==", "<>": "!="}, {"<": "<", "<=": "<=", ">": ">", ">=": ">="},
        {"+": "+", "-": "-"}, {"*": "*", "/": "_div"},
    ]

    def _binary(self, lvl):
        if lvl == len(self._LEVELS):
            return self.unary()
        ops = self._LEVELS[lvl]
        left = self._binary(lvl + 1)
        while self.peek()[1] in ops and self.peek()[0] in ("OP", "ID"):
            op = ops[self.next()[1]]
            right = self._binary(lvl + 1)
            left = f"{op}({left}, {right})" if op.startswith("_") else f"({left} {op} {right})"
        return left

    def unary(self):
        if self.accept("ID", "NOT"):
            return f"_not({self.unary()})"
        if self.accept("OP", "-"):
            return f"(-{self.unary()})"
        return self.primary()

    def primary(self):
        tok = self.peek()
        if tok[0] == "NUM":
            self.next()
            return str(tok[1])
        if tok[0] == "REAL":
            self.next()
            self.consts.append(tok[1])
            return f"_K[{len(self.consts) - 1}]"
        if tok == ("ID", "TRUE") or tok == ("ID", "FALSE"):
            self.next()
            return str(tok[1] == "TRUE")
        if self.accept("OP", "("):
            e = self.expr()
            self.expect("OP", ")")
            return f"({e})"
        if tok[0] in ("LID", "QID"):
            return "".join(self.path())
        if tok[0] == "ID" and tok[1] in BUILTINS:
            self.next()
            args = self.call_args()
            return f"{BUILTINS[tok[1]]}(" + ", ".join(f"{k.upper()}={v}" for k, v in args) + ")"
        raise SyntaxError(f"unexpected token {tok}")


# ---------------------------------------------------------------- program
class Program:
    """Holds the parsed blocks and the global data blocks (G)."""

    def __init__(self):
        self.types = {}      # UDT name -> decls
        self.fbs = {}        # FB name -> (sections, body)
        self.fcs = {}
        self.obs = {}
        self.G = Struct()    # global DBs, keyed by name
        self._consts = []

    # -- loading
    def load(self, *paths):
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                self._parse(fh.read())
        return self

    def _parse(self, text):
        p = Parser(tokenize(text))
        p.consts = self._consts
        while p.peek()[0] != "EOF":
            kw = p.next()[1]
            if kw == "TYPE":
                name = p.expect("QID")[1]
                p.skip_header()
                self.types[name] = p.parse_type()
                p.accept("OP", ";")
                p.expect("ID", "END_TYPE")
            elif kw in ("FUNCTION_BLOCK", "FUNCTION", "ORGANIZATION_BLOCK"):
                name = p.expect("QID")[1]
                if kw == "FUNCTION" and p.accept("OP", ":"):
                    p.next()                                  # return type (Void only)
                p.skip_header()
                secs = p.parse_sections()
                p.expect("ID", "BEGIN")
                end = "END_" + kw
                body = ["def _body(L, G, RT):"] + p.stmts((end,), "    ")
                p.expect("ID", end)
                env = {"_K": [F32(c) for c in self._consts]}
                env.update({k: v for k, v in globals().items() if k.startswith("_")})
                exec("\n".join(body), env)
                block = (secs, env["_body"], "\n".join(body))
                {"FUNCTION_BLOCK": self.fbs, "FUNCTION": self.fcs, "ORGANIZATION_BLOCK": self.obs}[kw][name] = block
            elif kw == "DATA_BLOCK":
                name = p.expect("QID")[1]
                p.skip_header()
                if p.peek()[0] == "QID":                      # instance DB of an FB, or DB of a UDT
                    self.G[name] = self.instantiate(("NAMED", p.next()[1]))
                else:
                    secs = p.parse_sections()
                    self.G[name] = self._make_struct([d for s in secs.values() for d in s])
                p.expect("ID", "BEGIN")
                p.expect("ID", "END_DATA_BLOCK")
            else:
                raise SyntaxError(f"unexpected top-level keyword {kw}")
            self.G.types.update({k: ("NAMED", "?") for k in self.G})

    # -- instances
    def _eval_default(self, src):
        env = {"_K": [F32(c) for c in self._consts]}
        env.update({k: v for k, v in globals().items() if k.startswith("_")})
        return eval(src, env)

    def _make_struct(self, decls):
        s = Struct({name: typ for name, typ, _ in decls})
        for name, typ, default in decls:
            s[name] = self.instantiate(typ) if default is None else cast(typ, self._eval_default(default))
        return s

    def instantiate(self, typ):
        if isinstance(typ, str):
            return cast(typ, 0)
        kind = typ[0]
        if kind == "ARRAY":
            a = Arr(typ[3])
            for i in range(typ[1], typ[2] + 1):
                a[i] = self.instantiate(typ[3])
            return a
        if kind == "STRUCT":
            return self._make_struct(typ[1])
        if kind == "NAMED":
            if typ[1] in self.types:
                return self.instantiate(self.types[typ[1]])
            if typ[1] in self.fbs:
                secs = self.fbs[typ[1]][0]
                inst = self._make_struct([d for s in secs.values() for d in s])
                inst.fb = typ[1]
                return inst
        raise TypeError(f"cannot instantiate {typ}")

    # -- execution
    def call(self, name, args):
        if isinstance(name, str) and name in self.fcs:
            secs, body, _ = self.fcs[name]
            L = Struct()
            for sec, decls in secs.items():
                for n, t, d in decls:
                    L.types[n] = t
                    if sec != "VAR_IN_OUT":
                        L[n] = self.instantiate(t) if d is None else cast(t, self._eval_default(d))
            for k, v in args.items():
                if secs.get("VAR_IN_OUT") and k in [d[0] for d in secs["VAR_IN_OUT"]]:
                    L[k] = v                                  # in/out struct passed by reference
                else:
                    _st(L, k, v)
            body(L, self.G, self)
            return
        inst = self.G[name] if isinstance(name, str) else name
        for k, v in args.items():
            _st(inst, k, v)
        self.fbs[inst.fb][1](inst, self.G, self)

    def run_ob(self, name):
        self.obs[name][1](Struct(), self.G, self)
