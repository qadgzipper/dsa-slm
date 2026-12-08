"""Study plans, next-step advice and progress reviews computed in code (always correct).

Reuses the exact logic from gen_personalization.py, the same logic the model was
trained to imitate, by loading only its function definitions (the data generation
at the bottom of that file is not run, and the file is not modified).
"""
import os, random, re

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_src = open(os.path.join(_ROOT, "gen_personalization.py"), encoding="utf-8").read()
_src = _src.split("\ndata = [")[0]                      # stop before dataset generation
_src = re.sub(r"^os\.chdir\(.*$", "", _src, flags=re.M)  # don't change working directory
_src = re.sub(r"^random\.seed\(.*$", "", _src, flags=re.M)
G = {"__name__": "gen_personalization_defs"}
exec(compile(_src, "gen_personalization.py", "exec"), G)

TOPICS = list(G["P"])          # topics the planner knows about
LEVELS = list(G["LEVEL_DIFFS"])
GOALS = {"service": "Service-based placement", "product": "Product-based placement", "exam": "University exam"}


def _seed(profile, kind):
    """Same profile + same request -> same answer (deterministic, demo-safe)."""
    key = f"{kind}|{profile['days']}|{profile['hours']}|{profile['level']}|{profile['weak']}|{profile['strong']}"
    G["random"].seed(key)


def validate(profile):
    p = dict(profile)
    p["days"] = max(2, int(p.get("days", 14)))
    p["hours"] = min(3, max(1, int(p.get("hours", 2))))
    p["level"] = p.get("level", "intermediate") if p.get("level") in LEVELS else "intermediate"
    p["goal_type"] = p.get("goal_type", "exam") if p.get("goal_type") in GOALS else "exam"
    p["weak"] = [t for t in p.get("weak", []) if t in TOPICS][: max(1, p["days"] - 1)] or [TOPICS[0]]
    p["strong"] = [t for t in p.get("strong", []) if t in TOPICS and t not in p["weak"]]
    p["solved"] = {t: int(n) for t, n in (p.get("solved") or {}).items() if t in TOPICS}
    p.setdefault("name", "Student")
    return p


def goal_text(p):
    if p["goal_type"] == "exam":
        return "University data structures exam"
    company = p.get("company") or ""
    kind = "service" if p["goal_type"] == "service" else "product"
    return f"Placement drive at {company} ({kind}-based)" if company else f"{kind.capitalize()}-based placement drive"


def system_prompt(p):
    """The exact system prompt format the model was fine-tuned on."""
    return G["system_msg"](p["name"], goal_text(p), p["days"], p["hours"], p["level"], p["weak"], p["strong"], p["solved"])


def plan(p):
    _seed(p, "plan")
    return G["make_plan"](p["days"], p["hours"], p["weak"], p["strong"], p["goal_type"], p["level"])


def next_step(p):
    _seed(p, "next")
    weak = sorted(p["weak"], key=lambda t: p["solved"].get(t, 0))
    first = weak[0]
    probs = G["take"](first, G["LEVEL_DIFFS"][p["level"]], 3, set(), p["level"])
    n = p["solved"].get(first, 0)
    a = f"Start with {first}. You've solved {n} problem{'s' if n != 1 else ''} there, so it's your biggest gap. "
    a += f"For your {p['level']} level, try {', '.join(probs)}."
    if len(weak) > 1:
        a += f" Once {first} feels comfortable, move on to {weak[1]}."
    if p["strong"]:
        a += f" Keep one short session this week on {p['strong'][0]} so it stays fresh."
    return a


def progress(p):
    s = sorted(p["solved"].items(), key=lambda kv: kv[1])
    if len(s) < 2:
        return "Add how many problems you've solved per topic to your profile, and I'll review your balance across topics."
    tips = {"beginner": "Stick to Easy problems until you can solve them without hints.",
            "intermediate": "Aim for mostly Medium problems and write out the time complexity every time.",
            "advanced": "Add timed Hard problems and practice explaining the trade-offs between approaches."}
    if len(s) == 2:
        (a, na), (c, nc) = s
        return (f"Your counts show {a} ({na} solved) is behind {c} ({nc} solved). "
                f"For the next week I'd spend about 75% of your time on {a} and 25% revising {c}. {tips[p['level']]}")
    (a, na), (b, nb), (c, nc) = s[0], s[1], s[-1]
    return (f"Your counts show {a} ({na} solved) and {b} ({nb} solved) are the thinnest areas, while {c} ({nc} solved) is furthest along. "
            f"For the next week I'd split your time roughly 60% on {a}, 25% on {b} and 15% on revising {c}. {tips[p['level']]}")
