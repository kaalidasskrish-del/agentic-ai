# Master Directive Gap Audit

Date: 2026-12-23  
Specification: `docs/MASTER_BUILD_DIRECTIVE.md` (commit `158c097`)  
Method: Code inspection, pytest (22), ruff (2 I001 fails), Playwright (task002 **fail**, shell/task003-import **pass**), live `scripts/verify-task003-e2e.ps1` (**pass** 2026-12-23).

Status legend: **V** VERIFIED WORKING · **P** PARTIALLY WORKING · **B** BROKEN · **D** DESIGN ONLY · **M** MISSING · **N/A** NOT APPLICABLE

---

## Step 1 — Specification secured

| Action | Result |
| --- | --- |
| Byte match `SOFTWARETESTPILOT.txt` vs `docs/MASTER_BUILD_DIRECTIVE.md` | Verified before TXT removal |
| Removed duplicate `SOFTWARETESTPILOT.txt` | Done |
| Git commit `158c097` | `docs/MASTER_BUILD_DIRECTIVE.md` (+1541 lines) |
| `git push origin main` | Success |
| Remote verification | GitHub API `contents/docs/MASTER_BUILD_DIRECTIVE.md` present; raw URL `.../158c097/docs/MASTER_BUILD_DIRECTIVE.md` → HTTP 200 |

---

## Roadmap reconciliation

| System | What it is |
| --- | --- |
| **Directive Phases 0–8** | Authoritative build sequence (§18) |
| **`docs/IMPLEMENTATION_ROADMAP.md` 001–007** | Older monorepo roadmap; **003 = artifact lifecycle**, not chat **TASK 003 (import/discovery)** — **not interchangeable** |
| **Chat TASK 001 / 001B / 002 / 003** | Delivery increments on repo; map roughly to Directive Phases 0–2, not to roadmap 001–007 labels |
| **“Brick 0–6”** | **Not defined in repository**; treat as informal alias for Directive phases unless a separate doc is added |

### Mapping (approximate)

| Directive phase | TASK / repo work | Status |
| --- | --- | --- |
| **0** Reality audit | TASK 001B infra; this gap audit | **P** — audit ongoing; screenshot ZIP not in workspace |
| **1** Product foundation | TASK 001 + TASK 002 | **P** — auth/workspaces/projects; no global dashboard, limited design system |
| **2** Real project intake | TASK 003 | **P** — ZIP+discovery verified; GitHub/retry/UI gaps |
| **3** Agent foundation | — | **M** |
| **4** Requirements & test design | — | **M** |
| **5** Real execution | — | **M** |
| **6** Failure intelligence | — | **M** |
| **7** Quality intelligence | — | **M** |
| **8** Production hardening | — | **M** |

### Remaining TASK 003 gaps (chat scope, Phase 2)

- GitHub import live verification (public/private), optional public-without-PAT  
- Import **retry** after failure  
- Dedicated UI: structure explorer, API inventory, test inventory, version/history  
- Playwright **full** ZIP → completed → inventory in default CI  
- Temporal workflow unit tests; worker+Silo integration tests  
- Full §16 failure-scenario matrix in automated tests  

---

## Section gap matrix (§1–§21)

### §1 Non-negotiable product vision

| Requirement | Status | Implementation | Evidence | Gaps / blockers |
| --- | --- | --- | --- | --- |
| Full lifecycle import → report (15 steps) | **M** | ZIP import + static discovery only | Live e2e script; discovery UI | Steps 4–15 absent |
| Real input/output/state per stage | **P** | Import lifecycle + findings persisted | `ProjectImport`, `DiscoveryFinding` | No requirement/test/execution state |
| No fabricated success | **P** | Import uses real worker/S3 | E2e script | No execution/agent fake data path yet |
| Automated verification per stage | **P** | Pytest + one live import script | 22 pytest pass | Agents/execution untested |

### §2 First action: inspect repository

| Requirement | Status | Evidence |
| --- | --- | --- |
| Audit before change | **V** | This document |
| Run app & tests | **P** | API/worker manual; pytest pass; task002 e2e **B** |
| Capability inventory | **V** | Below + TASK_* reports (secondary) |
| Preservation rule | **N/A** | Process requirement |
| 18-screenshot ZIP | **M** | Not found in workspace |

### §3 Product design

| Requirement | Status | Implementation | Gaps |
| --- | --- | --- | --- |
| Enterprise SaaS polish / Mobbin-inspired | **P** | shadcn/ui shell | No full design token system per directive |
| Design system components list | **P** | Partial shadcn | Missing drawers, bulk actions, etc. |
| Every interactive element works | **P** | Core auth/project/import paths | No dashboard/agent/execution controls |
| No fake progress | **V** | Import uses step/message fields | — |

### §4 Complete UX — Authentication (A)

