---
license: apache-2.0
base_model: Qwen/Qwen2.5-3B-Instruct
tags: [gguf, dsa, education, dpo, lora, ollama]
---
# DSA Tutor (Qwen2.5-3B, fine-tuned + DPO), GGUF Q4_K_M

A small language model for data structures and algorithms tutoring.

- **Base:** Qwen2.5-3B-Instruct
- **Step 1, fine-tuning (LoRA):** 7,334 examples (course-notes Q&A, study plans, explained LeetCode solutions)
- **Step 2, DPO:** 289 preference pairs built automatically from the model's own mistakes (code run on the problem's examples; MCQ answer keys)
- **Step 3, quantization:** 4-bit GGUF (Q4_K_M), 1.9 GB

On 100 held-out LeetCode-style problems, first-try pass rate: 37/100 before DPO, 39/100 after.

Used by the DSA Tutor app (router + planner + course-notes RAG + code check).

```
ollama create dsa-tutor-dpo -f Modelfile.dpo
```
