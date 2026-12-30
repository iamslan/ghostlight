"""Just enough of GNU make to read variables out of the MediaTek SDK's build files."""
import glob, os, re

class Make:
    def __init__(self, preset):
        self.v = dict(preset); self.fixed = set(preset); self.missing = []

    def ex(self, s):
        out, i = "", 0
        while i < len(s):
            if s[i] == "$" and i + 1 < len(s):
                if s[i + 1] in "({":
                    o, c = s[i + 1], {"(": ")", "{": "}"}[s[i + 1]]; d, j = 1, i + 2
                    while j < len(s) and d: d += (s[j] == o) - (s[j] == c); j += 1
                    out += self.call(s[i + 2:j - 1]); i = j; continue
                if s[i + 1] == "$": out += "$"; i += 2; continue
                i += 2; continue
            out += s[i]; i += 1
        return out

    def args(self, s, n):
        r, d, cur = [], 0, ""
        for ch in s:
            d += (ch in "({") - (ch in ")}")
            if ch == "," and d == 0 and len(r) < n - 1: r.append(cur); cur = ""
            else: cur += ch
        return [self.ex(x) for x in r + [cur]]

    def call(self, s):
        m = re.match(r"([a-z]+)\s+(.*)$", s, re.S)
        if m:
            f, a = m.groups()
            if f == "strip": return " ".join(self.ex(a).split())
            if f == "shell": return ""
            if f == "wildcard": return " ".join(x.replace("\\", "/") for p in self.ex(a).split() for x in glob.glob(p))
            if f == "abspath": return " ".join(os.path.abspath(x).replace("\\", "/") for x in self.ex(a).split())
            if f == "dir": return " ".join(os.path.dirname(x) + "/" for x in self.ex(a).split())
            if f == "notdir": return " ".join(os.path.basename(x) for x in self.ex(a).split())
            if f == "findstring": x, y = self.args(a, 2); return x if x.strip() in y else ""
            if f == "subst": x, y, z = self.args(a, 3); return z.replace(x, y)
            if f in ("filter", "filter-out"):
                x, y = self.args(a, 2); w = x.split()
                return " ".join(t for t in y.split() if (t in w) == (f == "filter"))
            if f == "patsubst":
                x, y, z = self.args(a, 3); p = "^" + re.escape(x.strip()).replace("%", "(.*)") + "$"
                return " ".join(re.sub(p, lambda k: y.strip().replace("%", k.group(1) if k.groups() else ""), t) for t in z.split())
            raise SystemExit("make function not supported: " + f)
        s = self.ex(s)
        m = re.match(r"(\w+):(.*)=(.*)$", s)
        if m:
            x, y = m.group(2), m.group(3); x = x if "%" in x else "%" + x; y = y if "%" in y else "%" + y
            return self.call("patsubst %s,%s,$(%s)" % (x, y, m.group(1)))
        return self.ex(self.v.get(s.strip(), ""))

    def cond(self, kind, a):
        if kind in ("ifdef", "ifndef"): return bool(self.v.get(self.ex(a).strip())) == (kind == "ifdef")
        a = a.strip()
        if a[0] == "(": x, y = self.args(a[1:a.rindex(")")], 2)
        else: x, y = [self.ex(q) for q in re.findall(r"[\"']([^\"']*)[\"']", a)]
        return (x.strip() == y.strip()) == (kind == "ifeq")

    def read(self, path, optional=False):
        if not os.path.exists(path):
            if not optional: self.missing.append(path)
            return
        lines = re.sub(r"\\\r?\n", " ", open(path, encoding="utf-8", errors="ignore").read()).splitlines()
        stack = []
        for l in lines:
            if l.startswith("\t") and not re.match(r"\s*(ifeq|ifneq|ifdef|ifndef|else|endif)\b", l) and not re.match(r"\s*[\w.]+\s*[+:?]?=", l): continue
            l = re.sub(r"(^|\s)#.*$", "", l).strip()
            if not l: continue
            m = re.match(r"(ifeq|ifneq|ifdef|ifndef)\b\s*(.*)$", l)
            if m:
                on = all(x[0] for x in stack); r = on and self.cond(*m.groups()); stack.append([r, r]); continue
            if re.match(r"else\b", l):
                top = stack[-1]; rest = l[4:].strip(); on = all(x[0] for x in stack[:-1])
                m = re.match(r"(ifeq|ifneq|ifdef|ifndef)\b\s*(.*)$", rest)
                top[0] = on and not top[1] and (self.cond(*m.groups()) if m else True); top[1] = top[1] or top[0]; continue
            if re.match(r"endif\b", l): stack.pop(); continue
            if not all(x[0] for x in stack): continue
            m = re.match(r"(-?include)\s+(.*)$", l)
            if m:
                for p in self.ex(m.group(2)).split(): self.read(p, m.group(1)[0] == "-")
                continue
            m = re.match(r"(?:export\s+)?([\w.\-]+)\s*(\+=|:=|\?=|=)\s*(.*)$", l)
            if not m: continue
            k, op, val = m.groups()
            if k in self.fixed: continue
            if op == "+=": self.v[k] = (self.v.get(k, "") + " " + self.ex(val)).strip()
            elif op == ":=": self.v[k] = self.ex(val)
            elif op == "?=": self.v.setdefault(k, val)
            else: self.v[k] = val if not re.search(r"\$\(%s\)" % re.escape(k), val) else self.ex(val)

    def words(self, k): return list(dict.fromkeys(self.ex("$(%s)" % k).split()))
