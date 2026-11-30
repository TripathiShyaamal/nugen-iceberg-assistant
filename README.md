# Apache Iceberg Docs Assistant on a Nugen domain-aligned model

A small docs assistant for data engineers running **Apache Iceberg tables on Apache Spark**
(the stack behind lakehouse platforms like IOMETE). It answers questions about Iceberg Spark
DDL, queries, writes, stored procedures, table maintenance, configuration properties and the table
format spec. Answers come from a **Qwen2.5 model aligned to the Iceberg docs with the Nugen API**,
grounded with passages pulled from the same docs.

Built as the hands-on exercise for Nugen Intelligence.

## What was built, step by step (all through the Nugen API v3)

| Step | Endpoint | Result |
|---|---|---|
| 1. Upload knowledge | `POST /api/v3/knowledge/upload` | 15 plain-text docs, 64.5k words, category `apache-iceberg`, all `READY` |
| 2. Generate benchmark | `POST /api/v3/benchmarks/create` (`n_samples=30`) | `benchmark_01m8ptyjf4w25mwk` "Apache Iceberg + Spark docs QA", 30 Q/A pairs (`benchmark/benchmark_samples.json`) |
| 3. Align (0.5B) | `POST /api/v3/alignment-projects/create` | `alignment_01m8pv0dgenmwrs8`, base `Qwen/Qwen2.5-0.5B-Instruct` → model `model_01m8pv30q38k71ds` (about 2.5 min, `READY`) |
| 4. Deploy | `POST /api/v3/models/{id}/deployment` | `model_01m8pv30q38k71ds` → `DEPLOYED` |
| 5. Align (1.5B) | `POST /api/v3/alignment-projects/create` | `alignment_01m8pv6z88gfdkzd`, base `Qwen/Qwen2.5-1.5B-Instruct` → model `model_01m8pv8vx5h6g92t` (`READY`, not deployed) |
| 6. Inference | `POST /api/v3/inference/chat/completions` with `model=model_01m8pv30q38k71ds` | used by the app below |

The alignment projects were created with the benchmark attached, so Nugen evaluates the aligned model automatically
(`evaluation_01m8pv4vtj4kxkq2` for the 0.5B model).

### Knowledge corpus (`corpus/`)
Taken from the Apache Iceberg repo (`apache/iceberg`, docs as of 30 Nov 2026, Apache License 2.0), converted to
plain text with front matter and license comments removed:

- Spark: getting started, configuration, DDL, queries, writes, procedures, structured streaming
- Table operations: maintenance, partitioning, evolution (+ schemas), branching and tagging, table configuration,
  reliability (+ performance), table migration
- `format/spec.md`: the Iceberg table spec

Nugen's developer edition needs at least 500 words per file, so the two short pages (schemas, performance)
were merged into related pages.

## The app

`iceberg_assistant.py` has no dependencies beyond `requests` and gives you a CLI plus a one-page web UI:

1. A tiny **BM25 retriever** (`app/retrieval.py`, standard library only) splits the corpus into about 550 chunks by
   heading and picks the top 4 for the question. Dotted property names such as `write.delete.granularity`
   are indexed whole and in parts.
2. The passages and a system prompt go to the **aligned model** through Nugen chat completions (`app/nugen_client.py`).
3. `--compare` runs the same prompt on the base model so you can see the two answers side by side.
4. `eval` runs the 30 Nugen-generated benchmark questions on the aligned and base models and scores token recall
   against the gold answers. It writes `results/eval_*.json`.

```
nugen-exercise/
├── iceberg_assistant.py      # CLI + web UI entry point
├── app/
│   ├── nugen_client.py       # Nugen API calls (key from env/.env, never hard-coded)
│   ├── retrieval.py          # BM25 over corpus/
│   └── assistant.py          # prompt + retrieval + model call
├── corpus/                   # the 15 docs uploaded to Nugen
├── benchmark/benchmark_samples.json
├── results/sample_outputs.md
├── config.json               # aligned + base model ids
└── .env.example              # copy to .env (git-ignored)
```

## Run it

```bash
pip install requests
cp .env.example .env          # put your NUGEN_API_KEY in .env (or export it)

python iceberg_assistant.py ask "How do I expire snapshots older than 7 days?"
python iceberg_assistant.py ask --compare "How do I roll back a table to a previous snapshot?"
python iceberg_assistant.py ask --no-context "What does the rewrite_data_files procedure do?"   # closed-book
python iceberg_assistant.py chat
python iceberg_assistant.py serve --port 8080   # open http://localhost:8080
python iceberg_assistant.py eval --limit 30
```

To use the 1.5B aligned model instead, deploy it first (`POST /api/v3/models/model_01m8pv8vx5h6g92t/deployment`),
then run `export NUGEN_MODEL_ID=model_01m8pv8vx5h6g92t`.

## Sample outputs

See [`results/sample_outputs.md`](results/sample_outputs.md). In short:

- With retrieval, the 0.5B model gives the correct procedure syntax
  (`CALL catalog.system.rollback_to_snapshot('db.sample', 1)`) and correct defaults
  (`write.delete.granularity` → `partition`).
- Closed-book, both the base model and the 0.5B aligned model still make up exact property defaults.
  A single quick alignment of a 0.5B model is not enough for that kind of detail, so the app grounds answers in retrieved passages.

## Notes and what I'd do next

- The account's $150 in credits ran out during the session: the API began returning
  `429 Quota limit reached. Available $0.0000`. That stopped the full benchmark run. Nugen's built-in evaluation
  for the 1.5B model shows `FAILED`, and the one for the 0.5B model was still `PROCESSING`.
- Next steps: deploy and compare the 1.5B model, edit the generated benchmark (some questions are about the
  document's wording rather than Iceberg itself) and re-upload it with `POST /benchmarks/upload`, try
  `/inference/reranker` with the aligned model in place of BM25, and add Spark SQL and IOMETE-specific how-to docs.
