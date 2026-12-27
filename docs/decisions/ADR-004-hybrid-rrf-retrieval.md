# ADR-004: Hybrid Retrieval with Reciprocal Rank Fusion (RRF)

- **Status**: Accepted
- **Context**: Government compliance documents contain both conceptual language and exact identifiers/terms (section numbers, PIN codes, statutory terms) across English and Marathi.
- **Decision**: Combine vector similarity search and keyword full-text search using Reciprocal Rank Fusion (`RRF(d) = sum(1 / (k + rank_i(d)))`), preserving individual channel ranks and scores alongside mandatory domain/metadata filters.
- **Consequences**: Better recall than either signal alone, zero extra reranking model dependency, fully explainable scoring, and strict domain isolation.
