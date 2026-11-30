"""Iceberg Docs Assistant: grounded answers from a Nugen domain-aligned model."""
from .nugen_client import chat, config
from .retrieval import BM25

SYSTEM = ("You are an Apache Iceberg expert helping data engineers who run Iceberg tables on Apache Spark "
          "(for example on a lakehouse platform such as IOMETE). Answer concisely and precisely. "
          "Prefer exact property names, defaults, SQL and procedure syntax from the documentation. "
          "If the context does not contain the answer, say so instead of guessing.")

_index = None


def index():
    global _index
    if _index is None:
        _index = BM25()
    return _index


def answer(question, model=None, use_context=True, k=4, max_tokens=400):
    cfg = config()
    model = model or cfg["aligned_model"]
    hits = index().search(question, k=k) if use_context else []
    if hits:
        ctx = "\n\n".join(f"[{i+1}] ({h['source']}) {h['text']}" for i, h in enumerate(hits))
        user = f"Documentation excerpts:\n{ctx}\n\nQuestion: {question}"
    else:
        user = question
    text, usage = chat(model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                       max_tokens=max_tokens)
    return {"model": model, "answer": text.strip(), "sources": [h["source"] for h in hits], "usage": usage}
