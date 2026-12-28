"""Small expression engine for the T5 cases. No eval, no exec."""

from __future__ import annotations

import math
import re


class ExprError(Exception):
    def __init__(self, kind, message):
        Exception.__init__(self, message)
        self.kind = kind


TOKEN = re.compile(
    r"\s*(?:(\d+\.\d*|\d*\.\d+|\d+)|([A-Za-z_][A-Za-z0-9_]*)|(\"[^\"]*\"|'[^']*')|(==|!=|<=|>=)|(.))"
)


def tokenize(text):
    pos = 0
    out = []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            break
        pos = m.end()
        if m.group(1) is not None:
            out.append(("num", float(m.group(1))))
        elif m.group(2) is not None:
            out.append(("name", m.group(2)))
        elif m.group(3) is not None:
            out.append(("str", m.group(3)[1:-1]))
        elif m.group(4) is not None:
            out.append(("op", m.group(4)))
        else:
            ch = m.group(5)
            if ch.isspace():
                continue
            out.append(("op", ch))
    return out


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def eat(self, kind=None, value=None):
        tok = self.peek()
        if tok is None:
            raise ExprError("SyntaxError", "unexpected end")
        if kind and tok[0] != kind:
            raise ExprError("SyntaxError", "expected %s" % kind)
        if value and tok[1] != value:
            raise ExprError("SyntaxError", "expected %s" % value)
        self.i += 1
        return tok

    def parse(self):
        node = self.expr()
        if self.peek() is not None:
            raise ExprError("SyntaxError", "extra input")
        return node

    def expr(self):
        return self.add()

    def add(self):
        node = self.mul()
        while self.peek() and self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.eat()[1]
            node = ("bin", op, node, self.mul())
        return node

    def mul(self):
        node = self.unary()
        while self.peek() and self.peek()[0] == "op" and self.peek()[1] in ("*", "/"):
            op = self.eat()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek() and self.peek() == ("op", "-"):
            self.eat()
            return ("neg", self.unary())
        return self.call()

    def call(self):
        node = self.atom()
        while True:
            if self.peek() and self.peek() == ("op", "("):
                self.eat()
                args = []
                if not (self.peek() and self.peek() == ("op", ")")):
                    args.append(self.expr())
                    while self.peek() and self.peek() == ("op", ","):
                        self.eat()
                        args.append(self.expr())
                self.eat("op", ")")
                node = ("call", node, args)
                continue
            if self.peek() and self.peek() == ("op", "."):
                self.eat()
                name = self.eat("name")[1]
                node = ("attr", node, name)
                continue
            if self.peek() and self.peek() == ("op", "["):
                self.eat()
                idx = self.expr()
                self.eat("op", "]")
                node = ("index", node, idx)
                continue
            break
        return node

    def atom(self):
        tok = self.peek()
        if tok is None:
            raise ExprError("SyntaxError", "unexpected end")
        if tok[0] == "num":
            self.eat()
            return ("num", tok[1])
        if tok[0] == "str":
            self.eat()
            return ("str", tok[1])
        if tok[0] == "name":
            self.eat()
            return ("name", tok[1])
        if tok == ("op", "("):
            self.eat()
            node = self.expr()
            self.eat("op", ")")
            return node
        if tok == ("op", "["):
            self.eat()
            items = []
            if not (self.peek() and self.peek() == ("op", "]")):
                items.append(self.expr())
                while self.peek() and self.peek() == ("op", ","):
                    self.eat()
                    items.append(self.expr())
            self.eat("op", "]")
            return ("arr", items)
        raise ExprError("SyntaxError", "bad atom")


def _hash_noise(seed, t):
    # smooth value noise from a documented integer hash
    x = float(t)
    i = math.floor(x)
    f = x - i
    def h(n):
        n = (int(n) * 374761393 + int(seed) * 668265263) & 0xFFFFFFFF
        n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFFFF) / 4294967295.0
    a = h(i)
    b = h(i + 1)
    u = f * f * (3 - 2 * f)
    return a + (b - a) * u


def _lerp(a, b, u):
    if isinstance(a, list):
        return [a[i] + (b[i] - a[i]) * u for i in range(len(a))]
    return a + (b - a) * u


def _ease_u(u, kind):
    u = max(0.0, min(1.0, u))
    if kind == "ease":
        return u * u * (3 - 2 * u)
    if kind == "easeIn":
        return u * u
    if kind == "easeOut":
        return 1 - (1 - u) * (1 - u)
    return u


