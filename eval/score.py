"""Grade every results file in eval/results and print a comparison table.

mcq   : did the model pick the right letter
open  : meaning-similarity to the reference answer (embeddinggemma, 0-100)
plan  : rule checks against the student profile (weak topics, day count, difficulty, real problems)
"""
import ast, glob, json, os, re, urllib.request, statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMBED = "embeddinggemma"

# problem bank from the generator (read with ast so the generator doesn't run)
src = open(os.path.join(ROOT, "gen_personalization.py"), encoding="utf-8").read()
bank = next(ast.literal_eval(n.value) for n in ast.parse(src).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "P")
DIFF = {name: d for probs in bank.values() for name, d in probs}
TOPIC_OF = {}
for t, probs in bank.items():
    for name, _ in probs:
        TOPIC_OF.setdefault(name, set()).add(t)
CAP = {"beginner": "Medium", "intermediate": "Medium", "advanced": "Hard"}
ORDER = ["Easy", "Medium", "Hard"]

def embed(texts):
    body = json.dumps({"model": EMBED, "input": texts}).encode()
    req = urllib.request.Request("http://localhost:11434/api/embed", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["embeddings"]

def cos(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((sum(x * x for x in a) ** .5) * (sum(y * y for y in b) ** .5))

def picked_letter(text, question=None):
    """The option letter an answer commits to. Tries explicit letters first; if none, matches the
    option text stated near the start of the answer (same rules for every model)."""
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


def profile(system):
    g = lambda k: re.search(rf"- {k}: (.*)", system).group(1).strip()
    solved = dict((m.group(1).strip(), int(m.group(2))) for m in re.finditer(r"([A-Za-z ]+?) (\d+)(?:,|$)", g("Problems solved")))
    return {"days": int(g("Days left")), "level": g("Level"), "weak": [w.strip() for w in g("Weak topics").split(",")], "solved": solved}

def problems_named(out):
    """Problem names in the order they appear. Longest names first, so 'Two Sum II ...' isn't also
    counted as 'Two Sum'; names that are also topic names (e.g. 'Binary Search') are skipped."""
    low, found = out.lower(), []
    for n in sorted(DIFF, key=len, reverse=True):
        if n in bank:
            continue
        i = low.find(n.lower())
        if i >= 0:
            found.append((i, n))
            low = low.replace(n.lower(), "#" * len(n))
    return [n for _, n in sorted(found)]


def check_plan(t, out):
    p = profile(t["messages"][0]["content"])
    ref = t["reference"]
    low = out.lower()
    named = problems_named(out)
    checks = {"difficulty_ok": all(ORDER.index(DIFF[n]) <= ORDER.index(CAP[p["level"]]) for n in named)}
    if ref.startswith("Here's a"):              # day-by-day plan
        days = [int(d) for d in re.findall(r"Day (\d+)", out)]
        checks["right_day_count"] = bool(days) and max(days) == p["days"]
        checks["weak_topics_covered"] = all(w.lower() in low for w in p["weak"])
    elif ref.startswith("Start with"):          # what next
        first = min(p["weak"], key=lambda w: p["solved"].get(w, 0))
        pos = {w: low.find(w.lower()) for w in p["weak"] if w.lower() in low}
        checks["starts_with_weakest"] = bool(pos) and min(pos, key=pos.get) == first
        checks["problems_match_topic"] = bool(named) and all(first in TOPIC_OF[n] for n in named[:3])
    else:                                       # progress review
        two = [k for k, _ in sorted(p["solved"].items(), key=lambda kv: kv[1])[:2]]
        checks["names_two_weakest"] = all(k.lower() in low for k in two)
    return checks

LABELS = {
    "qwen2.5_3b": "Base Qwen2.5-3B",
    "dsa-tutor": "Fine-tuned DSA model (3B)",
    "qwen2.5_3b+system": "Base Qwen2.5-3B + router/RAG/planner",
    "dsa-tutor+system": "Fine-tuned 3B + router/RAG/planner (full tutor)",
    "granite3.3_2b": "IBM Granite 3.3 2B",
    "granite3.3_2b+system": "IBM Granite 3.3 2B + router/RAG/planner",
    "dsa-tutor_cpu": "Fine-tuned 3B, CPU only (no GPU)",
}
ORDER_ROWS = list(LABELS)

rows = []
for path in glob.glob(os.path.join(ROOT, "eval/results/*.jsonl")):
    name = os.path.basename(path)[:-6]
    res = [json.loads(l) for l in open(path, encoding="utf-8")]
    if not res:
        continue
    mcq = [r for r in res if r["kind"] == "mcq"]
    opn = [r for r in res if r["kind"] == "open"]
    pln = [r for r in res if r["kind"] == "plan"]
    sims = []
    if opn:
        e = embed([r["output"] for r in opn] + [r["reference"] for r in opn])
        sims = [100 * cos(e[i], e[i + len(opn)]) for i in range(len(opn))]
    plan_checks = [check_plan(r, r["output"]) for r in pln]
    per_check = {}
    for c in plan_checks:
        for k, v in c.items():
            per_check.setdefault(k, []).append(v)
    tps = [r["tok_per_s"] for r in res if r.get("tok_per_s")]
    rows.append({
        "key": name, "label": LABELS.get(name, name), "n": len(res),
        "mcq": (sum(picked_letter(r["output"], r["messages"][-1]["content"]) == r["answer"] for r in mcq if r["source"] != "fresh"),
                sum(1 for r in mcq if r["source"] != "fresh")),
        "fresh": (sum(picked_letter(r["output"], r["messages"][-1]["content"]) == r["answer"] for r in mcq if r["source"] == "fresh"),
                  sum(1 for r in mcq if r["source"] == "fresh")),
        "open_sim": st.mean(sims) if sims else None,
        "plans": (sum(all(c.values()) for c in plan_checks), len(pln)),
        "words": st.mean(len(r["output"].split()) for r in res),
        "sec": st.mean(r["seconds"] for r in res),
        "tps": st.mean(tps) if tps else None,
        "checks": {k: f"{100*sum(v)/len(v):.0f}%" for k, v in per_check.items()},
    })
rows.sort(key=lambda r: ORDER_ROWS.index(r["key"]) if r["key"] in ORDER_ROWS else 99)

def frac(t):
    k, n = t
    return f"{k}/{n} ({100*k/n:.0f}%)" if n else "-"

lines = ["| Setup | Questions | Notes MCQ | Fresh MCQ | Study plans fully correct | Meaning match (0-100) | Words / answer | Seconds / answer | Tokens / s |",
         "|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    sim = "-" if r["open_sim"] is None else f"{r['open_sim']:.1f}"
    tps = "-" if r["tps"] is None else f"{r['tps']:.0f}"
    lines.append(f"| {r['label']} | {r['n']} | {frac(r['mcq'])} | {frac(r['fresh'])} | {frac(r['plans'])} | {sim} | {r['words']:.0f} | {r['sec']:.1f} | {tps} |")
table = "\n".join(lines)
checks = "\n".join(f"- **{r['label']}**: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in r["checks"].items())
                   for r in rows if r["checks"])
report = f"""# Benchmark results

Held-out test set: 40 course-notes questions, 20 gap-topic questions, 30 study-plan requests, plus 60 fresh
multiple-choice questions written only for evaluation (eval/fresh_mcq.py, answers spread evenly over A-D).
None of these were in the training data. All runs on an Apple M4 MacBook Air (16 GB) through Ollama, temperature 0.

{table}

**How each column is measured**
- *Notes MCQ* / *Fresh MCQ*: the letter the model picks, compared with the answer key.
- *Study plans fully correct*: code checks against the student profile: right number of days, weak topics covered,
  problem difficulty within the student's level, advice starts with the weakest topic, problems belong to the right topic.
- *Meaning match*: embedding similarity (embeddinggemma) between the answer and the reference answer. The references
  were written in the fine-tuning style, so this column favors the fine-tuned model; treat it as a style/content signal.
- *Seconds / answer* includes retrieval for the router/RAG setups.

**Study-plan checks passed**
{checks}
"""
open(os.path.join(ROOT, "eval/RESULTS.md"), "w", encoding="utf-8").write(report)
print(table)
print()
print(checks)
print("\nwrote eval/RESULTS.md")
