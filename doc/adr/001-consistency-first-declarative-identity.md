# ADR 001: Consistency-First Declarative Identity

## Status
Accepted

## Context
Many anti-detect browsers randomize individual fingerprint attributes (User-Agent, screen, WebGL, fonts, timezone) independently, producing impossible combinations (e.g., macOS User-Agent with `Win32` platform or `Segoe UI` font) that anti-bot heuristics trivially flag.

## Decision
Every profile is defined by a versioned, declarative `identity.yaml` / `identity.json` generated deterministically from a seed and curated OS-coherent catalogs. Before any browser launches, a 12-rule explainable validator evaluates cross-field consistency and blocks launches whenever contradictory surfaces are detected.

## Consequences
- Fingerprints are reproducible across restarts and auditable in plain text.
- Operators see exact rule IDs and human-readable reasons for every warning or block.
