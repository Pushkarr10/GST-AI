# ADR-001: Single PostgreSQL + pgvector Database

- **Status**: Accepted
- **Context**: The platform needs relational integrity (cases, org isolation, provenance, audit logs), vector similarity search, and full-text keyword search with low operating cost and simple local deployment.
- **Decision**: Use a single PostgreSQL 16 database with the `pgvector` extension (HNSW cosine index) and native `tsvector` + GIN full-text search. Do not deploy a separate vector database at this stage. For offline unit/integration tests without Docker, provide a transparent SQLite fallback tagged `search_backend="sqlite_fallback"`.
- **Consequences**: Strong transactional consistency between metadata, chunks, embeddings, and citations; simpler Docker Compose stack; dimension changes require an explicit Alembic migration and reindex.
