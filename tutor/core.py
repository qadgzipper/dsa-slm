"""The tutor: a router that sends each question to the right tool.

  plan / next step / progress  -> planner.py (code, always correct)
  pasted coding problem        -> fine-tuned model (trained on step-by-step problem explanations)
  concept question             -> RAG over course notes + fine-tuned model, with sources
"""
import json, re, urllib.request

from . import planner
from .rag import Retriever
from . import verify

OLLAMA = "http://localhost:11434"
import os as _os
# Hosting knobs (defaults = laptop behaviour used in the benchmark). A CPU-only server sets smaller values
# so the model has less text to read before it starts answering.
NUM_CTX = int(_os.environ.get("TUTOR_NUM_CTX", 4096))
NOTE_CHARS = int(_os.environ.get("TUTOR_NOTE_CHARS", 1400))
HISTORY_MSGS = int(_os.environ.get("TUTOR_HISTORY", 4))
NUM_PREDICT = int(_os.environ.get("TUTOR_NUM_PREDICT", 900))
MODEL = "dsa-tutor-dpo"   # DPO-tuned fine-tune (37 -> 39/100 on held-out coding problems)
BASE_SYSTEM = "You are a data structures tutor for placements and exams."

PLAN_RE = re.compile(r"\b(study plan|plan my|plan for|schedule|day[- ]by[- ]day|timetable|remaining time|time i have|days (i have )?left|"
                     r"prepare|preparation|revision plan|plan my revision|what should i study each day)\b", re.I)
NEXT_RE = re.compile(r"\b(what should i (practi[cs]e|study|do|work on|focus on)|practi[cs]e next|next step|focus on (now|next)|"
                     r"free (evening|day|hour)|what to (study|practi[cs]e)|where should i put|suggest what)\b", re.I)
PROG_RE = re.compile(r"\b(progress|how am i doing|am i balanced|lagging|feedback on my|weak(est)? area|review my)\b", re.I)
DAILY_RE = re.compile(r"\b(each day|every day|per day|daily|day[- ]by[- ]day|schedule|timetable)\b", re.I)
EXPLAIN_PREFIX = "Explain the approach to this problem and give a Python solution with complexity analysis:\n\n"
HINT_PREFIX = "Give me a hint for this problem without giving away the full solution:\n\n"
PROBLEM_RE = re.compile(r"(\*\*example|example 1|input:|output:|constraints:|given an? (array|string|integer|list|binary tree|linked list|graph))", re.I)


def route(question, profile=None):
    q = question.strip()
    if profile:
        if PROG_RE.search(q):
            return "progress"
        if DAILY_RE.search(q):
            return "plan"
        if NEXT_RE.search(q):
            return "next"
        if PLAN_RE.search(q):
            return "plan"
    if PROBLEM_RE.search(q) and len(q) > 120:
        return "problem"
    return "concept"


def chat(messages, model=MODEL, stream=False, options=None):
    opts = {"temperature": 0.2, "num_ctx": NUM_CTX, "num_predict": NUM_PREDICT, **(options or {})}
    body = json.dumps({"model": model, "messages": messages, "stream": stream, "options": opts}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/chat", body, {"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=900)
    if not stream:
        with r:
            return json.load(r)["message"]["content"]

    def gen():
        with r:
            for line in r:
                if line.strip():
                    d = json.loads(line)
                    if d.get("message", {}).get("content"):
                        yield d["message"]["content"]
    return gen()


_retriever = None
def retriever():
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever


def rag_messages(question, hits, system=BASE_SYSTEM):
    notes = "\n\n".join(f"[{i}] ({h['source']})\n{h['text'][:NOTE_CHARS]}" for i, h in enumerate(hits, 1))
    user = (f"Course notes:\n{notes}\n\n"
            f"Using the course notes above where they help, answer the student's question clearly and concisely. "
            f"If the notes don't cover it, answer from your own knowledge.\n\nQuestion: {question}")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def answer(question, profile=None, history=None, stream=False, use_rag=True, model=MODEL, options=None):
    """Returns dict(route, text or stream, sources)."""
    p = planner.validate(profile) if profile else None
    r = route(question, p)
    if r == "plan":
        return {"route": r, "text": planner.plan(p), "sources": ["Planner (computed from your profile)"]}
    if r == "next":
        return {"route": r, "text": planner.next_step(p), "sources": ["Planner (computed from your profile)"]}
    if r == "progress":
        return {"route": r, "text": planner.progress(p), "sources": ["Planner (computed from your profile)"]}

    system = planner.system_prompt(p) if p else BASE_SYSTEM
    hist = [m for m in (history or []) if m.get("role") in ("user", "assistant")][-HISTORY_MSGS:] if HISTORY_MSGS else []
    if r == "concept" and use_rag:
        hits = retriever().search(question)
        msgs = rag_messages(question, hits, system) if hits else [{"role": "system", "content": system}, {"role": "user", "content": question}]
        sources = sorted({h["source"] for h in hits})
    elif r == "problem":
        prompt = problem_prompt(question)
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        sources = []
    else:
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": question}]
        sources = []
    msgs = msgs[:1] + hist + msgs[1:]
    out = chat(msgs, model=model, stream=stream, options=options)
    res = {"route": r, ("stream" if stream else "text"): out, "sources": sources}
    if r == "problem":
        res["prompt"], res["system"] = prompt, system
    return res


def problem_prompt(question):
    q = question.strip()
    if q.startswith(("Explain the approach", "Give me a hint")):
        return q
    wants_hint = re.search(r"\b(hint|clue|nudge|don'?t (give|tell))\b", q[:200], re.I)
    return (HINT_PREFIX if wants_hint else EXPLAIN_PREFIX) + q


def check_and_fix(prompt, answer_text, system=BASE_SYSTEM, model=MODEL, options=None):
    """Run the model's code on the problem's examples; if it fails, give the model one chance to fix it."""
    if prompt.startswith(HINT_PREFIX):
        return None
    report = verify.check(prompt, answer_text)
    if not report or report["passed"] == report["total"]:
        return {"report": report}
    fixed = chat([{"role": "system", "content": system},
                  {"role": "user", "content": verify.fix_prompt(prompt, answer_text, report)}], model=model, options=options)
    fixed_report = verify.check(prompt, fixed)
    return {"report": report, "fixed_text": fixed, "fixed_report": fixed_report}
