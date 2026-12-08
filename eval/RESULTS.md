# Benchmark results

Held-out test set: 40 course-notes questions, 20 gap-topic questions, 30 study-plan requests, plus 60 fresh
multiple-choice questions written only for evaluation (eval/fresh_mcq.py, answers spread evenly over A-D).
None of these were in the training data. All runs on an Apple M4 MacBook Air (16 GB) through Ollama, temperature 0.

| Setup | Questions | Notes MCQ | Fresh MCQ | Study plans fully correct | Meaning match (0-100) | Words / answer | Seconds / answer | Tokens / s |
|---|---|---|---|---|---|---|---|---|
| Base Qwen2.5-3B | 150 | 9/15 (60%) | 47/60 (78%) | 13/30 (43%) | 77.8 | 329 | 10.9 | 44 |
| Fine-tuned DSA model (3B) | 150 | 11/15 (73%) | 45/60 (75%) | 16/30 (53%) | 80.1 | 80 | 2.9 | 46 |
| Base Qwen2.5-3B + router/RAG/planner | 150 | 14/15 (93%) | 48/60 (80%) | 30/30 (100%) | 82.6 | 192 | 7.2 | - |
| Fine-tuned 3B + router/RAG/planner (full tutor) | 150 | 12/15 (80%) | 48/60 (80%) | 30/30 (100%) | 80.6 | 73 | 3.2 | - |
| IBM Granite 3.3 2B | 150 | 11/15 (73%) | 41/60 (68%) | 13/30 (43%) | 77.0 | 218 | 6.1 | 55 |
| IBM Granite 3.3 2B + router/RAG/planner | 150 | 11/15 (73%) | 41/60 (68%) | 30/30 (100%) | 79.8 | 171 | 6.0 | - |
| Fine-tuned 3B, CPU only (no GPU) | 15 | 3/4 (75%) | - | - | 78.2 | 57 | 2.4 | 36 |

**How each column is measured**
- *Notes MCQ* / *Fresh MCQ*: the letter the model picks, compared with the answer key.
- *Study plans fully correct*: code checks against the student profile: right number of days, weak topics covered,
  problem difficulty within the student's level, advice starts with the weakest topic, problems belong to the right topic.
- *Meaning match*: embedding similarity (embeddinggemma) between the answer and the reference answer. The references
  were written in the fine-tuning style, so this column favors the fine-tuned model; treat it as a style/content signal.
- *Seconds / answer* includes retrieval for the router/RAG setups.

**Study-plan checks passed**
- **Base Qwen2.5-3B**: difficulty ok 90%, right day count 40%, weak topics covered 100%, names two weakest 100%, starts with weakest 50%, problems match topic 0%
- **Fine-tuned DSA model (3B)**: difficulty ok 77%, right day count 80%, weak topics covered 100%, names two weakest 70%, starts with weakest 70%, problems match topic 60%
- **Base Qwen2.5-3B + router/RAG/planner**: difficulty ok 100%, right day count 100%, weak topics covered 100%, names two weakest 100%, starts with weakest 100%, problems match topic 100%
- **Fine-tuned 3B + router/RAG/planner (full tutor)**: difficulty ok 100%, right day count 100%, weak topics covered 100%, names two weakest 100%, starts with weakest 100%, problems match topic 100%
- **IBM Granite 3.3 2B**: difficulty ok 100%, right day count 40%, weak topics covered 100%, names two weakest 90%, starts with weakest 40%, problems match topic 0%
- **IBM Granite 3.3 2B + router/RAG/planner**: difficulty ok 100%, right day count 100%, weak topics covered 100%, names two weakest 100%, starts with weakest 100%, problems match topic 100%