| Requirement | Status | Files | Evidence | Gaps |
| --- | --- | --- | --- | --- |
| Sign in / out | **V** | `api/auth.py`, login pages | Pytest auth | — |
| Register | **V** | register flow | Pytest | — |
| Workspaces, switch, members, invites, RBAC | **V** | `workspace_service`, members UI | Pytest tenancy | — |
| Account settings | **M** | — | — | No route |
| Password recovery | **M** | — | — | Not implemented |
| Real backend auth | **V** | Sessions in DB | Integration tests | — |

### §4 — Global dashboard (B)

| Requirement | Status | Gaps |
| --- | --- | --- |
| Executive dashboard (projects, executions, failures, approvals, risk) | **M** | Projects list only; no executions |

### §4 — Project intake (C)

| Requirement | Status | Evidence | Gaps |
| --- | --- | --- | --- |
| ZIP upload | **V** | `import_service`, zip security | Live script + pytest |
| GitHub import | **P** | PAT + worker git clone | Not live-verified; connection required for public |
| Local directory intake | **M** | — | Not supported |
| Security (traversal, symlinks, limits) | **V** | `zip_security.py` | Malware/secret scan hooks **M** |
| Cancel import | **V** | Temporal signal + API | — |
| Failed import recovery/retry | **M** | Cancel only | No retry endpoint |
| Isolated execution for untrusted code | **P** | Worker temp extract; no execution in API | No hardened runner plane (§7) |
| Progress stages | **V** | Import status enum + UI | — |

### §4 — Project discovery (D)

| Requirement | Status | Evidence | Gaps |
| --- | --- | --- | --- |
| Static stack/route/test detection | **P** | `discovery/engine.py` | Heuristic; limited frameworks |
| User-friendly overview + confidence | **P** | `project-discovery-page.tsx` | Latest version only; no user corrections |
| Persist results + references | **V** | `discovery_findings`, versions | — |

### §4 — Project workspace (E)

| Requirement | Status | Gaps |
| --- | --- | --- |
| Tabs: Requirements, Test design, Executions, Defects, Reports, etc. | **M** | Only project detail + import + discovery |

### §5 Multi-agent architecture (Agents 1–8)

| Agent | Status | Notes |
| --- | --- | --- |
| 1 Project Understanding | **P** | Static discovery engine ≠ full agent outputs (graphs, modules) |
| 2 Requirement Analyst | **M** | — |
| 3 Test Design | **M** | — |
| 4 Test Data | **M** | — |
| 5 API Automation | **M** | — |
| 6 UI/Playwright Automation | **M** | — |
| 7 Failure Analysis | **M** | — |
| 8 Quality/Release Assessment | **M** | — |
| Central orchestrator over agents | **P** | Temporal import workflow only | No full §6 stage machine |
| `AgentRunner` / `AIProvider` | **D** | `agents.py`, `contracts.py` | No wired provider or persistence |

### §6 Orchestration

| Requirement | Status | Evidence | Gaps |
| --- | --- | --- | --- |
| Full workflow stage enum (IMPORT→COMPLETED) | **P** | Import states only | No REQUIREMENT_ANALYSIS, EXECUTION, etc. |
| Durable queue/workers | **V** | Temporal + worker | — |
| Human approval checkpoints | **M** | — | — |
| Agent execution records schema | **M** | — | — |
| Typed agent contract validation | **D** | Shared contracts stub | No runtime validation path |
| Idempotency, DLQ, duplicate prevention | **P** | Temporal retries on import | Not product-wide |

### §7 Automation & execution engine

| Requirement | Status |
| --- | --- |
| API test execution | **M** |
| Playwright execution | **M** |
| Environment isolation / resource limits | **M** (future plane) |
| Evidence capture from runs | **M** |

### §8 Traceability & governance

| Requirement | Status |
| --- | --- |
| Source→Requirement→Test→Execution chain | **M** |
| Versioned requirements/tests/approvals | **M** |

### §9 Defect management

| Requirement | Status |
| --- | --- |
| Defect workspace & lifecycle | **M** |

### §10 Reporting & quality intelligence

| Requirement | Status |
| --- | --- |
| Coverage/release reports from real data | **M** |

### §11 AI provider & cost

| Requirement | Status |
| --- | --- |
| Provider abstraction, budgets, usage tracking | **D** — protocol only |

### §12 Security

| Requirement | Status | Evidence | Gaps |
| --- | --- | --- | --- |
| AuthZ / tenant isolation | **V** | Workspace-scoped queries | Pytest |
| Secure ZIP / SSRF (GitHub URLs) | **V** | zip + github_urls tests | Rate limit, KMS **M** |
| Untrusted code execution controls | **P** | No exec in API | Runner sandbox **M** |
| Prompt injection / audit / retention | **P** | Threat model doc | Enforcement **M** |

### §13 Database & data integrity

| Requirement | Status | Evidence | Gaps |
| --- | --- | --- | --- |
| Users, workspaces, projects | **V** | migrations 0002 | — |
| Imports, versions, findings | **V** | migration 0003 | — |
| Requirements, tests, executions, defects, agents | **M** | — | — |

### §14 Observability

| Requirement | Status |
| --- | --- |
| Structured logs, correlation IDs | **P** — basic logging |
| Queue/worker/AI metrics | **M** |

