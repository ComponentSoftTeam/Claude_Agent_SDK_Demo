<!--
SYNC IMPACT REPORT
==================
Version change: 1.2.1 → 1.3.0
Bump rationale: MINOR — added Layer 3 (E2E GUI tests) to Principle II (Testing
                Standards). New mandatory requirement: features with a web UI
                MUST include automated E2E tests that start the app in the
                background and use Playwright MCP tools for browser interaction.

Modified principles:
  - II. Testing Standards — expanded from two-layer to three-layer testing
    strategy; added Layer 3 (E2E GUI tests via Playwright).

Added sections: none (new rules added within existing Principle II).
Removed sections: none.

Templates requiring updates:
  ✅ .specify/templates/plan-template.md — no structural changes needed; the
     Constitution Check section already references Principles I–V. The Test
     Plan section already supports arbitrary test layers.
  ✅ .specify/templates/spec-template.md — no changes needed; success criteria
     alignment with Principles III & IV unchanged.
  ✅ .specify/templates/tasks-template.md — no changes needed; the Polish
     phase already includes validation tasks where E2E tests naturally fit.

Follow-up TODOs: none. All placeholders resolved.
-->

# Customer Deep Research Agent Constitution

## Mandatory Prerequisites for Coding Agents

**BEFORE performing any work on this project, a coding agent MUST:**

1. Read `.specify/memory/app-features.md` — the authoritative reference for what
   this application does, its features, agent architecture, data sources, domain
   glossary, and project structure.
2. Read this file (`.specify/memory/constitution.md`) — the governance principles
   that dictate HOW all work must be done.

Both files together form the complete context required to make correct decisions.
Proceeding without reading `app-features.md` is a compliance violation.

---

## Core Principles

### I. Code Quality Standards

Every line of code merged into the main branch MUST pass all automated quality
gates. Quality is non-negotiable and is enforced at commit time and merge time.

**Rules (all MUST be satisfied before any commit):**

- `ruff check .` MUST pass with zero errors.
- `black --check .` MUST pass (formatting is not negotiable).
- No Pydantic validation errors on the critical execution path.
- No unresolved `TODO` or `FIXME` in changed files at merge time.
- Every module with business logic MUST have a corresponding unit test file.

**Rationale:** Consistent formatting and static analysis prevent entire
categories of bugs and make the codebase reviewable by any team member at any
time without context-switching overhead.

### II. Testing Standards

Testing is a first-class activity, not an afterthought. The project follows a
mandatory three-layer testing strategy derived from Spec-Driven Development and
Red-Green-Refactor.

**Rules:**

- **TDD is mandatory**: tests MUST be written and confirmed failing before any
  implementation code is written (Red phase).
- **Layer 1 — Unit tests** (`tests/unit/`): MUST cover all pure functions,
  Pydantic models, and prompt-building utilities; no LLM calls permitted.
- **Layer 2 — Integration tests** (`tests/integration/`): MUST cover all agent
  flows end-to-end; MUST use `@pytest.mark.llm` and `@pytest.mark.asyncio`.
- **Layer 3 — E2E GUI tests** (Playwright): For any feature that includes a
  web UI, automated E2E tests MUST be performed by starting the application
  in the background (e.g., `uv run chainlit run src/app.py &`) and driving
  the browser via Playwright MCP tools (`browser_navigate`,
  `browser_snapshot`, `browser_type`, `browser_click`, `browser_wait_for`,
  `browser_take_screenshot`). Manual browser testing is NOT a substitute.
  E2E tests MUST verify: (a) the page loads, (b) user input is accepted,
  (c) expected UI elements appear (tool steps, streamed text, error messages),
  and (d) the final rendered output matches the feature's acceptance criteria.
- LLM-as-judge (`claude_judge_client`) MUST be used when output quality cannot
  be asserted deterministically.
- All unit tests MUST pass before any PR is opened.
- All integration tests for a feature MUST pass before that feature is merged.
- E2E GUI tests MUST pass before a UI feature is considered complete.
- Test file names MUST follow `test_NNN_feature_name.py` convention and map
  one-to-one with their spec.

**Rationale:** Three layers balance speed (unit), correctness (integration),
and real-user fidelity (E2E GUI). Automated Playwright tests catch rendering,
streaming, and interaction bugs that unit and integration tests cannot detect.
Enforcing TDD ensures specs drive implementation, not the reverse.

### III. User Experience Consistency

Every agent interaction presented to the end user MUST follow a consistent
structure, vocabulary, and error-communication pattern across all subagents
and features.

**Rules:**

- All agent output MUST be structured (Pydantic model or defined JSON schema);
  unstructured string blobs MUST NOT be returned as final results.
- Error messages MUST be human-readable, include the originating subagent name,
  and suggest a remediation step where possible.
- Prompt templates MUST live in `src/prompts/` as plain text or Jinja2 files;
  inline f-string prompts longer than three lines are PROHIBITED.
- New user-facing response fields MUST be documented in the relevant spec before
  the implementing PR is opened.
- Terminology MUST be consistent across prompts, specs, and user-facing output —
  maintain a glossary entry in `app-features.md` for any domain term.

**Rationale:** Consistency reduces cognitive load for users interpreting agent
output and makes the system auditable and trustworthy.

### IV. Performance Requirements

Agent runs MUST meet defined latency and cost targets so that the system is
usable in interactive and batch contexts without unpredictable degradation.

**Rules:**

- The lead agent MUST NOT make serial subagent calls where parallel execution is
  possible; independent subtasks MUST be launched concurrently via the `Task`
  tool.
- Each subagent MUST be assigned the least-capable model sufficient for its task
  (Haiku for retrieval/formatting, Sonnet for analysis, Opus for synthesis).
