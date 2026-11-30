# Sample outputs (captured 30 Nov 2026, ~23:50–23:55 IST)

All answers below were produced by `iceberg_assistant.py` against the Nugen API.
"aligned" = `model_01m8pv30q38k71ds` (Qwen2.5-0.5B-Instruct aligned on the Iceberg corpus);
"base" = `Qwen/Qwen2.5-0.5B-Instruct`.

## 1. Rollback with retrieval: `ask --compare "How do I roll back an Iceberg table to a previous snapshot in Spark SQL?"`

**aligned (model_01m8pv30q38k71ds)**

To roll back an Iceberg table to a previous snapshot in Spark SQL, you can use the `rollback_to_snapshot` procedure. The syntax is as follows:

```sql
CALL catalog_name.system.rollback_to_snapshot('table_name', snapshot_id);
```

Replace `'table_name'` with the name of the Iceberg table and `'snapshot_id'` with the ID of the snapshot you want to roll back to. For example, to roll back the table `db.sample` to snapshot ID `1`, you would use:

```sql
CALL catalog_name.system.rollback_to_snapshot('db.sample', 1);
```

This procedure invalidates all cached Spark plans that reference the affected table, so it is important to run it only after you are confident that the table is no longer needed.

sources: iceberg-spark-procedures

**base (Qwen/Qwen2.5-0.5B-Instruct)**

To roll back an Iceberg table to a previous snapshot in Spark SQL, you can use the `rollback_to_snapshot` procedure. Here's how you can do it:

```sql
CALL catalog_name.system.rollback_to_snapshot('db.sample', 1);
```

This command will rollback the table `db.sample` to the snapshot ID `1`.

## 2. Property default with retrieval (base model, before the aligned model existed)

Q: "What is the default value of write.delete.granularity?"
A: "The default value of write.delete.granularity in Apache Iceberg is partition."  (correct; sources: iceberg-configuration, iceberg-spark-configuration, iceberg-spec)

Same question to the raw base model with no system prompt and no retrieval:
"... the default value of the `write.delete.granularity` property is `DELETE_GRANULARITY_UNSPECIFIED` ..." (hallucinated)

## 3. Closed-book (`--no-context`), aligned vs base

Q: "What is the default value of write.delete.granularity?"
- aligned: "... is `delete.glue`." (wrong)
- base: "... is `delete.glue`." (wrong)

Takeaway: at 0.5B parameters, the one quick alignment run did not teach exact
property defaults closed-book. Retrieval grounding over the same corpus is what makes
answers precise, which is why the app combines both.

## 4. Compaction with retrieval

Q: "How do I compact small data files in an Iceberg table from Spark SQL?"
A (base 0.5B with retrieval): suggested `rewriteDataFiles` with a Java `SparkActions` example
and `target-file-size-bytes`. That is a correct action, but the user asked for Spark SQL
(`CALL catalog.system.rewrite_data_files(...)`), a known weak spot for small models.
