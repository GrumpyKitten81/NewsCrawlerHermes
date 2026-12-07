# ADR 0001: Standalone Python Package in the Repository Root

- Status: accepted for the basic structure
- Date: 2026-12-05

## Context

The original concept recommends `local_app/` to leave an existing Azure path in the
same repository untouched. This repository contains exclusively
the concept; legacy code and cloud deployment are not present.

## Decision

`pyproject.toml` and `uv.lock` are located in the root, with installable code under
`src/newscrawler_local/`. The console command and import name follow the concept.
Python 3.12 is the initial baseline; tests for further Python versions are executed
separately in CI. SQLite, Strata, and the two operating modes remain as
planned. No web interface or container is required.

## Consequences

One installation path, one lockfile and a shared quality workflow are sufficient.
No empty Azure scope is created. A later migration of the legacy inventory
occurs in a targeted manner and without cloud dependencies in the local standard package.
The historical concept is preserved as an English translation under `docs/concept/`; its original is retained in Git history.
