"""RAG over the course notes: find the note chunks most relevant to a question.

Build the index once:  python tutor/rag.py build
Search:                python tutor/rag.py "what is a skew heap"
"""
import json, os, sys, urllib.request
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUNKS = os.path.join(ROOT, "notes_chunks.jsonl")
INDEX = os.path.join(ROOT, "tutor", "index.npy")
EMBED_MODEL = "embeddinggemma"
OLLAMA = "http://localhost:11434"


def embed(texts):
    body = json.dumps({"model": EMBED_MODEL, "input": texts}).encode()
    req = urllib.request.Request(f"{OLLAMA}/api/embed", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        v = np.array(json.load(r)["embeddings"], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def load_chunks():
    return [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]


def build(batch=32):
    chunks = load_chunks()
    vecs = []
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        vecs.append(embed([f"title: {c['source']} | text: {c['text']}" for c in part]))
        print(f"embedded {min(i + batch, len(chunks))}/{len(chunks)}")
    np.save(INDEX, np.vstack(vecs))
    print("saved", INDEX)


class Retriever:
    def __init__(self):
        if not os.path.exists(INDEX):
            raise SystemExit("No index yet. Run: python tutor/rag.py build")
        self.chunks = load_chunks()
        self.vecs = np.load(INDEX)

    def search(self, question, k=3, min_score=0.35):
        q = embed([f"task: search result | query: {question}"])[0]
        scores = self.vecs @ q
        top = np.argsort(-scores)[:k]
        return [{**self.chunks[i], "score": float(scores[i])} for i in top if scores[i] >= min_score]


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    else:
        for h in Retriever().search(" ".join(sys.argv[1:])):
            print(f"\n[{h['score']:.2f}] {h['source']}\n{h['text'][:300]}")
