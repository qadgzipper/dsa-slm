"""Ask every test question to a model through Ollama; save answers and speed.

usage: python eval/run_eval.py MODEL [--system] [--cpu] [--limit N]
  --system  run the full tutor (router + planner + RAG) on top of MODEL
  --cpu     force CPU only (no GPU) to show it runs on any laptop
Resumes automatically: questions already in the results file are skipped.
Cools down between questions so a fanless laptop doesn't overheat.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ap = argparse.ArgumentParser()
ap.add_argument("model")
ap.add_argument("--system", action="store_true")
ap.add_argument("--cpu", action="store_true")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--pause", type=float, default=3, help="seconds to rest after each answer")
args = ap.parse_args()

tests = [json.loads(l) for l in open(os.path.join(ROOT, "eval/testset.jsonl"), encoding="utf-8")]
if args.limit:
    tests = tests[:args.limit]

options = {"temperature": 0, "num_ctx": 4096, "num_predict": 1024, "seed": 1}
if args.cpu:
    options["num_gpu"] = 0


def chat(messages):
    body = json.dumps({"model": args.model, "messages": messages, "stream": False, "options": options}).encode()
    req = urllib.request.Request("http://localhost:11434/api/chat", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)


def profile_from_system(system):
    g = lambda k: (re.search(rf"- {k}: (.*)", system) or [None, ""])[1].strip()
    goal = g("Goal")
    m = re.match(r"Placement drive at (.*) \((service|product)-based\)", goal)
    solved = {a.strip(): int(b) for a, b in re.findall(r"([A-Za-z ]+?) (\d+)(?:,|$)", g("Problems solved"))}
    strong = g("Strong topics")
    return {"name": g("Name"), "goal_type": m.group(2) if m else "exam", "company": m.group(1) if m else "",
            "days": int(g("Days left")), "hours": int(g("Study time").split()[0]), "level": g("Level"),
            "weak": [w.strip() for w in g("Weak topics").split(",")],
            "strong": [] if strong.startswith("none") else [s.strip() for s in strong.split(",")], "solved": solved}


def run_system(t):
    from tutor import core
    msgs = t["messages"]
    prof = profile_from_system(msgs[0]["content"]) if msgs[0]["role"] == "system" else None
    t0 = time.time()
    r = core.answer(msgs[-1]["content"], prof, model=args.model,
                    options={k: v for k, v in options.items() if k != "seed"} | {"seed": 1})
    return {"output": r["text"], "route": r["route"], "sources": r["sources"], "tokens": 0, "tok_per_s": 0.0,
            "seconds": round(time.time() - t0, 2)}


def run_plain(t):
    t0 = time.time()
    r = chat(t["messages"])
    return {"output": r["message"]["content"], "tokens": r.get("eval_count", 0),
            "tok_per_s": r.get("eval_count", 0) / max(r.get("eval_duration", 1) / 1e9, 1e-9),
            "seconds": round(time.time() - t0, 2)}


def throttled():
    """macOS reports CPU_Speed_Limit < 100 when the chip is slowing itself down from heat."""
    try:
        out = subprocess.run(["pmset", "-g", "therm"], capture_output=True, text=True).stdout
        m = re.search(r"CPU_Speed_Limit\s*=\s*(\d+)", out)
        warn = re.search(r"(thermal|performance) warning level\s*(?:set to|=)?\s*(\d+)", out, re.I)
        return (m is not None and int(m.group(1)) < 100) or (warn is not None and int(warn.group(2)) > 0)
    except Exception:
        return False


tag = args.model.replace(":", "_").replace("/", "_") + ("+system" if args.system else "") + ("_cpu" if args.cpu else "")
out_path = os.path.join(ROOT, f"eval/results/{tag}.jsonl")
os.makedirs(os.path.dirname(out_path), exist_ok=True)
done = set()
if os.path.exists(out_path):
    done = {json.loads(l)["messages"][-1]["content"] + str(json.loads(l)["messages"][0]["content"])[:200]
            for l in open(out_path, encoding="utf-8")}

chat([{"role": "user", "content": "hi"}])  # load model so first timing isn't skewed
answered = 0
with open(out_path, "a", encoding="utf-8") as f:
    for i, t in enumerate(tests, 1):
        key = t["messages"][-1]["content"] + str(t["messages"][0]["content"])[:200]
        if key in done:
            continue
        res = run_system(t) if args.system else run_plain(t)
        row = {**t, "model": args.model, "system": args.system, "cpu": args.cpu, **res}
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush()
        print(f"[{i}/{len(tests)}] {t['source']:<15} {res.get('route', ''):<9} {res['seconds']:.1f}s", flush=True)
        answered += 1
        time.sleep(args.pause)
        if answered % 15 == 0:
            print("scheduled rest 120s", flush=True)
            time.sleep(120)
        elif throttled():
            print("chip is hot -> cooling down 90s", flush=True)
            time.sleep(90)
print("saved", out_path)
