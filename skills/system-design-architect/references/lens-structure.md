# Lens: Structure and Maintainability (`ST-*`)

**Question:** Can engineers modify, test, and reason about this system safely without causing unintended regressions?

## Method
1. Inspect the largest and highest fan-in modules in the codebase.
2. Trace where domain/business rules live relative to HTTP handlers, SQL queries, and framework glue.

## What to Look For
- **God modules / shotgun surgery:** One module handling unrelated concerns, or one business rule duplicated across multiple files so they drift.
- **Tangled domain & infra:** Core business logic embedded directly inside HTTP controllers, CLI parsers, or ORM callbacks so it cannot be unit-tested without live DB/network.
- **Circular or leaky boundaries:** Modules importing each other's private state, shared mutable module globals, or shallow wrappers forcing callers to invoke methods in hidden order.
- **Config sprawl:** Same env var or magic constant parsed inconsistently across many files without central schema validation.
- **Unnecessary indirection:** Abstraction layers that forward calls without adding boundary isolation or test seams.

## Rules
- Only report structural issues that demonstrably hinder change, testing, or debugging. Never report stylistic or formatting preferences.
- Recommend the smallest high-leverage refactor (extract pure domain function, introduce one seam/interface), never a full rewrite.
