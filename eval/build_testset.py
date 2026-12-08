"""Collect the held-out test questions (never seen in training) into eval/testset.jsonl."""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

def load(p): return [json.loads(l) for l in open(p, encoding="utf-8")]

def mcq_answer(text):
    m = re.search(r"correct answer is\s*\**\s*([A-D])\b", text)
    return m.group(1) if m else None

seen = {r["messages"][-2]["content"] for r in load("final_train.jsonl")}
tests = []

# 1. notes + gap rows that merge.py held out (present in the source file, absent from final_train)
for src in ("notes", "gap"):
    for r in load(f"{src}_train.jsonl"):
        q, a = r["messages"][-2]["content"], r["messages"][-1]["content"]
        if q in seen:
            continue
        letter = mcq_answer(a) if re.search(r"\nA\.", q) else None
        tests.append({"source": src, "kind": "mcq" if letter else "open",
                      "messages": r["messages"][:-1], "reference": a, "answer": letter})

# 2. personalization test set: rerun the seeded generator in a temp copy so repo files stay untouched
with tempfile.TemporaryDirectory() as tmp:
    shutil.copy("gen_personalization.py", tmp)
    subprocess.run([sys.executable, "-I", os.path.join(tmp, "gen_personalization.py")],
                   check=True, capture_output=True)
    regen = open(os.path.join(tmp, "personalization_train.jsonl"), encoding="utf-8").read()
    if regen != open("personalization_train.jsonl", encoding="utf-8").read():
        sys.exit("Regenerated personalization data differs from the repo copy; test set would not be the true held-out set.")
    for r in load(os.path.join(tmp, "personalization_test.jsonl")):
        tests.append({"source": "personalization", "kind": "plan",
                      "messages": r["messages"][:-1], "reference": r["messages"][-1]["content"], "answer": None})

# 3. fresh multiple-choice questions written only for evaluation (eval/fresh_mcq.py)
if os.path.exists("eval/fresh_mcq.jsonl"):
    tests += load("eval/fresh_mcq.jsonl")

with open("eval/testset.jsonl", "w", encoding="utf-8") as f:
    for t in tests:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")

from collections import Counter
print("test questions:", len(tests), dict(Counter((t["source"], t["kind"]) for t in tests)))
