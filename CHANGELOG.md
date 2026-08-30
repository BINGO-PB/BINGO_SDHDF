# Changelog

All notable changes to this project are documented in this file. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Project scaffolding: `pyproject.toml`, repo governance docs, tooling
  configuration (Phase 0).
- SDHDF v4.0 structural JSON schema and Pydantic schema meta-model, loaded
  through a `SchemaRepositoryPort` / JSON adapter (Phase 1).
- `AGENTS.md`: design decisions and quality standards (module docstring
  header convention, type-annotation policy, logging conventions,
  loop-variable naming), enforced via `ruff` (`G` rule set) and a new local
  pre-commit hook (`tools/check_module_header.py`).