- Performance goals and constraints MUST be documented in the Technical Context
  of every `plan.md` (fields: Performance Goals, Constraints).
- Integration tests that include latency assertions MUST be marked
  `@pytest.mark.performance` and tracked separately from functional tests.
- No subagent prompt MUST exceed 8 000 tokens of static context (system prompt +
  few-shot examples combined); dynamic context is excluded from this limit.

**Rationale:** Parallel execution and right-sizing models are the primary levers
for controlling cost and latency in multi-agent systems. Making these explicit
prevents gradual performance regression.

### V. Simplicity & Safety

The system MUST remain as simple as its requirements allow. Every deviation from
simplicity MUST be explicitly justified.

**Rules:**

- Every subagent MUST declare an explicit, minimal allowlist of tools; wildcard
  tool grants are PROHIBITED.
- Write-capable tools (e.g., `Write`, `Bash` with side effects) MUST only be
  granted to subagents whose spec explicitly designates them as write agents.
- `bypassPermissions` MUST NOT be used.
- Hooks (`PreToolUse`, `PostToolUse`) MUST NOT be added unless an approved spec
  section explicitly requires them.
- The Agent Factory Pattern MUST be used when an `AgentDefinition` varies by
  runtime configuration; ad-hoc conditional logic inside prompts is PROHIBITED.
- Complexity violations MUST be documented in the plan's Complexity Tracking
  table with a justification and the simpler alternative that was rejected.

**Rationale:** Least-privilege tooling and minimal complexity prevent
unintended side effects and make the agent system auditable and safe to run
in production without excessive human supervision.

---

## Technology & Architecture Constraints

The technology choices for this project are fixed. For the full stack with
rationale and model assignments per subagent, see `.specify/memory/app-features.md`.
Deviations from any technology choice require a constitution amendment.

**Agent architecture**: Multi-agent orchestration — lead agent (tools: `[Task]`)
+ specialist subagents with explicitly scoped tool allowlists. No monolithic
single-agent implementations are permitted for features requiring more than one
distinct capability.

---

## Development Workflow & Quality Gates

### Branching Strategy

All development MUST take place on the `erno` branch. Feature branches MUST
NOT be created for individual specs or features. The `erno` branch is the
single working branch; spec directories, plans, tasks, and implementation code
are all committed directly to it. The only exception is when a PR to `master`
is being prepared, at which point `erno` acts as the integration branch.

Coding agents MUST NOT create, check out, or push feature branches. If a tool
or script attempts to create a feature branch, the agent MUST discard it and
ensure all working tree changes remain on `erno`.

#### SPECIFY_FEATURE — Required for Speckit Scripts

All `.specify/scripts/bash/` scripts derive the active feature from the git
branch name by default. Since the project always stays on `erno`, scripts MUST
be invoked with the `SPECIFY_FEATURE` environment variable set to the current
feature directory name. Without it, scripts error with "Not on a feature branch".

**Rule**: Before invoking ANY speckit script, a coding agent MUST export:

```bash
export SPECIFY_FEATURE=NNN-feature-name
# e.g. export SPECIFY_FEATURE=002-chatbot-foundation
```

The variable is already supported natively by `common.sh` — no script changes
are needed. The value MUST match an existing `specs/NNN-feature-name/` directory.

**When a speckit script fails with "Not on a feature branch"**: set
`SPECIFY_FEATURE` and retry — NEVER create a feature branch as a workaround.

### Spec-First Gate

No implementation MUST begin without a committed, reviewed spec in
`specs/NNN-feature-name/spec.md`. Specs are the single source of truth.
If behavior changes, the spec MUST be updated and committed before the code.

**Spec Numbering Rule**: The `NNN` prefix MUST be globally sequential across
ALL specs in the `specs/` directory, regardless of feature name. The next spec
number is always determined by finding the highest existing number across all
`specs/NNN-*` directories and incrementing by 1. Per-feature-name numbering is
PROHIBITED. Example: if `specs/001-setup-dev-env` exists, the next spec MUST
be `specs/002-*`, not another `specs/001-*`.

### Commit Gate (automated, blocks push)

1. `ruff check .` — zero errors.
2. `black --check .` — zero formatting violations.
3. `pytest tests/unit/` — all unit tests pass.

### Merge Gate (enforced in PR review)

1. All integration tests for the feature pass:
   `pytest tests/integration/ -m llm -k NNN`
2. The corresponding spec is complete and committed.
3. No unresolved `TODO` or `FIXME` in changed files.
4. Constitution Check section of `plan.md` is completed and signed off.

### Amendment Procedure

1. Author proposes amendment as a PR modifying this file.
2. PR description MUST state: principle(s) affected, version bump type and
   reasoning, and a migration plan for any in-flight features.
3. Amendment is ratified on merge by the project lead.
4. All dependent templates and specs MUST be updated in the same PR or in an
   immediately following PR before any feature work resumes.

---

## Governance

This constitution supersedes all other documented practices. Where conflict
exists between this document and any spec, plan, or task file, this document
takes precedence.

- All PRs MUST include a "Constitution Check" confirming compliance with
  Principles I–V before merge.
- Complexity MUST be justified in the plan's Complexity Tracking table.
- Runtime development guidance lives in `Principles.md` and `CLAUDE.md` (when
  present); those files are kept in sync with this constitution.
- Compliance is reviewed at each spec ratification and at each PR merge.
- Version bumps follow semantic versioning:
  - **MAJOR**: Backward-incompatible removal or redefinition of a principle.
  - **MINOR**: New principle or section added; material expansion of guidance.
  - **PATCH**: Clarifications, wording fixes, non-semantic refinements.

**Version**: 1.3.0 | **Ratified**: 2026-03-05 | **Last Amended**: 2026-03-08
