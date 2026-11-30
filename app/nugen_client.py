"""Minimal Nugen API client (chat completions + rerank). Reads the key from env or .env."""
import json, os, pathlib, requests

BASE_URL = os.environ.get("NUGEN_BASE_URL", "https://api.nugen.in/api/v3")
ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_dotenv():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def config():
    _load_dotenv()
    cfg = json.loads((ROOT / "config.json").read_text())
    cfg["aligned_model"] = os.environ.get("NUGEN_MODEL_ID", cfg.get("aligned_model"))
    return cfg


def _headers():
    _load_dotenv()
    key = os.environ.get("NUGEN_API_KEY")
    if not key:
        raise SystemExit("Set NUGEN_API_KEY in your environment or in .env (see .env.example).")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json", "accept": "application/json"}


def chat(model, messages, max_tokens=400, temperature=0.1, timeout=120):
    r = requests.post(f"{BASE_URL}/inference/chat/completions", headers=_headers(), timeout=timeout,
                      json={"model": model, "messages": messages, "max_tokens": max_tokens,
                            "temperature": temperature, "stream": False})
    if r.status_code != 200:
        raise RuntimeError(f"Nugen API {r.status_code}: {r.text[:300]}")
    d = r.json()
    return d["choices"][0]["message"]["content"], d.get("usage", {})


def rerank(model, query, documents, timeout=60):
    r = requests.post(f"{BASE_URL}/inference/reranker", headers=_headers(), timeout=timeout,
                      json={"model": model, "query": query, "documents": documents})
    r.raise_for_status()
    return r.json()["results"]