class Engine:
    def __init__(self, scene):
        self.scene = scene
        self.time = float(scene.get("time", 0))
        self.value = scene.get("value", 0)
        self.seed = None
        self.rng_i = 0

    def _scale_pair(self, layer):
        scale = layer.get("scale", [100, 100])
        sx = float(scale[0])
        sy = float(scale[1] if len(scale) > 1 else scale[0])
        # AE scale is percent. A value of 1 means 1 percent only if the scene says so.
        if layer.get("scale_unit") == "fraction":
            return sx, sy
        return sx / 100.0, sy / 100.0

    def _apply_layer(self, layer, point):
        ax, ay = layer.get("anchor", [0, 0])[:2]
        px, py = layer.get("position", [0, 0])[:2]
        sx, sy = self._scale_pair(layer)
        rot = math.radians(float(layer.get("rotation", 0)))
        x = (float(point[0]) - float(ax)) * sx
        y = (float(point[1]) - float(ay)) * sy
        # Positive rotation is clockwise, matching the compositor oracle.
        xr = x * math.cos(rot) + y * math.sin(rot)
        yr = -x * math.sin(rot) + y * math.cos(rot)
        return [xr + float(px), yr + float(py)]

    def _unapply_layer(self, layer, point):
        ax, ay = layer.get("anchor", [0, 0])[:2]
        px, py = layer.get("position", [0, 0])[:2]
        sx, sy = self._scale_pair(layer)
        if abs(sx) < 1e-15 or abs(sy) < 1e-15:
            raise ExprError("ValueError", "UNDEFINED scale 0")
        rot = math.radians(float(layer.get("rotation", 0)))
        x = float(point[0]) - float(px)
        y = float(point[1]) - float(py)
        xr = x * math.cos(rot) - y * math.sin(rot)
        yr = x * math.sin(rot) + y * math.cos(rot)
        return [xr / sx + float(ax), yr / sy + float(ay)]

    def _layer_chain(self):
        layer = dict(self.scene.get("layer", {}))
        layers = self.scene.get("layers", {})
        chain = [layer]
        seen = set()
        parent_id = layer.get("parent")
        while parent_id:
            if parent_id in seen:
                raise ExprError("ValueError", "parent cycle")
            seen.add(parent_id)
            if parent_id not in layers:
                raise ExprError("ValueError", "missing parent")
            parent = dict(layers[parent_id])
            chain.append(parent)
            parent_id = parent.get("parent")
        return chain

    def _to_comp(self, point):
        p = [float(point[0]), float(point[1])]
        for layer in self._layer_chain():
            p = self._apply_layer(layer, p)
        return p

    def _from_comp(self, point):
        p = [float(point[0]), float(point[1])]
        for layer in reversed(self._layer_chain()):
            p = self._unapply_layer(layer, p)
        return p

    def evaluate(self, text):
        if text is None or str(text).strip() == "":
            raise ExprError("SyntaxError", "empty expression")
        parts = [p.strip() for p in text.split(";") if p.strip()]
        value = None
        for part in parts:
            tree = Parser(tokenize(part)).parse()
            value = self.run(tree)
        return value

    def eval(self, text):
        return self.evaluate(text)

    def run(self, node):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "str":
            return node[1]
        if kind == "arr":
            return [self.run(x) for x in node[1]]
        if kind == "neg":
            v = self.run(node[1])
            return [-x for x in v] if isinstance(v, list) else -v
        if kind == "bin":
            a = self.run(node[2])
            b = self.run(node[3])
            op = node[1]
            if isinstance(a, list) or isinstance(b, list):
                if not isinstance(a, list):
                    a = [a] * len(b)
                if not isinstance(b, list):
                    b = [b] * len(a)
                if op == "+":
                    return [a[i] + b[i] for i in range(len(a))]
                if op == "-":
                    return [a[i] - b[i] for i in range(len(a))]
                if op == "*":
                    return [a[i] * b[i] for i in range(len(a))]
                if op == "/":
                    return [a[i] / b[i] for i in range(len(a))]
            if op == "+":
                if isinstance(a, str) or isinstance(b, str):
                    return str(a) + str(b)
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                if b == 0:
                    raise ExprError("ZeroDivisionError", "divide by zero")
                return a / b
        if kind == "name":
            return self.name(node[1])
        if kind == "attr":
            obj = self.run(node[1])
            return self.attr(obj, node[2])
        if kind == "index":
            obj = self.run(node[1])
            idx = int(self.run(node[2]))
            return obj[idx]
        if kind == "call":
            return self.call(node[1], node[2])
        raise ExprError("RuntimeError", "bad node")

    def name(self, name):
        if name == "true":
            return True
        if name == "false":
            return False
        if name == "time":
            return self.time
        if name == "value":
            return self.value
        if name == "thisComp":
            return {"__type": "comp"}
        if name == "thisLayer":
            return {"__type": "layer"}
        if name == "text":
            return {"__type": "text"}
        if name in self.scene.get("vars", {}):
            return self.scene["vars"][name]
        raise ExprError("NameError", name)

    def attr(self, obj, name):
        if isinstance(obj, dict) and obj.get("__type") == "comp":
            if name == "width":
                return self.scene.get("comp", {}).get("width", 1920)
            if name == "height":
                return self.scene.get("comp", {}).get("height", 1080)
            if name == "duration":
                return self.scene.get("comp", {}).get("duration", 10)
        if isinstance(obj, dict) and obj.get("__type") == "layer":
            layer = self.scene.get("layer", {})
            if name in layer:
                return layer[name]
            if name == "transform":
                return {"__type": "transform"}
            if name == "sourceRectAtTime":
                return {"__type": "fn", "name": "sourceRectAtTime"}
            if name == "toComp":
                return {"__type": "fn", "name": "toComp"}
            if name == "fromComp":
                return {"__type": "fn", "name": "fromComp"}
        if isinstance(obj, dict) and obj.get("__type") == "key":
            if name == "time":
                return obj["t"]
            if name == "value":
                return obj["v"]
        if isinstance(obj, dict) and obj.get("__type") == "text":
            if name == "sourceText":
                return self.scene.get("text", "")
        if isinstance(obj, dict) and obj.get("__type") == "transform":
            return self.scene.get("layer", {}).get(name, 0)
        if isinstance(obj, str) and name == "length":
            return len(obj)
        if isinstance(obj, list) and name == "length":
            return len(obj)
        raise ExprError("NameError", name)

    def call(self, fn_node, arg_nodes):
        args = [self.run(a) for a in arg_nodes]
        if fn_node[0] == "name":
            return self.fn(fn_node[1], args)
        if fn_node[0] == "attr":
            obj = self.run(fn_node[1])
            if isinstance(obj, dict) and obj.get("__type") == "fn":
                return self.fn(obj["name"], args)
            # property methods: loopOut, valueAtTime, key, nearestKey
            return self.fn(fn_node[2], args, obj)
        # sourceRectAtTime stored as attr that returns fn dict, then call
        target = self.run(fn_node) if fn_node[0] != "attr" else None
        if isinstance(target, dict) and target.get("__type") == "fn":
            return self.fn(target["name"], args)
        raise ExprError("TypeError", "not callable")

    def keys(self):
        return self.scene.get("keys", [])

    def value_at(self, t):
        keys = self.keys()
        if not keys:
            return self.value
        if t <= keys[0]["t"]:
            return keys[0]["v"]
        if t >= keys[-1]["t"]:
            return keys[-1]["v"]
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            if a["t"] <= t <= b["t"]:
                u = 0 if b["t"] == a["t"] else (t - a["t"]) / (b["t"] - a["t"])
                return _lerp(a["v"], b["v"], u)
        return keys[-1]["v"]

    def loop_time(self, t, kind, mode):
        keys = self.keys()
        if len(keys) < 2:
            return t
        t0 = keys[0]["t"]
        t1 = keys[-1]["t"]
        span = t1 - t0
        if span <= 0:
            return t
        if mode == "out" and t > t1:
            dt = t - t1
        elif mode == "in" and t < t0:
            dt = t0 - t
        else:
            return t
        if kind == "cycle":
            if mode == "out":
                return t0 + ((t - t0) % span)
            return t1 - ((t0 - t) % span)
        if kind == "pingpong":
            cycle = dt / span
            n = int(math.floor(cycle))
            frac = cycle - n
            if n % 2 == 0:
                return t1 - frac * span if mode == "out" else t0 + frac * span
            return t0 + frac * span if mode == "out" else t1 - frac * span
        return t

    def fn(self, name, args, bound=None):
        if name == "linear":
            if len(args) < 5:
                raise ExprError("TypeError", "linear needs 5 args")
            t, tmin, tmax, v1, v2 = args
            if tmax == tmin:
                return v1
            u = (t - tmin) / (tmax - tmin)
            u = max(0.0, min(1.0, u))
            return _lerp(v1, v2, u)
        if name in ("ease", "easeIn", "easeOut"):
            if len(args) < 5:
                raise ExprError("TypeError", "ease needs 5 args")
            t, tmin, tmax, v1, v2 = args
            u = 0 if tmax == tmin else (t - tmin) / (tmax - tmin)
            return _lerp(v1, v2, _ease_u(u, name))
        if name == "clamp":
            if len(args) < 3:
                raise ExprError("TypeError", "clamp needs 3 args")
            v, lo, hi = args
            if isinstance(v, list):
                return [min(hi, max(lo, x)) for x in v]
            return min(hi, max(lo, v))
        if name == "seedRandom":
            self.seed = int(args[0])
            self.rng_i = 0
            return 0
        if name == "random":
            seed = 1 if self.seed is None else self.seed
            self.rng_i += 1
            n = _hash_noise(seed, self.rng_i)
            if len(args) == 0:
                return n
            if len(args) == 1:
                return n * args[0]
            return args[0] + n * (args[1] - args[0])
        if name == "wiggle":
            freq = args[0] if args else 1
            amp = args[1] if len(args) > 1 else 1
            seed = self.scene.get("wiggle_seed", 1)
            n = _hash_noise(seed, self.time * freq) * 2 - 1
            base = self.value
            if isinstance(base, list):
                return [base[i] + n * amp for i in range(len(base))]
            return base + n * amp
        if name == "posterizeTime":
            fps = args[0]
            if fps == 0:
                raise ExprError("ValueError", "posterizeTime 0")
            self.time = math.floor(self.time * fps) / fps
            return self.time
        if name == "valueAtTime":
            return self.value_at(args[0])
        if name == "loopOut":
            kind = args[0] if args else "cycle"
            t = self.loop_time(self.time, kind, "out")
            if kind == "offset" and self.keys():
                keys = self.keys()
                span = keys[-1]["t"] - keys[0]["t"]
                if self.time > keys[-1]["t"] and span > 0:
                    n = math.floor((self.time - keys[0]["t"]) / span)
                    local = keys[0]["t"] + ((self.time - keys[0]["t"]) % span)
                    base_v = self.value_at(local)
                    if isinstance(keys[0]["v"], list):
                        delta = [keys[-1]["v"][i] - keys[0]["v"][i] for i in range(len(keys[0]["v"]))]
                        return [base_v[i] + n * delta[i] for i in range(len(base_v))]
                    delta = keys[-1]["v"] - keys[0]["v"]
                    return base_v + n * delta
            if kind == "continue" and self.keys():
                keys = self.keys()
                if self.time > keys[-1]["t"]:
                    dt = keys[-1]["t"] - keys[-2]["t"]
                    slope = 0 if dt == 0 else (keys[-1]["v"] - keys[-2]["v"]) / dt
                    return keys[-1]["v"] + slope * (self.time - keys[-1]["t"])
            return self.value_at(t)
        if name == "loopIn":
            kind = args[0] if args else "cycle"
            t = self.loop_time(self.time, kind, "in")
            return self.value_at(t)
        if name == "key":
            keys = self.keys()
            if not args:
                raise ExprError("TypeError", "key needs an index")
            i = int(args[0]) - 1
            if i < 0 or i >= len(keys):
                raise ExprError("IndexError", "key")
            return {"__type": "key", "t": keys[i]["t"], "v": keys[i]["v"]}
        if name == "nearestKey":
            keys = self.keys()
            if not keys:
                raise ExprError("IndexError", "nearestKey")
            if not args:
                raise ExprError("TypeError", "nearestKey needs a time")
            t = args[0]
            best = min(keys, key=lambda k: abs(k["t"] - t))
            return {"__type": "key", "t": best["t"], "v": best["v"]}
        if name == "toComp":
            if not args:
                raise ExprError("TypeError", "toComp needs a point")
            return self._to_comp(args[0])
        if name == "fromComp":
            if not args:
                raise ExprError("TypeError", "fromComp needs a point")
            return self._from_comp(args[0])
        if name == "sourceRectAtTime":
            src = self.scene.get("source", {"width": 100, "height": 50, "left": 0, "top": 0})
            return src
        if name == "add":
            return args[0] + args[1]
        if name == "length":
            a, b = args[0], args[1]
            return math.hypot(b[0] - a[0], b[1] - a[1])
        if name == "degreesToRadians":
            return args[0] * math.pi / 180.0
        if name == "radiansToDegrees":
            return args[0] * 180.0 / math.pi
        if name == "timeToFrames":
            fps = self.scene.get("comp", {}).get("fps", 24)
            return args[0] * fps
        raise ExprError("NameError", name)