### §15 Click-by-click audit

| Requirement | Status |
| --- | --- |
| Full interaction audit all screens | **M** — only subset of screens exist |

### §16 Testing requirements

| Area | Status | Evidence |
| --- | --- | --- |
| Backend unit/integration | **P** | 22 pytest; no worker/Silo/temporal dedicated |
| Frontend tests | **P** | 2 vitest |
| E2E user journey §16 | **M** | task002 **B**; no full journey |
| Failure scenario list | **P** | Partial zip tests | Most scenarios **M** |

### §17 Acceptance projects

| Scenario | Status |
| --- | --- |
| A REST API | **P** — fixture + discovery unit test; live ZIP pass |
| B Full-stack web | **P** — fixtures exist; not live-imported all |
| C Defective app | **M** |
| D Difficult project | **M** |
| E Changed application | **M** |

### §18 Implementation strategy (Phases 0–8)

Captured in roadmap table above.

### §19 Definition of done

| Requirement | Status |
| --- | --- |
| Per-feature DoD + verification reports | **P** — TASK_00x reports exist; not aligned to full directive |

### §20 Final quality gates (20 items)

| Gate | Status |
| --- | --- |
| 1–3 Account, import, understand | **P** — 1–2 V/P, understand partial |
| 4–20 Requirements through deployment | **M** |

### §21 Final instruction & deliverable docs

| Listed doc | In repo? |
| --- | --- |
| PRODUCT_VISION.md | Yes |
| PROJECT_IMPORT_SPEC.md | Yes |
| ORCHESTRATION_DESIGN.md | Yes (stale vs code) |
| SYSTEM_ARCHITECTURE.md | Yes |
| DATABASE_DESIGN.md | Yes |
| API_CONTRACTS.md | Yes |
| SECURITY_THREAT_MODEL.md | Yes |
| IMPLEMENTATION_ROADMAP.md | Yes (numbering drift) |
| IMPLEMENTATION_STATUS.md | Yes |
| ARCHITECTURE_DECISIONS.md | Yes |
| INDUSTRY_USE_CASES.md | **M** |
| SCREEN_CATALOG.md | **M** |
| CLICK_INTERACTION_SPEC.md | **M** |
| AI_AGENT_SPECIFICATION.md | **M** |
| AUTOMATION_LIFECYCLE.md | **M** |
| AI_COST_AND_USAGE_STRATEGY.md | **M** |
| RELIABILITY_AND_OBSERVABILITY.md | **M** |
| TESTING_AND_ACCEPTANCE_STRATEGY.md | **M** |
| FINAL_VERIFICATION_REPORT.md | **M** |
| MASTER_BUILD_DIRECTIVE.md | Yes |

---

## Factual doc inconsistencies (report only; not fixed in this audit)

| Document | Issue |
| --- | --- |
| `README.md` §Security posture | Claims no authentication/tenant isolation — **false** after TASK 002 |
| `docs/ORCHESTRATION_DESIGN.md` | States only `PlatformProbeWorkflow` — **`ProjectImportWorkflow` exists** |
| `docs/IMPLEMENTATION_ROADMAP.md` | Item 003 ≠ TASK 003 import/discovery |
| `TASK_002_VERIFICATION_REPORT.md` | Claims Playwright e2e pass — **task002.spec.ts fails today** |

---

## Recommended next implementation assignment

**Name:** `PHASE-2-CLOSE` + `PHASE-3-FOUNDATION-START` (single epic, two milestones)

**Milestone A — Phase 2 closure (gate for agents)**  
1. GitHub import live verification + public-repo policy  
2. Import retry API/UI  
3. CI workflow: pytest, ruff, mypy, vitest, Playwright (fix task002 locator)  
4. Optional: Playwright ZIP → completed with stack job  

**Milestone B — Phase 3 foundation (Directive §5–§6 minimum)**  
1. `AIProvider` implementation + configuration  
2. DB: `workflow_runs`, `workflow_tasks`, `agent_executions`  
3. Temporal workflow skeleton for post-discovery pipeline (through `REQUIREMENT_ANALYSIS` placeholder)  
4. `docs/AI_AGENT_SPECIFICATION.md` + contract schemas  

**Acceptance criteria (Milestone A):**  
- `ruff check .` clean; Playwright task002 + task003-import pass in CI  
- Documented GitHub import proof or CI skip with secret  
- Retry creates new import/workflow from failed row  
- `IMPLEMENTATION_STATUS` aligned (separate doc PR)  

**Acceptance criteria (Milestone B):**  
- One agent execution persisted with validated JSON schema (can be deterministic stub provider reading discovery findings)  
- Workflow advances `DISCOVERY_REVIEW` → `REQUIREMENT_ANALYSIS` with audit events  
- Pytest for schema validation and forbidden agent DB writes  

**Testing strategy:** Preserve 22 pytest; add integration for retry and agent record; extend Playwright only after CI green; live import script remains manual/scheduled job until Compose in CI.