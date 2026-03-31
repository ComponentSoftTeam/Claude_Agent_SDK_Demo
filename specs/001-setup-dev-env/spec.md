# Feature Specification: Developer & Test Environment Setup

**Feature Branch**: `001-setup-dev-env`
**Created**: 2026-03-06
**Status**: Draft
**Input**: User description: "build up the developer and test environment"

## User Scenarios & Testing *(mandatory)*

### User Story 1 — New Developer Onboarding (Priority: P1)

A developer (or coding agent) clones the repository and can get a fully working
local environment — with all dependencies installed, credentials configured, and
the project runnable — by following a documented setup sequence. They do not need
to know Python packaging internals or figure out dependency conflicts.

**Why this priority**: Without a reproducible environment, no other feature can be
developed or tested. This is the foundation everything else builds on.

**Independent Test**: Run the setup sequence on a clean machine (or fresh clone)
and verify the prototype scripts execute without import errors or
missing-dependency failures.

**Acceptance Scenarios**:

1. **Given** a fresh clone with no Python environment, **When** the developer runs
   the documented setup command, **Then** all project dependencies are installed
   and the project is importable with no errors.
2. **Given** missing required environment variables, **When** the developer runs
   any project script, **Then** a clear, actionable error message lists exactly
   which variables are missing and where to obtain them.
3. **Given** a correctly configured environment, **When** the developer runs the
   Python entry point, **Then** the Python version is 3.12 and the
   `claude-agent-sdk` package is available.

---

### User Story 2 — Unit Test Execution (Priority: P2)

A developer can run the full unit test suite with a single command and receive
immediate pass/fail feedback. Unit tests MUST run without any network access or
API credentials.

**Why this priority**: Fast, offline unit tests are the inner feedback loop. They
must be available from day one so TDD can be practiced from the first
implementation feature.

**Independent Test**: Run the unit test command in an environment with no API keys
set and confirm all tests pass (or the suite reports "no tests found" if no unit
tests exist yet — both are valid initial states).

**Acceptance Scenarios**:

1. **Given** a correctly set up environment, **When** the developer runs the unit
   test command, **Then** tests complete in under 30 seconds with no network calls.
2. **Given** the unit test command runs, **When** all tests pass, **Then** exit
   code is 0.
3. **Given** the unit test command runs, **When** a test fails, **Then** the
   failure output clearly identifies the failing test file, function name, and
   assertion that failed.

---

### User Story 3 — Code Quality Gate Enforcement (Priority: P2)

A developer can run the full local quality gate (linting + formatting check) with
a single command. The gate must match what the CI/merge gate enforces, so there
are no surprises at PR time.

**Why this priority**: Consistent quality enforcement prevents entire classes of
review comments and merge failures. It must be configured before any implementation
begins.

**Independent Test**: Run the quality gate command on the existing prototype scripts
and verify it produces output (pass or fail) with no configuration errors.

**Acceptance Scenarios**:

1. **Given** a correctly set up environment, **When** the developer runs the
   linting command, **Then** the linter reports results with a clear exit code.
2. **Given** a correctly set up environment, **When** the developer runs the
   formatting check command, **Then** the formatter reports whether files are
   well-formatted or not.
3. **Given** a file with a formatting violation exists, **When** the developer
   runs the formatter in auto-fix mode, **Then** the file is reformatted and the
   check subsequently passes.

---

### User Story 4 — Integration Test Execution (Priority: P3)

A developer can run the integration test suite against the real Claude API and
MS365 services, with tests clearly marked so they can be selected or excluded by
tag. The suite reports clearly which tests require credentials and skips
gracefully when credentials are absent.

**Why this priority**: Integration tests are slower and require credentials; they
must be runnable on demand without disrupting the fast inner loop, but the
infrastructure must be ready before the first agent feature is implemented.

**Independent Test**: Run the integration test suite with and without
`ANTHROPIC_API_KEY` set and confirm appropriate behavior in each case.

**Acceptance Scenarios**:

1. **Given** all required credentials are set, **When** the developer runs the
   integration test suite, **Then** all LLM-marked tests are executed and results
   are reported.
2. **Given** `ANTHROPIC_API_KEY` is not set, **When** the developer runs the
   integration test suite, **Then** LLM-dependent tests are skipped with a clear
   message stating the missing credential, rather than failing with an error.
3. **Given** the integration test suite runs, **When** an LLM-dependent test
   fails due to response quality rather than infrastructure, **Then** the failure
   message includes the model's actual output for diagnosis.

---

### Edge Cases

- What happens when the developer has an incompatible Python version (< 3.12)?
  The setup command must detect this and emit a clear error before attempting
  installation.
- What happens when `ANTHROPIC_API_KEY` is valid but MS365 credentials are absent?
  The environment must support running Claude-only tests independently of
  MS365-dependent tests.
- What happens when an existing virtual environment from a previous project is
  active? The setup instructions must explicitly address environment isolation.

---

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The project MUST define all runtime and development dependencies in
  a single, authoritative package manifest managed by `uv`.
- **FR-002**: A developer MUST be able to install all dependencies with one
  command; the command MUST be documented in a setup guide.
- **FR-003**: The project MUST enforce Python 3.12 as the interpreter; attempting
  to run with an incompatible version MUST produce a clear error.
