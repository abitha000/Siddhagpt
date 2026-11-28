# Knowledge corpus data model

This schema is designed for a database owned and administered by the SiddhaGPT project owner. It does not provision a hosted database.

## Tables

- `knowledge_sources`: bibliographic identity, language, edition, publisher and rights status.
- `knowledge_source_versions`: immutable file/version identity and ingestion state.
- `knowledge_pages`: page-level extracted/OCR/final text and human review status.
- `knowledge_chunks`: retrieval passages linked back to source version and page.
- `knowledge_embeddings`: versioned 3072-dimensional half-precision vectors; changing models creates a new embedding version.
- `ingestion_jobs`: resumable pipeline stage, progress cursor and error state.

## Data integrity rules

1. Never ingest a source without recording its rights status. Unknown or restricted sources are not eligible for public retrieval.
2. Every answer citation must resolve to a source version and page number.
3. OCR output is not considered verified until human review marks the page verified.
4. Only chunks from verified pages and eligible source rights can be used in public retrieval.
5. Do not overwrite old embeddings when changing models; create a new embedding version.
6. Preserve the original file hash so duplicate uploads can be detected.
7. Keep original files in owner-controlled storage; the database stores a storage key, not a hidden external file copy.

## Apply migration

Run the SQL migration against a PostgreSQL 16+ database with pgvector support that the owner controls:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f infra/migrations/0001_knowledge_corpus.sql
```

The migration enables PostgreSQL extensions `vector` and `pgcrypto`. The owner should back up the database before applying migrations to an existing environment.

## Embedding compatibility

Migration 0001 uses `HALFVEC(3072)` to match the initial Gemini embedding evaluation direction. If a different embedding model or dimension is selected, create a new migration and preserve model/version metadata; do not silently alter existing vectors.
