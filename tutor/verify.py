"""Check the model's Python solution against the examples in the problem statement.

The problem text usually contains examples like:
    Input: nums = [2,7,11,15], target = 9
    Output: [0,1]
We pull those out, run the model's code on each input in a separate Python process
(with a time limit, in an empty temp folder), and compare the result with the expected output.
"""
import ast, json, os, re, subprocess, sys, tempfile

LIT = {"true": "True", "false": "False", "null": "None"}


def _lit(s):
    s = s.strip().rstrip(",").strip()
    s = re.sub(r"\b(true|false|null)\b", lambda m: LIT[m.group(1)], s)
    v = ast.literal_eval(s)
    return _norm(v)


def _norm(v):
    """LeetCode text in the dataset sometimes has stray spaces inside strings."""
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, list):
        return [_norm(x) for x in v]
    return v


def _split_args(s):
    """'nums = [1,2], target = 9' -> [('nums','[1,2]'), ('target','9')] (commas inside brackets/quotes ignored)."""
    names = list(re.finditer(r"(?:^|,)\s*([A-Za-z_]\w*)\s*=\s*", s))
    out = []
    for i, m in enumerate(names):
        end = names[i + 1].start() if i + 1 < len(names) else len(s)
        out.append((m.group(1), s[m.end():end]))
    return out


def examples(problem):
    text = problem.replace("**", "").replace("`", "")
    found = []
    for m in re.finditer(r"Input:\s*(.+?)\s*\n\s*Output:\s*(.+?)\s*(?:\n|$)", text):
        try:
            args = [(k, _lit(v)) for k, v in _split_args(m.group(1))]
            if not args:
                continue
            found.append({"args": args, "expected": _lit(m.group(2))})
        except Exception:
            continue  # example we can't parse (e.g. linked lists / trees given as pictures): skip it
    return found


def python_code(answer):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", answer, re.S)
    blocks = [b for b in blocks if re.search(r"^\s*(class Solution|def )", b, re.M)]
    return blocks[-1] if blocks else None


HARNESS = r'''
import json, sys, inspect
from typing import *
import collections, heapq, math, itertools, functools, bisect, re, string
from collections import *
from functools import *
from heapq import *
from itertools import *
from bisect import *
src = open(sys.argv[1]).read()
case = json.loads(open(sys.argv[2]).read())
# sandbox: from here on the solution may not touch files, the network or other programs
import os as _os, sysconfig as _sc
_ok = tuple(sorted({_os.path.realpath(p) for p in (_sc.get_paths().get(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")) if p}))
_BLOCK = ("socket.", "subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.spawn", "os.kill", "os.remove",
          "os.unlink", "os.rename", "os.rmdir", "os.mkdir", "os.listdir", "os.scandir", "os.chdir", "os.chmod", "os.chown",
          "os.link", "os.symlink", "os.truncate", "os.putenv", "os.unsetenv", "shutil.", "ctypes.", "urllib.", "webbrowser.",
          "pty.", "glob.", "sqlite3.", "mmap.")
def _guard(ev, args):
    if ev == "open":
        path, mode, flags = (list(args) + [None, None, 0])[:3]
        if isinstance(path, int):
            return
        writing = any(c in str(mode or "") for c in "wax+") or (mode is None and (flags or 0) & (_os.O_WRONLY | _os.O_RDWR | _os.O_CREAT))
        if writing or not _os.path.realpath(str(path)).startswith(_ok):
            raise PermissionError("file access is disabled in the code check")
    elif ev.startswith(_BLOCK) or (ev == "import" and args and args[0] in ("ctypes", "_ctypes")):
        raise PermissionError(ev + " is disabled in the code check")
sys.addaudithook(_guard)
g = {"__name__": "solution"}
exec(compile("from typing import *\nimport collections, heapq, math, itertools, functools, bisect\nfrom collections import *\n" + src, "solution.py", "exec"), g)
if "Solution" in g:
    obj = g["Solution"]()
    names = [n for n, f in inspect.getmembers(obj, callable) if not n.startswith("_")]
    fn = getattr(obj, names[-1]) if names else None
    # prefer the method defined first in the source (usually the entry point)
    order = [n for n in names if ("def " + n + "(") in src]
    order.sort(key=lambda n: src.index("def " + n + "("))
    if order:
        fn = getattr(obj, order[0])
else:
    fns = [v for k, v in g.items() if inspect.isfunction(v) and v.__module__ == "solution"]
    fn = fns[-1] if fns else None
if fn is None:
    print(json.dumps({"error": "no function found"})); sys.exit()
args = case["args"]
params = list(inspect.signature(fn).parameters)
try:
    if all(k in params for k, _ in args):
        res = fn(**{k: v for k, v in args})
    else:
        res = fn(*[v for _, v in args])
except Exception as e:
    print(json.dumps({"error": type(e).__name__ + ": " + str(e)})); sys.exit()
if isinstance(res, tuple): res = list(res)
if isinstance(res, str): res = res.strip()
print(json.dumps({"result": res}, default=str))
'''


def _limits():
    """CPU, memory and file-size caps for the solution process (Linux and macOS)."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    except Exception:
        pass


def run_case(code, case, timeout=5):
    with tempfile.TemporaryDirectory() as tmp:
        sp, cp, hp = (os.path.join(tmp, n) for n in ("solution.py", "case.json", "harness.py"))
        open(sp, "w").write(code)
        open(cp, "w").write(json.dumps(case))
        open(hp, "w").write(HARNESS)
        try:
            p = subprocess.run([sys.executable, "-I", hp, sp, cp], cwd=tmp, capture_output=True, text=True,
                               timeout=timeout, env={"PATH": "/usr/bin:/bin"}, preexec_fn=_limits)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"took longer than {timeout}s"}
        try:
            out = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            return {"ok": False, "error": (p.stderr.strip().splitlines() or ["crashed"])[-1][:200]}
        if not isinstance(out, dict) or ("result" not in out and "error" not in out):
            return {"ok": False, "error": "solution printed output instead of returning"}
        if "error" in out:
            return {"ok": False, "error": out["error"][:200]}
        got, exp = out["result"], case["expected"]
        ok = got == exp or (isinstance(got, float) and isinstance(exp, (int, float)) and abs(got - exp) < 1e-5)
        return {"ok": ok, "got": got, "expected": exp}


def check(problem, answer):
    """Returns None if there is nothing to check, else {passed, total, cases:[...]}."""
    code = python_code(answer)
    cases = examples(problem)
    if not code or not cases:
        return None
    results = []
    for c in cases[:5]:
        r = run_case(code, c)
        r["input"] = ", ".join(f"{k} = {json.dumps(v)}" for k, v in c["args"])
        results.append(r)
    return {"passed": sum(r["ok"] for r in results), "total": len(results), "cases": results}


def fix_prompt(problem, answer, report):
    bad = next(r for r in report["cases"] if not r["ok"])
    why = ("raised " + bad["error"]) if bad.get("error") else f"returned {json.dumps(bad.get('got'))} but expected {json.dumps(bad['expected'])}"
    return (f"{problem}\n\nYour previous Python solution was:\n```python\n{python_code(answer)}\n```\n"
            f"It fails on input {bad['input']}: it {why}. "
            f"Find the bug, explain it in one or two sentences, and give the corrected Python solution.")
