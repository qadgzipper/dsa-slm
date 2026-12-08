"""Step 1 of DPO: build "good answer vs bad answer" pairs from the model's own mistakes.

For training problems we can check automatically:
  - coding problems: the model writes a solution, we run it on the examples in the problem.
    If it fails and the reference answer passes -> pair (chosen = reference, rejected = model's answer).
  - multiple choice: if the model picks the wrong letter -> pair (chosen = reference, rejected = model's answer).
100 coding problems are kept aside (never used for pairs) to measure the pass rate before and after DPO.

usage:
  python3 training/dpo/make_pairs.py gen  [--model dsa-tutor] [--code 450]   # ask the model (resumable)
  python3 training/dpo/make_pairs.py test [--model dsa-tutor]                # pass rate on the 100 kept-aside problems
  python3 training/dpo/make_pairs.py pairs                                   # write pairs.jsonl from what was generated
Rests 90 s after every 20 answers so a fanless laptop stays cool.
"""
import argparse, json, os, random, re, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from tutor import verify

ap = argparse.ArgumentParser()
ap.add_argument("step", choices=["gen", "test", "pairs"])
ap.add_argument("--model", default="dsa-tutor")
ap.add_argument("--code", type=int, default=450, help="coding problems to try for pairs")
args = ap.parse_args()


def picked_letter(text, question=None):   # same rules as eval/score.py
    pats = (r"(?:correct|right)\s+(?:answer|option|choice)[^\n]{0,80}?(?:\bis\b|:)\s*\**\s*\(?([A-D])\b",
            r"answer is\s*[:\-]?\s*\**\s*\(?([A-D])\b",
            r"^\W*\(?([A-D])[\).:]",
            r"\bOption\s+([A-D])\b")
    for pat in pats:
        m = re.search(pat, text, re.M | re.I)
        if m:
            return m.group(1).upper()
    if question:
        opts = dict(re.findall(r"^([A-D])\. (.+)$", question, re.M))
        head = text[:300].lower()
        hits = [(head.find(o.lower().strip()), l) for l, o in opts.items() if len(o.strip()) > 2 and o.lower().strip() in head]
        if hits:
            return min(hits)[1]
    return None


# ---------- the problems ----------
rows = [json.loads(l) for l in open(os.path.join(ROOT, "final_train.jsonl"), encoding="utf-8")]
seen, code, mcq = set(), [], []
for r in rows:
    m = r["messages"]
    if m[0]["role"] == "system":
        continue
    q, a = m[-2]["content"], m[-1]["content"]
    if q in seen:
        continue
    seen.add(q)
    if "Explain the approach to this problem" in q[:200]:
        if verify.examples(q) and verify.python_code(a):
            code.append({"kind": "code", "prompt": q, "reference": a})
    elif re.search(r"^A\. .+$", q, re.M) and picked_letter(a, q):
        mcq.append({"kind": "mcq", "prompt": q, "reference": a, "key": picked_letter(a, q)})

random.seed(7)
random.shuffle(code)
test_set, pool = code[:100], code[100:]

SYSTEM = "You are a data structures tutor for placements and exams."


def ask(prompt, temperature):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    body = json.dumps({"model": args.model, "messages": msgs, "stream": False, "keep_alive": "5m",
                       "options": {"temperature": temperature, "top_p": 0.9, "num_ctx": 4096,
                                   "num_predict": 1024}}).encode()
    req = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["message"]["content"]


def grade(item, answer):
    if item["kind"] == "mcq":
        return picked_letter(answer, item["prompt"]) == item["key"]
    rep = verify.check(item["prompt"], answer)
    return bool(rep) and rep["passed"] == rep["total"]


def run(items, path, temperature):
    done = set()
    if os.path.exists(path):
        done = {json.loads(l)["prompt"] for l in open(path, encoding="utf-8")}
    todo = [it for it in items if it["prompt"] not in done]
    print(f"{len(done)} already done, {len(todo)} to go -> {path}", flush=True)
    t0, work = time.time(), 0.0
    with open(path, "a", encoding="utf-8") as f:
        for i, it in enumerate(todo, 1):
            ans = ask(it["prompt"], temperature)
            ok = grade(it, ans)
            rec = dict(it, answer=ans, model_ok=ok)
            if it["kind"] == "code":
                rec["reference_ok"] = grade(it, it["reference"])
            f.write(json.dumps(rec) + "\n"); f.flush()
            work += 1 if it["kind"] == "code" else 0.3          # short MCQ answers count less
            print(f"[{i}/{len(todo)}] {it['kind']} {'pass' if ok else 'FAIL'}  ({time.time() - t0:.0f}s)", flush=True)
            if work >= 20 and i < len(todo):
                print("resting 90 s to cool down...", flush=True)
                time.sleep(90); work = 0
            else:
                time.sleep(2)


if args.step == "gen":
    tag = args.model.replace(":", "_")
    run(mcq + pool[:args.code], os.path.join(HERE, f"gen_{tag}.jsonl"), temperature=0.7)

elif args.step == "test":
    tag = args.model.replace(":", "_")
    path = os.path.join(HERE, f"codetest_{tag}.jsonl")
    run(test_set, path, temperature=0.2)          # same temperature the app uses
    res = [json.loads(l) for l in open(path, encoding="utf-8")]
    ok = sum(r["model_ok"] for r in res)
    print(f"\n{args.model}: {ok}/{len(res)} coding answers pass all examples")

else:
    pairs = []
    for path in sorted(f for f in os.listdir(HERE) if f.startswith("gen_")):
        for l in open(os.path.join(HERE, path), encoding="utf-8"):
            r = json.loads(l)
            if r["model_ok"] or (r["kind"] == "code" and not r["reference_ok"]):
                continue
            pairs.append({"prompt": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["prompt"]}],
                          "chosen": [{"role": "assistant", "content": r["reference"]}],
                          "rejected": [{"role": "assistant", "content": r["answer"]}],
                          "kind": r["kind"]})
    out = os.path.join(HERE, "pairs_ds", "pairs.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    kinds = {k: sum(p["kind"] == k for p in pairs) for k in ("code", "mcq")}
    print(f"{len(pairs)} pairs ({kinds}) -> {out}")
