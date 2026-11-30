#!/usr/bin/env python3
"""CLI + tiny web UI for the Iceberg Docs Assistant (Nugen aligned model).

  python iceberg_assistant.py ask "How do I expire old snapshots?"
  python iceberg_assistant.py ask --compare "What is write.delete.granularity's default?"
  python iceberg_assistant.py chat                 # interactive
  python iceberg_assistant.py serve --port 8080    # web UI at http://localhost:8080
  python iceberg_assistant.py eval                 # aligned vs base on the Nugen benchmark
"""
import argparse, html, json, pathlib, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from app.assistant import answer
from app.nugen_client import config

ROOT = pathlib.Path(__file__).resolve().parent


def show(r, label):
    print(f"\n=== {label} ({r['model']}) ===\n{r['answer']}")
    if r["sources"]:
        print(f"\nsources: {', '.join(dict.fromkeys(r['sources']))}")


def cmd_ask(a):
    cfg = config()
    show(answer(a.question, use_context=not a.no_context), "aligned")
    if a.compare:
        show(answer(a.question, model=cfg["base_model"], use_context=not a.no_context), "base")


def cmd_chat(a):
    print("Iceberg Docs Assistant. Ctrl-D to quit.")
    for line in sys.stdin if not sys.stdin.isatty() else iter(lambda: input("\n> "), None):
        if line.strip():
            show(answer(line.strip()), "aligned")


def _recall(pred, gold):
    g = set(re.findall(r"[a-z0-9_.]+", gold.lower()))
    return len(g & set(re.findall(r"[a-z0-9_.]+", pred.lower()))) / max(len(g), 1)


def cmd_eval(a):
    cfg = config()
    samples = json.loads((ROOT / "benchmark" / "benchmark_samples.json").read_text())[: a.limit]
    rows, out = [], ROOT / "results"
    out.mkdir(exist_ok=True)
    for s in samples:
        row = {"q": s["instruction"], "gold": s["response"]}
        try:
            for name, model in (("aligned", cfg["aligned_model"]), ("base", cfg["base_model"])):
                r = answer(s["instruction"], model=model, use_context=not a.no_context, max_tokens=200)
                row[name] = r["answer"]
                row[name + "_recall"] = round(_recall(r["answer"], s["response"]), 3)
        except RuntimeError as e:  # e.g. quota exhausted: keep what we have
            print(f"stopping early: {e}")
            break
        rows.append(row)
        print(f"{len(rows):2d}. aligned={row['aligned_recall']:.2f} base={row['base_recall']:.2f}  {s['instruction'][:70]}")
    if not rows:
        return
    mean = lambda k: sum(r[k] for r in rows) / len(rows)
    tag = "closed-book" if a.no_context else "with-retrieval"
    summary = {"mode": tag, "n": len(rows), "aligned_gold_token_recall": round(mean("aligned_recall"), 3),
               "base_gold_token_recall": round(mean("base_recall"), 3)}
    (out / f"eval_{tag}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    print(json.dumps(summary, indent=2))


PAGE = """<!doctype html><meta charset=utf-8><title>Iceberg Docs Assistant</title>
<style>body{font:15px system-ui;max-width:860px;margin:2rem auto;padding:0 1rem;color:#222}
textarea{width:100%;height:4.5rem;font:inherit}pre{white-space:pre-wrap;background:#f5f6f8;padding:1rem;border-radius:8px}
small{color:#666}.cols{display:grid;grid-template-columns:1fr 1fr;gap:1rem}</style>
<h1>Apache Iceberg Docs Assistant</h1><small>Answers from a Nugen domain-aligned Qwen2.5-0.5B model, grounded on Iceberg docs</small>
<form method=post><textarea name=q placeholder="e.g. How do I compact small files in an Iceberg table from Spark?">{q}</textarea>
<label><input type=checkbox name=compare {chk}> compare with base model</label> <button>Ask</button></form>{body}"""


class H(BaseHTTPRequestHandler):
    def _send(self, q="", body="", chk=""):
        b = PAGE.replace("{q}", html.escape(q)).replace("{body}", body).replace("{chk}", chk).encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send()

    def do_POST(self):
        f = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
        q = f.get("q", [""])[0].strip()
        if not q:
            return self._send()
        blk = lambda r, t: (f"<div><h3>{t}</h3><pre>{html.escape(r['answer'])}</pre>"
                            f"<small>{html.escape(r['model'])} · sources: {html.escape(', '.join(dict.fromkeys(r['sources'])))}</small></div>")
        try:
            body = blk(answer(q), "Aligned model")
            if "compare" in f:
                body = f"<div class=cols>{body}{blk(answer(q, model=config()['base_model']), 'Base model')}</div>"
        except Exception as e:  # show API errors in the page
            body = f"<pre>Error: {html.escape(str(e))}</pre>"
        self._send(q, body, "checked" if "compare" in f else "")


def cmd_serve(a):
    print(f"Serving on http://localhost:{a.port}")
    HTTPServer(("0.0.0.0", a.port), H).serve_forever()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("ask"); s.add_argument("question"); s.add_argument("--compare", action="store_true")
    s.add_argument("--no-context", action="store_true", help="skip retrieval (closed-book)"); s.set_defaults(f=cmd_ask)
    sp.add_parser("chat").set_defaults(f=cmd_chat)
    s = sp.add_parser("serve"); s.add_argument("--port", type=int, default=8080); s.set_defaults(f=cmd_serve)
    s = sp.add_parser("eval"); s.add_argument("--limit", type=int, default=30)
    s.add_argument("--no-context", action="store_true"); s.set_defaults(f=cmd_eval)
    a = p.parse_args(); a.f(a)
