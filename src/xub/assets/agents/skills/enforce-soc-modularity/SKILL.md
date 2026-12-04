---
name: enforce-soc-modularity
description: Enforces separation of concerns, modular boundaries, package staging rules, and TOGAF Architecture Continuum layering when creating, editing, or refactoring code. Use when building new features, reviewing architecture, or splitting tangled files into clean modules.
---

# Separation of Concerns, Modularization & TOGAF Continuum Skill

## Core Mandate

Keep distinct responsibilities isolated, package related logic behind explicit module interfaces, and align all architectural layers with the **TOGAF Architecture Continuum**. Never mix I/O, business rules, and presentation in the same function or module, and never let high-level organization-specific code absorb un-staged lower-level primitives without explicit backlog tracking.

## Architectural Rules

### 1. TOGAF Architecture Continuum Layering

Classify and organize all system layers along the continuum from **generic to specific**, **logical to physical**, and **horizontal to vertical**. Dependencies may only flow downward from specific layers toward more generic layers—never upward.

Represent layers strictly using these four levels (from lowest/most generic to highest/most specific):

1. **Foundation Architectures:** Generic baseline frameworks, technical standards, protocols, and core computing capabilities (e.g., logging primitives, serialization standards, base error types, runtime utilities) supporting broad system needs.
2. **Common Systems Architectures:** Reusable patterns and cross-cutting domains (e.g., authentication/security, networking, observability, job scheduling, messaging) that combine foundation services to solve shared multi-domain problems.
3. **Industry Architectures:** Sector-specific domain models, regulatory standards, protocols, and canonical data structures tailored to a specific industry vertical (e.g., healthcare, retail, fintech, telecommunications).
4. **Organization-Specific Architectures:** Custom business rules, workflows, integrations, and deployment configurations shaped around a single organization's exact processes and capabilities.

### 2. Separate Concerns by Responsibility (Within Each Layer)

Within any TOGAF continuum layer, keep execution concerns isolated:

- **Domain / Business Logic:** Pure rules, calculations, and state transitions. Zero dependencies on databases, HTTP clients, UI frameworks, or environment variables.
- **Data Access / Persistence:** Queries, serialization, and external storage adapters. No business validation or formatting logic.
- **Transport / Interface (API, CLI, UI):** Request parsing, input validation, response formatting, and error mapping. Delegates immediately to domain or application services.
- **Orchestration / Use Cases:** Coordinates calls between domain logic and persistence adapters without embedding raw SQL, HTTP calls, or low-level domain math.

### 3. Package Management & Temporary Staging

When working inside a high-level project (such as an **Industry** or **Organization-Specific** repository) and a required lower-level capability (belonging to **Foundation** or **Common Systems**) does not yet exist in its upstream package:

- **Temporary Staging Namespaces:** Do not bury lower-level utilities inside organization- or industry-specific modules. Create temporary modules inside the `lld` namespace (low-level design/architecture) -for example, `lld/foundation/<capability>/` or `lld/common_systems/<capability>/`- to house the lower-level functionality cleanly.
- **Strict Isolation:** Treat `lld` modules as standalone packages—they must not import anything from the surrounding Industry or Organization-Specific layers so they remain immediately extractable.
- **Mandatory Backlog Tracking:** For every temporary module or function placed in `lld`, you must immediately record a backlog task (in the project's issue tracker, `TODO.md`, or `BACKLOG.md`) specifying:
  1. The exact module/symbol path in `lld`.
  2. The target upstream package and TOGAF layer (`Foundation` or `Common Systems`) where it belongs.
  3. The criteria/steps required to migrate it out of the high-level repository.

### 4. Enforce Modular Boundaries

- **Explicit Public API:** Every module or package must expose a minimal, intentional interface (e.g., via `__all__` in Python or barrel `index.ts` exports in TypeScript). Keep helper functions and internal state private.
- **High Cohesion, Low Coupling:** Group files by cohesive capability within their TOGAF layer rather than dumping unrelated helpers into generic `utils/` or `helpers/` catch-alls.
- **No Cross-Module Internals:** Never import private symbols (`_helper`) or reach into another module's internal data structures.

### 5. Guard Against Over-Fragmentation

- Do not create single-function files or wrapper layers that only pass arguments through unchanged.
- Split a module only when it mixes distinct reasons to change, crosses TOGAF continuum levels, exceeds ~250–300 lines with multiple sub-responsibilities, or creates circular imports.

## Workflow Before Writing or Refactoring Code

1. **Classify TOGAF Level:** Map every component to `Foundation`, `Common Systems`, `Industry`, or `Organization-Specific`, verifying progression from generic/logical/horizontal to specific/physical/vertical.
2. **Check Package Ownership:** Identify any lower-level functionality being authored inside a high-level project. Stage it under `lld` and log the migration task in the backlog.
3. **Identify Execution Concerns:** Separate pure domain rules from persistence, transport, and orchestration within each module.
4. **Verify Dependency Direction:** Confirm that imports flow strictly from higher TOGAF layers to lower ones, and from outer I/O layers inward to pure domain logic.
5. **Implement & Verify:** Write the modules cleanly, ensuring unit tests for domain logic and `lld` modules require no mocks for databases, network calls, or organization-specific code.

## Anti-Patterns to Reject

- Placing reusable security, networking, or core framework helpers inside `organization` or `industry` folders instead of staging them in `lld`.
- Adding code to `lld` without creating a corresponding backlog task for upstream package migration.
- Allowing a  `Foundation` or `Common Systems` module to import types or config from `Industry` or `Organization-Specific` layers.
- Passing raw HTTP request objects or ORM models directly into core business calculations.
