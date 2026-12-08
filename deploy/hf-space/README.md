---
title: DSA Tutor
emoji: 🌳
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
short_description: DSA tutor on a fine-tuned small language model (Qwen2.5-3B + DPO)
---

# DSA Tutor

A data structures and algorithms tutor built on a fine-tuned small language model
(Qwen2.5-3B, LoRA fine-tuning, then DPO), served with Ollama.

- **Tutor chat**: a router sends plan questions to a planner, concept questions to course-notes search (RAG), and coding problems to the model plus a code check.
- **Study planner**: an exact day-by-day plan from your profile.
- **Code lab**: solutions are run on the problem's own examples (in a sandbox) and auto-fixed once if they fail.
- **Notes search**: semantic search over the course notes.

Runs on the free CPU tier, so answers are slower than on a laptop GPU. Accounts and chats reset when the Space restarts.
