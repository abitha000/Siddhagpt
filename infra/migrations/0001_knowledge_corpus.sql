-- SiddhaGPT knowledge corpus foundation
-- Apply only to a PostgreSQL database owned by the project owner.
-- Embedding dimension is fixed at 3072 for this initial schema version.

CREATE SCHEMA IF NOT EXISTS extensions;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS knowledge_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('textbook','classical_text','syllabus','research_paper','manual','other')),
    language_code TEXT NOT NULL DEFAULT 'ta',
    author TEXT,
    publisher TEXT,
    edition TEXT,
    publication_year INTEGER,
    isbn TEXT,
    rights_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (rights_status IN ('public_domain','licensed','permission_granted','restricted','unknown')),
    rights_notes TEXT,
    original_filename TEXT,
    original_sha256 CHAR(64),
    storage_key TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_knowledge_sources_file_hash
    ON knowledge_sources(original_sha256) WHERE original_sha256 IS NOT NULL;

CREATE TABLE IF NOT EXISTS knowledge_source_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id UUID NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
    version_label TEXT NOT NULL DEFAULT 'original',
    file_sha256 CHAR(64) NOT NULL,
    page_count INTEGER CHECK (page_count IS NULL OR page_count >= 0),
    ingestion_status TEXT NOT NULL DEFAULT 'registered'
        CHECK (ingestion_status IN ('registered','extracting','needs_review','verified','failed','archived')),
    ingestion_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    verified_at TIMESTAMPTZ,
    UNIQUE(source_id, file_sha256)
);

CREATE TABLE IF NOT EXISTS knowledge_pages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_version_id UUID NOT NULL REFERENCES knowledge_source_versions(id) ON DELETE CASCADE,
    page_number INTEGER NOT NULL CHECK (page_number > 0),
    extracted_text TEXT,
    ocr_text TEXT,
    final_text TEXT,
    extraction_method TEXT,
    ocr_confidence NUMERIC(5,4) CHECK (ocr_confidence IS NULL OR (ocr_confidence >= 0 AND ocr_confidence <= 1)),
    review_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (review_status IN ('pending','needs_review','verified','rejected')),
    reviewed_by TEXT,
    reviewed_at TIMESTAMPTZ,
    page_metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(source_version_id, page_number)
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_version_id UUID NOT NULL REFERENCES knowledge_source_versions(id) ON DELETE CASCADE,
    page_id UUID REFERENCES knowledge_pages(id) ON DELETE SET NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    content TEXT NOT NULL,
    content_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    section_title TEXT,
    language_code TEXT NOT NULL DEFAULT 'ta',
    review_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (review_status IN ('pending','verified','rejected')),
    token_count INTEGER CHECK (token_count IS NULL OR token_count >= 0),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(source_version_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_pages_review
    ON knowledge_pages(review_status, source_version_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_source
    ON knowledge_chunks(source_version_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_page_id
    ON knowledge_chunks(page_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_tsv
    ON knowledge_chunks USING GIN(content_tsv);

-- Keep embeddings versioned so a model change never silently overwrites old vectors.
CREATE TABLE IF NOT EXISTS knowledge_embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id UUID NOT NULL REFERENCES knowledge_chunks(id) ON DELETE CASCADE,
    embedding_model TEXT NOT NULL,
    embedding_version TEXT NOT NULL,
    dimensions INTEGER NOT NULL DEFAULT 3072 CHECK (dimensions = 3072),
    embedding extensions.halfvec(3072) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(chunk_id, embedding_model, embedding_version)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_embeddings_vector
    ON knowledge_embeddings USING hnsw (embedding extensions.halfvec_cosine_ops);

CREATE TABLE IF NOT EXISTS ingestion_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_version_id UUID NOT NULL REFERENCES knowledge_source_versions(id) ON DELETE CASCADE,
    stage TEXT NOT NULL CHECK (stage IN ('register','paginate','extract','ocr','review','structure','chunk','embed')),
    status TEXT NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued','running','needs_review','completed','failed','cancelled')),
    progress_total INTEGER NOT NULL DEFAULT 0 CHECK (progress_total >= 0),
    progress_done INTEGER NOT NULL DEFAULT 0 CHECK (progress_done >= 0),
    cursor JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (progress_done <= progress_total OR progress_total = 0)
);

CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_status
    ON ingestion_jobs(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ingestion_jobs_source_version_id
    ON ingestion_jobs(source_version_id);

-- Keep the corpus private; backend access must use the owner's server-side database credentials.
ALTER TABLE knowledge_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_source_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_pages ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_embeddings ENABLE ROW LEVEL SECURITY;
ALTER TABLE ingestion_jobs ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE knowledge_sources IS 'Bibliographic record and rights metadata for each owner-provided source.';
COMMENT ON TABLE knowledge_pages IS 'Page-level extraction, OCR and human review provenance.';
COMMENT ON TABLE knowledge_chunks IS 'Retrieval passages linked to their source version and page.';
COMMENT ON TABLE knowledge_embeddings IS 'Versioned 3072-dimensional half-precision embeddings; never overwrite across model versions.';
