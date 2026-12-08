# DSA Tutor: an on-device small language model for data structures

A data structures tutor for students preparing for placements and university exams. It runs entirely on a laptop:
a fine-tuned **Qwen2.5-3B-Instruct** (1.9 GB, Q4_K_M) served by Ollama, wrapped in a small system that sends each
question to the tool best suited to it.

```
                    ┌──────────────────────────────┐
 student question ─►│ Router (tutor/core.py)       │
 + student profile  └──┬───────────┬───────────┬───┘
                       │           │           │
        study plan /   │  concept  │  pasted   │
        next step /    │  question │  coding   │
        progress       ▼           ▼  problem  ▼
              ┌──────────────┐ ┌────────────────────┐ ┌──────────────────────────┐
              │ Planner      │ │ RAG: top-3 chunks  │ │ Fine-tuned model writes  │
              │ (code, exact │ │ from course notes  │ │ approach + Python code   │
              │ from profile)│ │ + fine-tuned model │ │ → code run on the        │
              └──────────────┘ │ → answer + sources │ │ problem's examples       │
                               └────────────────────┘ │ → one auto-fix if failed │
                                                      └──────────────────────────┘
```

Each part does what it is best at:
- **Fine-tuning** teaches *how* to answer: short, tutor-style, aware of the student profile.
- **RAG** supplies *what* to answer: facts from the course notes, with the source file shown.
- **Code** handles what must be exact: study plans, and checking solutions against examples.

## Results

See [eval/RESULTS.md](eval/RESULTS.md) for the full table. Held-out test set: 90 questions never seen in training
(40 course-notes, 20 gap-topic, 30 study-plan requests), run on an M4 MacBook Air.

## Run it

```bash
# 1. load the model into Ollama (once)
ollama create dsa-tutor -f Modelfile.improved
ollama pull embeddinggemma

# 2. build the notes search index (once, ~1 minute)
python3 tutor/rag.py build

# 3. start the demo app, then open http://localhost:8000
python3 app/server.py
```

## Repository map

| Path | What it is |
|---|---|
| `extract.py` | Course slides/PDF/DOCX → `notes_chunks.jsonl` |
| `gen_personalization.py` | Synthetic student profiles → study-plan training examples |
| `merge.py` | Builds `final_train.jsonl` (LeetCode + notes + gap + personalization) and holds out test sets |
| `coverage.py` | Topic coverage report for the training mix |
| `tutor/` | The tutor: router (`core.py`), planner, RAG, code checker (`verify.py`) |
| `app/` | Demo chat app (plain Python server + one HTML page) |
| `eval/` | Benchmark: build held-out test set, run models, score, `RESULTS.md` |
| `training/` | Kaggle notebook to fine-tune Qwen2.5-7B with QLoRA, and its Modelfile |
| `Modelfile.improved` | Ollama config for the 3B model with chat history and tuned sampling |

## Training data

| Source | Examples in final mix |
|---|---|
| LeetCode problems (hints, explanations, Python solutions) | 4,500 |
| Q&A and MCQs generated from course notes (×2) | 1,818 |
| Gap-topic Q&A for thinly covered topics (×2) | 346 |
| Personalized study plans, next steps, progress reviews | 670 |
| **Total** | **7,334** |

## Limitations

- A 3B model still makes mistakes on multi-step algorithms (e.g. tracing infix-to-postfix by hand). RAG and code checks
  reduce this but do not remove it.
- The planner covers 13 topics and a fixed problem bank.
- The benchmark is small (90 questions); the "meaning match" score favors answers written in the fine-tuning style.

## Next steps

- Fine-tune Qwen2.5-7B with the provided notebook and rerun the benchmark.
- Preference tuning (DPO) on the model's own wrong answers found by the benchmark.
- Track quiz results per student and update weak topics automatically.

## Data note

Training files contain text derived from course materials and LeetCode problem statements. Check you have the right
to share them before making this repository public. Model weights (`*.gguf`) and the notes index are not committed.
