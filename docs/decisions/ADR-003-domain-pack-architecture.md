# ADR-003: Two-Layer Domain Pack Architecture

- **Status**: Accepted
- **Context**: Multiple Indian MSME compliance domains (GST, tax, registrations, licensing) will share the same AI and case-management backbone.
- **Decision**: Separate reusable infrastructure (`backend/app/`, Layer A) from pluggable domain packs (`domain_packs/`, Layer B) loaded via `DomainPackRegistry` against the typed `DomainPack` protocol.
- **Consequences**: Zero hardcoded GST rules inside Layer A; future domains plug in cleanly without rewriting core infrastructure.