- **FR-004**: All required environment variables MUST be documented with their
  purpose, required format, and instructions for obtaining each value. The
  canonical set of required variables is:
  - `ANTHROPIC_API_KEY` — Claude API authentication key
  - `MS365_MCP_TENANT_ID` — Azure AD tenant ID for MS365 MCP server
  - `MS365_MCP_CLIENT_ID` — Azure AD application (client) ID
  - `MS365_MCP_CLIENT_SECRET` — Azure AD application client secret
  - `MS365_MCP_TARGET_USER` — MS365 user account the MCP server acts on behalf of
- **FR-005**: The project MUST support loading environment variables from a local
  `.env` file; the `.env` file MUST be excluded from version control.
- **FR-006**: The test suite MUST be organized into `tests/unit/` and
  `tests/integration/` directories, each independently runnable.
- **FR-007**: Integration tests MUST use separate marks per external service:
  `@pytest.mark.llm` for tests making real Claude API calls, and
  `@pytest.mark.ms365` for tests making real MS365 API calls. Each mark can be
  included or excluded independently by tag.
- **FR-008**: Integration tests MUST skip gracefully (not fail) when required
  credentials are absent, and MUST report which credential is missing.
- **FR-009**: The linting configuration MUST be defined in the package manifest
  with rules consistent with the project's code quality standards.
- **FR-010**: The formatting configuration MUST be defined in the package manifest
  with a consistent line length setting across the entire project.
- **FR-011**: The project MUST include a test runner configuration that registers
  custom marks (`llm`, `ms365`, `asyncio`, `performance`) to prevent
  unrecognized-mark warnings.
- **FR-012**: The `src/`, `tests/unit/`, `tests/integration/`, and `specs/`
  directory structure MUST be scaffolded and present in the repository.
- **FR-013**: A `.gitignore` MUST exclude: `.env`, virtual environment directories,
  `__pycache__`, build artifacts, and temporary output files.
- **FR-014**: The setup guide MUST document the canonical commands for running
  unit tests, integration tests, linting, and formatting — these serve as the
  contract for any future CI/CD pipeline. CI pipeline YAML is out of scope for
  this feature.
- **FR-015**: The developer setup MUST install pre-commit Git hooks that enforce
  linting and formatting checks automatically on every commit. Hook installation
  MUST be part of the documented setup sequence (not optional).

### Key Entities

- **Environment**: The combination of Python interpreter, installed packages,
  and environment variables required to develop and run the project.
- **Quality Gate**: The set of automated checks (lint, format, unit tests) that
  MUST pass before any code change is committed. Lint and format checks are
  enforced automatically via pre-commit Git hooks; unit tests are run manually.
- **Test Suite**: The collection of unit and integration tests, subdivided by
  execution speed and credential requirements.
- **Credentials**: Secret values (API keys, tenant IDs, client secrets) required
  to authenticate with external services; never stored in version control.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A developer with no prior project context can complete the full
  setup sequence and run the prototype scripts successfully within 15 minutes.
- **SC-002**: The unit test suite completes in under 30 seconds regardless of
  network availability or credential configuration.
- **SC-003**: Running the quality gate command produces a deterministic pass/fail
  result with zero ambiguous or configuration-related warnings.
- **SC-004**: All environment variables required for each execution path are
  documented; a developer does not need to read source code to discover what
  credentials are needed.
- **SC-005**: Integration tests skip automatically and produce a human-readable
  skip message when credentials are absent; zero tests fail due to missing
  credentials.

---

## Assumptions

- The developer's machine has `node` / `npx` available for the MS365 MCP server
  (required for MCP-based integration tests).
- `uv` is installed globally on the developer's machine prior to running setup;
  `uv` installation itself is out of scope but MUST be noted in the setup guide.
- Supported platforms are Linux, macOS, and WSL2 on Windows. Windows native
  (CMD/PowerShell) is out of scope; the setup guide need not provide
  Windows-native instructions.
- The `.env` file format (key=value) is sufficient for local credential
  management; secrets management for CI/CD is out of scope for this feature.
- The `tests/unit/` and `tests/integration/` directories may be empty initially;
  the directory scaffold (with `__init__.py`) is sufficient for FR-006.

---

## Clarifications

### Session 2026-03-06

- Q: Should integration tests use a single `@pytest.mark.llm` mark for all external API calls, or separate marks per service? → A: Separate marks — `@pytest.mark.llm` for Claude API calls, `@pytest.mark.ms365` for MS365 calls.
- Q: Is CI/CD pipeline configuration in scope for this feature? → A: Partial — document the canonical local commands (test, lint, format) that CI must mirror; the GitHub Actions YAML is a separate feature.
- Q: Should the quality gate be enforced automatically via pre-commit Git hooks, or run manually? → A: Mandatory pre-commit hooks for lint + format check, installed as part of the setup sequence.
- Q: Which operating systems must the setup guide support? → A: Linux, macOS, and WSL2 on Windows; Windows native (CMD/PowerShell) is out of scope.
- Q: What are the required environment variable names for the .env template? → A: `ANTHROPIC_API_KEY`, `MS365_MCP_TENANT_ID`, `MS365_MCP_CLIENT_ID`, `MS365_MCP_CLIENT_SECRET`, `MS365_MCP_TARGET_USER`.
