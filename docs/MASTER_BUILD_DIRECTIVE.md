# SOFTWARETESTPILOT
# MASTER BUILD DIRECTIVE
## Industrial-Grade Multi-Agent Autonomous Software Quality Engineering Platform

You are acting as a complete senior engineering organization responsible for delivering a real, production-oriented software product.

Your mission is to transform the existing SoftwareTestPilot repository into an industry-grade, usable, reliable, secure and genuinely functional AI-powered software testing platform.

This is an IMPLEMENTATION assignment.

You are not being asked to produce another proposal, architecture-only document, Figma concept, mockup, static dashboard, collection of disconnected APIs or simulated multi-agent demo.

You must inspect, design, implement, integrate, execute, test, debug and verify the actual product.

The final result must be a working application that can receive real software projects, understand them, design tests, execute tests, investigate failures and generate trustworthy quality reports.

---

# 1. NON-NEGOTIABLE PRODUCT VISION

Build SoftwareTestPilot as an intelligent software quality engineering platform for real development and QA teams.

The core product experience:

A user imports an actual software project.

SoftwareTestPilot:

1. Receives and validates the project.
2. Understands its architecture and technology stack.
3. Discovers application components, routes, APIs, dependencies and configurations.
4. Extracts and organizes software requirements.
5. Identifies missing, ambiguous and conflicting requirements.
6. Generates structured, traceable test scenarios.
7. Generates appropriate test data.
8. Creates executable API and browser automation.
9. Allows human review and approval.
10. Executes tests in isolated environments.
11. Collects logs, screenshots, traces and other evidence.
12. Investigates failures using actual execution evidence.
13. Identifies likely defects, environment failures and automation failures.
14. Produces coverage, traceability and quality reports.
15. Supports repeated regression runs as the application changes.

The product must support actual QA engineering workflows rather than simply generating AI text.

## Core success criterion

An unfamiliar, supported software project must be imported and taken through a real, observable testing lifecycle.

Every stage must have:

- A real input.
- A defined operation.
- A validated output.
- Persistent state.
- A clear execution status.
- Error handling.
- Retry or recovery behaviour where appropriate.
- Traceability to its source.
- Automated verification.

Never display a successful status unless the underlying operation actually succeeded.

Never fabricate execution results, test coverage, agent outputs, project analysis or evidence.

---

# 2. FIRST ACTION: INSPECT THE EXISTING REPOSITORY

Before modifying anything, inspect the actual repository.

Do not assume previous implementation reports are accurate.

Inspect:

- Git branch, commit and working-tree status.
- Frontend framework and structure.
- Backend framework and API structure.
- Database schema and migrations.
- Existing authentication and authorization.
- Existing agents and prompts.
- Agent execution mechanisms.
- Workflow orchestration.
- Background workers and queues.
- Project import functionality.
- File handling and project discovery.
- API testing engine.
- Browser automation engine.
- Execution and evidence storage.
- Reporting.
- Existing UI and navigation.
- Existing unit, integration and E2E tests.
- CI/CD configuration.
- Environment configuration and deployment.

Run the existing application.

Run existing automated tests.

Inspect actual frontend interactions and backend behaviour.

Create an internal implementation inventory classifying each capability as:

- VERIFIED WORKING.
- PARTIALLY WORKING.
- BROKEN.
- DESIGN ONLY.
- MISSING.
- REDUNDANT.
- SECURITY RISK.

For every existing component, identify its dependencies and downstream consumers.

### Preservation rule

Do not delete working functionality just to replace it with a preferred implementation.

Do not rewrite the entire repository blindly.

Repair and extend verified foundations.

If a component needs replacement, explain the technical reason and migrate its consumers safely.

Preserve existing database records and migrations. Use new, reversible migrations for schema changes.

Never discard user work or overwrite uncommitted changes.

If the original product screenshots ZIP containing 18 screenshots is available in the workspace, inspect every screenshot individually. Treat them as product reference material.

If it is unavailable, report that clearly. Do not pretend to have inspected it.

Use the screenshots to recover the original product intent, but improve the actual usability and workflow where necessary.

Do not stop after the audit. Continue into implementation.

---

# 3. PRODUCT DESIGN: WORLD-CLASS, USER-FRIENDLY EXPERIENCE

Create a polished enterprise SaaS product.

Use Mobbin as a reference for modern SaaS interaction patterns, information architecture, navigation, onboarding, empty states, tables, filters, dashboards, forms and detail pages, where accessible.

Study relevant patterns from established products such as Linear, Vercel, GitHub, Datadog, Postman and modern QA platforms.

Use those products as design inspiration, not as material to copy.

Do not reproduce proprietary layouts or branding.

## Design principles

The UI must feel:

- Professional.
- Premium.
- Clean.
- Modern.
- Calm.
- Consistent.
- Intuitive.
- Responsive.
- Fast.
- Accessible.
- Understandable to QA engineers and developers.

Avoid:

- Generic AI-generated dashboards.
- Unnecessary gradients.
- Excessive cards.
- Random charts.
- Oversized empty spaces.
- Developer-only API terminology in normal user workflows.
- Raw JSON as the primary user experience.
- Unnecessary technical numbers.
- Decorative buttons.
- Fake progress indicators.
- Inconsistent navigation.
- Confusing agent status displays.

Use clear visual hierarchy, restrained colour, meaningful typography, consistent spacing, carefully designed tables, useful filters, polished dialogs and understandable feedback.

Create a cohesive design system:

- Colour tokens.
- Typography scale.
- Spacing scale.
- Border and radius rules.
- Shadows.
- Icons.
- Buttons.
- Inputs.
- Tables.
- Dropdowns.
- Tabs.
- Modals.
- Drawers.
- Toast notifications.
- Tooltips.
- Status indicators.
- Empty states.
- Loading states.
- Error states.
- Confirmation patterns.

Every page must use the same design system.

## Functional interaction rule

Every visible interactive element must perform its advertised operation.

This includes:

- Navigation.
- Buttons.
- Cards.
- Menus.
- Tabs.
- Filters.
- Search.
- Forms.
- Dropdowns.
- Modals.
- Drawers.
- Tables.
- Pagination.
- Sorting.
- Bulk actions.
- Date selection.
- Notifications.
- Context menus.
- File uploads.
- Approval controls.
- Agent controls.
- Execution controls.

A clickable element must have a real outcome.

If an operation is not implemented, do not present it as an active feature.

Every interaction must have appropriate:

- Loading state.
- Success feedback.
- Failure feedback.
- Validation.
- Disabled state.
- Permission handling.
- Retry behaviour where applicable.

Do not use browser alerts as the main interaction system.

Do not leave placeholder links or empty click handlers.

---

# 4. COMPLETE USER EXPERIENCE AND APPLICATION SCREENS

Implement a complete, connected product experience.

## A. Authentication and workspace

- Sign in.
- Sign out.
- Account settings.
- Workspace creation.
- Workspace switching.
- Workspace membership.
- Invitations.
- Role-based access.
- Session management.
- Password recovery if password authentication is used.

Implement actual backend authentication and authorization.

Do not simulate login with frontend-only state.

## B. Global dashboard

The dashboard should answer:

- What projects are being tested?
- What executions are active?
- What failed?
- What needs human approval?
- Which projects are at risk?
- Which projects are ready for release?

Include:

- Project overview.
- Active executions.
- Recent failures.
- Approval queue.
- Recent activity.
- Quality trends.
- Important notifications.
- Quick project creation.
- Useful onboarding for new workspaces.

Every dashboard element must open the relevant underlying record or workflow.

Do not show invented statistics.

## C. Project creation and intake

Support:

1. ZIP upload.
2. Local project directory, where supported by the deployment architecture.
3. GitHub repository import.
4. Private GitHub repository import through authorized credentials.

Design a guided intake experience.

Collect only information genuinely needed.

Provide understandable progress stages:

- Uploading.
- Validating.
- Extracting.
- Inspecting.
- Discovering dependencies.
- Preparing project.
- Ready for analysis.

Support:

- File type validation.
- Archive size limits.
- Path traversal prevention.
- Symlink safety.
- Malicious file checks.
- Secret detection.
- Dependency discovery.
- Repository metadata.
- Branch and commit identification.
- Project version tracking.
- Import cancellation.
- Failed import recovery.

Never execute imported source code inside the API server.

Use isolated execution environments with controlled resources and network permissions.

## D. Project discovery

Implement a real project understanding subsystem.

Detect supported:

- Languages.
- Frameworks.
- Build systems.
- Package managers.
- Application entry points.
- Backend services.
- Frontend applications.
- API definitions.
- Routes.
- Database dependencies.
- Environment variables.
- Test frameworks.
- Existing tests.
- CI configuration.
- Docker configurations.
- Service dependencies.

Present findings in a user-friendly project overview.

Show confidence and limitations when detection is uncertain.

Allow users to correct incorrect discoveries.

Persist discovery results and source references.

## E. Project workspace

Create a project-specific workspace containing:

- Overview.
- Requirements.
- AI analysis.
- Test design.
- Test cases.
- Test data.
- Automation.
- Executions.
- Defects.
- Evidence.
- Reports.
- Settings.

Navigation must preserve project context.

Every record must have a useful detail view.

---

# 5. REAL MULTI-AGENT ARCHITECTURE

Implement agents as actual software components with defined responsibilities, contracts, permissions, state and execution lifecycle.

Do not create agents that merely return text.

Do not make every agent an independent chatbot.

Use a central orchestrator that controls workflow execution.

## Agent 1: Project Understanding Agent

Responsibilities:

- Understand repository structure.
- Identify technologies.
- Discover modules.
- Identify application entry points.
- Discover APIs and routes.
- Inspect existing tests.
- Identify architectural relationships.
- Produce structured project intelligence.

Output:

- Project inventory.
- Module inventory.
- Technology inventory.
- API inventory.
- Route inventory.
- Dependency graph.
- Discovery warnings.
- Evidence references.
- Confidence information.

It must distinguish detected facts from inferred facts.

## Agent 2: Requirement Analyst Agent

Responsibilities:

- Read project documentation.
- Read supported requirement sources.
- Extract requirements.
- Identify functional requirements.
- Identify non-functional requirements.
- Detect ambiguity.
- Detect contradictions.
- Identify missing acceptance criteria.
- Identify requirement risks.
- Link requirements to source material.

Output must use a strict structured schema.

Every requirement must have:

- Stable ID.
- Description.
- Category.
- Source reference.
- Acceptance criteria.
- Priority.
- Confidence.
- Status.
- Risk information.

Do not invent requirements and present them as extracted facts.

Clearly distinguish inferred suggestions.

## Agent 3: Test Design Agent

Responsibilities:

- Convert approved requirements into test scenarios.
- Generate positive cases.
- Generate negative cases.
- Generate boundary cases.
- Generate validation cases.
- Generate authorization cases.
- Generate error-handling cases.
- Identify regression scenarios.
- Identify relevant integration tests.

Every test must have:

- Stable ID.
- Requirement links.
- Scenario.
- Preconditions.
- Steps.
- Test data.
- Expected result.
- Priority.
- Test type.
- Automation suitability.
- Risk level.

Test cases must be reviewable and editable.

## Agent 4: Test Data Agent

Responsibilities:

- Generate realistic synthetic test data.
- Generate boundary data.
- Generate invalid inputs.
- Generate reusable datasets.
- Support deterministic seeds.
- Avoid using real personal data without authorization.
- Detect sensitive information.
- Support environment-specific configuration.

Test data must be traceable to its test case and execution.

## Agent 5: API Automation Agent

Responsibilities:

- Read discovered API definitions.
- Understand endpoints, methods and schemas.
- Generate API test specifications.
- Produce executable tests for supported frameworks.
- Handle authentication and test setup.
- Validate response status, headers and schemas.
- Test boundary and invalid requests.
- Support environment configuration.
- Reuse test data safely.

Generated tests must be syntactically valid, reviewable and executable.

Do not mark a test automated until an actual executable test artifact exists and passes validation.

## Agent 6: UI Exploration and Browser Automation Agent

Responsibilities:

- Explore supported running web applications.
- Discover pages, routes and interactive elements.
- Generate browser test specifications.
- Create executable Playwright tests.
- Validate navigation and user workflows.
- Handle supported authentication flows.
- Capture screenshots and traces.
- Detect relevant UI regressions.

Do not invent UI elements that were not observed.

Use controlled browser sessions and isolated environments.

## Agent 7: Failure Analysis Agent

Responsibilities:

- Analyze failed executions.
- Read actual logs.
- Inspect screenshots.
- Inspect browser traces.
- Inspect request and response evidence.
- Inspect stack traces.
- Compare expected and actual behaviour.
- Classify failures.

Failure categories:

- Application defect.
- Test automation defect.
- Environment failure.
- Dependency failure.
- Configuration failure.
- Authentication failure.
- Timeout.
- Flaky behaviour.
- Insufficient evidence.
- Unknown.

Provide:

- Failure summary.
- Supporting evidence.
- Relevant test and requirement links.
- Likely root cause.
- Confidence.
- Recommended investigation.
- Suggested corrective action.

Never claim certainty when evidence is insufficient.

## Agent 8: Quality and Release Assessment Agent

Responsibilities:

- Analyze requirement coverage.
- Analyze test coverage.
- Review failed and blocked tests.
- Review unresolved defects.
- Evaluate configured release gates.
- Produce a quality assessment.
- Identify release risks.

Release readiness must be computed from explicit rules and actual persisted data.

AI can explain the result but cannot secretly override deterministic quality gates.

---

# 6. ORCHESTRATION: THE HEART OF THE PRODUCT

This is one of the most important components.

Build a durable workflow orchestration system.

The orchestrator owns workflow state.

Agents perform bounded tasks.

Services execute deterministic operations.

The database stores authoritative state.

## Workflow stages

Implement a stateful workflow:

PROJECT_IMPORTED
→ PROJECT_VALIDATING
→ PROJECT_DISCOVERING
→ DISCOVERY_REVIEW
→ REQUIREMENT_ANALYSIS
→ REQUIREMENT_REVIEW
→ TEST_DESIGN
→ TEST_REVIEW
→ AUTOMATION_PLANNING
→ APPROVAL
→ ENVIRONMENT_PREPARATION
→ EXECUTION
→ EVIDENCE_COLLECTION
→ FAILURE_ANALYSIS
→ REPORT_GENERATION
→ COMPLETED

Include:

- Failed.
- Cancelled.
- Paused, where supported.
- Waiting for approval.
- Blocked.
- Retrying.

Not every project must follow an identical linear path. Support valid workflow branches and optional stages without losing traceability.

## Orchestration requirements

Implement:

1. Persistent workflow state.
2. Durable job queue.
3. Worker processes.
4. Task dependencies.
5. Idempotency.
6. Retry policies.
7. Timeouts.
8. Cancellation.
9. Concurrency limits.
10. Human approval checkpoints.
11. Structured task outputs.
12. Failure propagation.
13. Recovery after worker restart.
14. Audit events.
15. Run-level snapshots.
16. Version-aware execution.
17. Progress reporting.
18. Dead-letter handling or equivalent failed-job recovery.
19. Duplicate job prevention.
20. Safe re-execution.

Every agent invocation must have a persisted execution record.

An agent execution record should include:

- Agent identity and version.
- Input references.
- Output schema version.
- Workflow ID.
- Task ID.
- Project version.
- Status.
- Start and end time.
- Retry count.
- Error information.
- Model/provider information when applicable.
- Token and cost usage where available.
- Output references.

## Typed agent contracts

Use strict input and output schemas.

Validate every agent output before persistence or downstream use.

If an output is invalid:

- Reject it.
- Record the validation error.
- Retry only within configured limits.
- Use a repair operation when appropriate.
- Never silently pass invalid output downstream.

Prevent circular agent calls and uncontrolled agent-to-agent loops.

Use explicit dependency graphs.

Set execution budgets, timeouts and maximum iterations.

Agents must never directly bypass the orchestrator to change workflow state.

## Human-in-the-loop

Require human approval for configured high-impact operations.

Examples:

- Approving extracted requirements.
- Approving generated test plans.
- Running destructive tests.
- Executing against production systems.
- Accessing sensitive environments.
- Exceeding configured resource budgets.

Approval must be tied to a specific artifact version.

If that artifact changes, the old approval must no longer authorize the modified artifact.

---

# 7. ACTUAL AUTOMATION AND EXECUTION ENGINE

Do not stop at generated test descriptions.

Implement actual executable testing.

## API execution

Support appropriate HTTP testing capabilities:

- GET.
- POST.
- PUT.
- PATCH.
- DELETE.
- Headers.
- Query parameters.
- Authentication.
- Request bodies.
- Response validation.
- JSON schema validation.
- Environment variables.
- Setup and teardown.
- Assertions.
- Timeouts.
- Safe retries.

Execute real requests against authorized target environments.

Store actual request/response evidence with secrets redacted.

## Browser execution

Use Playwright or the existing verified browser automation technology.

Support:

- Browser launch.
- Page navigation.
- Locator actions.
- Form interaction.
- Assertions.
- Screenshots.
- Browser traces.
- Console logs.
- Network failures.
- Timeouts.
- Browser cleanup.
- Cancellation.
- Artifact collection.

Do not generate tests that rely entirely on fragile CSS selectors when better locators are available.

Handle dynamic content and asynchronous loading correctly.

## Test lifecycle

Each test execution must have a real result:

- Passed.
- Failed.
- Skipped.
- Blocked.
- Cancelled.
- Error.

Store:

- Actual start and end times.
- Execution environment.
- Test version.
- Input data references.
- Actual output.
- Logs.
- Screenshots.
- Traces.
- Error details.
- Evidence references.

Do not convert a test runner crash into a failed application test without distinguishing the cause.

## Environment management

Provide isolated execution environments.

Implement:

- Resource limits.
- Execution timeouts.
- Controlled network access.
- Environment cleanup.
- Dependency installation controls.
- Workspace isolation.
- Secure secret injection.
- Artifact collection.
- Worker health checks.

Imported project code is untrusted.

Never run it with unrestricted host permissions.

Never expose internal credentials or other workspace files to imported code.

---

# 8. TRACEABILITY AND GOVERNANCE

Build complete traceability:

Source
→ Requirement
→ Acceptance Criteria
→ Test Scenario
→ Test Case
→ Automation Artifact
→ Execution
→ Evidence
→ Defect
→ Report

Every link must be persisted.

Support:

- Requirement versions.
- Test case versions.
- Approval records.
- Execution snapshots.
- Change history.
- Audit logs.
- Requirement-to-test coverage.
- Test-to-execution coverage.
- Defect-to-evidence links.

When requirements change, identify affected test cases and automation artifacts.

Do not silently modify historical execution records.

Historical runs must remain reproducible and auditable.

---

# 9. DEFECT MANAGEMENT AND EVIDENCE

Implement a usable defect investigation workspace.

For every failure, show:

- Clear failure title.
- Test case.
- Requirement.
- Execution.
- Failure classification.
- Expected result.
- Actual result.
- Logs.
- Screenshot or trace, where available.
- Related evidence.
- AI investigation.
- Human notes.
- Status.
- Priority.
- Assignee where supported.

Support defect lifecycle:

Open → Investigating → Confirmed → Fixed → Retested → Closed

Also support rejected, duplicate and inconclusive outcomes.

AI-suggested root causes must remain clearly distinguishable from confirmed defects.

Evidence must be stored securely with access controls and retention policies.

---

# 10. REPORTING AND QUALITY INTELLIGENCE

Implement reports based on real persisted records.

Include:

- Project quality summary.
- Execution summary.
- Pass/fail breakdown.
- Requirement coverage.
- Test coverage.
- Automation coverage.
- Defect trends.
- Failure categories.
- Regression comparison.
- Release readiness.
- Evidence references.

Support filtering by:

- Project.
- Environment.
- Branch.
- Commit.
- Date range.
- Execution.
- Test type.
- Status.

Reports must be exportable in appropriate formats, such as PDF and CSV, where implemented.

Never calculate coverage using invented denominators.

Document the exact meaning of each metric.

---

# 11. AI PROVIDER AND COST ARCHITECTURE

Create a provider-independent AI integration layer.

Do not hardcode the entire product to a single model provider.

Support configurable model providers, subject to actual integrations.

Define:

- Provider interface.
- Model routing.
- Structured output enforcement.
- Token limits.
- Request timeouts.
- Retry limits.
- Rate-limit handling.
- Caching.
- Fallback behaviour.
- Per-agent configuration.
- Per-project budgets.
- Per-run budgets.
- Usage tracking.
- Cost tracking when provider pricing data is available.

Use deterministic code for operations that do not require reasoning.

Examples:

- Database persistence.
- Workflow transitions.
- Test execution.
- API calls.
- Browser operations.
- Coverage calculations.
- Report aggregation.
- Permissions.
- Approval enforcement.

Use AI where reasoning adds real value.

AI provider failure must not corrupt workflow state.

If AI is unavailable, show a meaningful error and preserve recoverable work.

Never silently substitute fabricated AI output.

---

# 12. SECURITY: INDUSTRIAL REQUIREMENTS

Implement security as part of the architecture, not as a final cosmetic step.

Address:

- Authentication.
- Authorization.
- Workspace isolation.
- Project access control.
- Secrets management.
- Credential redaction.
- Secure file upload.
- Archive extraction safety.
- SSRF prevention.
- Prompt injection.
- Malicious repository content.
- Untrusted code execution.
- Network restrictions.
- Dependency risks.
- Data exfiltration.
- Destructive tests.
- Audit logging.
- Rate limiting.
- Resource exhaustion.
- Encryption in transit.
- Appropriate encryption at rest.
- Secure session handling.
- Backup and recovery.
- Data retention.

Treat all repository content, comments, documentation and test data as untrusted input.

Repository instructions must never override system security policies.

AI agents must not have unrestricted access to secrets, files, network resources or execution capabilities.

Enforce permissions at the backend, not merely in the frontend.

---

# 13. DATABASE AND DATA INTEGRITY

Review and implement a coherent relational data model.

Cover:

- Users.
- Workspaces.
- Workspace membership.
- Projects.
- Project versions.
- Imports.
- Project discoveries.
- Modules.
- Requirements.
- Requirement versions.
- Test scenarios.
- Test cases.
- Test data.
- Automation artifacts.
- Workflow runs.
- Workflow tasks.
- Agent executions.
- Approvals.
- Environments.
- Executions.
- Test results.
- Evidence.
- Defects.
- Reports.
- Audit events.
- AI usage.

Define:

- Primary keys.
- Foreign keys.
- Uniqueness.
- Indexes.
- Constraints.
- Cascading rules.
- Tenant isolation.
- Transaction boundaries.
- Migration strategy.

Avoid duplicate records and inconsistent workflow state.

Implement database transactions where multiple related records must change atomically.

Historical results must remain consistent when requirements or tests are edited.

---

# 14. OBSERVABILITY AND RELIABILITY

Implement operational visibility.

Include:

- Structured application logs.
- Correlation IDs.
- Workflow IDs.
- Task IDs.
- Agent execution IDs.
- Worker health.
- Queue monitoring.
- Execution durations.
- Error rates.
- Retry counts.
- AI usage.
- Provider failures.
- Database health.
- Runner health.

A support engineer must be able to trace a failed user action across frontend, API, orchestrator, worker and execution runner.

Implement graceful error handling.

Do not expose internal stack traces or secrets to ordinary users.

Ensure a worker restart does not silently lose active workflows.

---

# 15. COMPLETE CLICK-BY-CLICK FUNCTIONALITY

Perform a full interaction audit.

For every screen:

1. List every interactive element.
2. Identify its intended operation.
3. Identify the backend endpoint or frontend state transition.
4. Implement the operation.
5. Validate input.
6. Handle permissions.
7. Show loading feedback.
8. Show success feedback.
9. Show meaningful errors.
10. Verify the resulting data.
11. Test navigation and refresh behaviour.

Test every primary workflow from the user's perspective.

Do not declare a page complete merely because it renders.

A control is complete only when its action works and its result is verifiable.

---

# 16. TESTING REQUIREMENTS

Build tests for the platform itself.

## Unit tests

Test:

- Agent schemas.
- Requirement processing.
- Test generation.
- Workflow transitions.
- Permission checks.
- Validation.
- Coverage calculations.
- Failure classification.
- State transitions.

## Integration tests

Test:

- Database operations.
- Agent-to-orchestrator integration.
- Queue and worker integration.
- Project import.
- API execution.
- Browser execution.
- Evidence storage.
- Report generation.
- AI provider failure.

## Frontend tests

Test:

- Navigation.
- Forms.
- Filters.
- Modals.
- Tables.
- Project creation.
- Approval flows.
- Execution controls.
- Error states.
- Empty states.

## End-to-end tests

Execute the entire user journey:

1. Create a workspace.
2. Import a real supported project.
3. Discover its structure.
4. Analyze requirements.
5. Review and approve requirements.
6. Generate test cases.
7. Review and approve test cases.
8. Configure automation.
9. Execute real API tests.
10. Execute real browser tests.
11. Collect evidence.
12. Analyze failures.
13. Generate a report.
14. Inspect traceability.

Test cancellation, retries and recovery as well.

## Required failure scenarios

Verify behaviour when:

- ZIP is invalid.
- ZIP contains malicious paths.
- Repository is inaccessible.
- Private repository credentials are invalid.
- Project dependencies cannot install.
- Application cannot start.
- Required environment variables are missing.
- AI provider is unavailable.
- AI returns malformed output.
- Worker crashes.
- Browser hangs.
- API target times out.
- User cancels an execution.
- Database connection is interrupted.
- Duplicate jobs are submitted.
- Approval expires.
- A requirement changes after approval.
- Evidence cannot be stored.
- Resource budget is exhausted.
- Tests are flaky.
- A user attempts cross-workspace access.

For every failure, verify the correct state, error message, recovery behaviour and audit record.

---

# 17. REAL-WORLD ACCEPTANCE PROJECTS

Do not validate SoftwareTestPilot only against toy examples or mocked services.

Use controlled, authorized test projects representing realistic engineering scenarios.

Include:

### Scenario A: REST API application

- Multiple endpoints.
- Authentication.
- Input validation.
- Database operations.
- Positive and negative tests.
- Invalid requests.
- Boundary cases.
- Error responses.

### Scenario B: Full-stack web application

- Frontend routes.
- Forms.
- Backend integration.
- Authentication.
- CRUD operations.
- Browser navigation.
- UI assertions.
- Screenshots and traces.

### Scenario C: Defective application

Introduce known, controlled defects.

Verify that execution detects the failures and that Failure Analysis uses the actual evidence to investigate them.

### Scenario D: Difficult project

Use a project with:

- Multiple dependencies.
- Environment configuration.
- Multiple modules.
- Existing tests.
- Database setup.
- Startup requirements.

Verify that project discovery and setup handle limitations honestly.

### Scenario E: Changed application

Change a requirement or application version.

Verify impact analysis, test updates, regression execution and historical traceability.

Do not claim support for arbitrary project types. Clearly identify supported frameworks and limitations.

---

# 18. IMPLEMENTATION STRATEGY

Implement in dependency order.

Do not build disconnected screens before their underlying functionality exists.

Recommended order:

**Phase 0 — Reality audit and preservation**
- Repository inspection.
- Existing functionality verification.
- Screenshot inspection.
- Architecture and risk inventory.

**Phase 1 — Product foundation**
- Design system.
- Navigation.
- Authentication.
- Workspaces.
- Projects.
- Database integrity.

**Phase 2 — Real project intake**
- ZIP and GitHub import.
- Validation.
- Secure extraction.
- Project discovery.
- Environment preparation.

**Phase 3 — Agent foundation**
- Provider abstraction.
- Agent contracts.
- Structured output validation.
- Agent execution records.
- Orchestrator.
- Durable workflows.

**Phase 4 — Requirements and test design**
- Requirement Analyst.
- Requirement review.
- Test Design.
- Test Data.
- Traceability.
- Approval.

**Phase 5 — Real execution**
- API automation.
- Playwright browser automation.
- Isolated runners.
- Execution lifecycle.
- Evidence collection.

**Phase 6 — Failure intelligence**
- Failure classification.
- Evidence-based root cause investigation.
- Defect management.
- Regression analysis.

**Phase 7 — Quality intelligence**
- Reports.
- Coverage.
- Quality gates.
- Release readiness.
- Historical comparisons.

**Phase 8 — Production hardening**
- Security.
- Reliability.
- Performance.
- Concurrency.
- Observability.
- Backup and recovery.
- Deployment.
- Documentation.

Adjust the order when the existing architecture justifies it, but document dependency decisions.

Each phase must integrate with the existing product.

Do not leave features as disconnected modules.

---

# 19. DEFINITION OF DONE

A feature is not complete merely because code was written.

Every feature must satisfy:

- Implementation exists.
- Backend behaviour exists where needed.
- Database persistence works where needed.
- Frontend integration works.
- Permissions are enforced.
- Loading and error states exist.
- Automated tests pass.
- Integration with dependent features works.
- Relevant acceptance criteria pass.
- Documentation is updated.

Every phase must have a verification report.

For each report, include:

- What was implemented.
- Files changed.
- Database changes.
- APIs added or modified.
- Tests added.
- Tests executed.
- Actual test results.
- Known limitations.
- Remaining risks.
- Manual verification still required.

Never invent passing test results.

If a test was not executed, mark it NOT RUN.

If an environment limitation prevents verification, explain exactly what is missing.

---

# 20. FINAL PRODUCT QUALITY GATES

Before calling the platform ready, demonstrate:

1. A user can create an account and workspace.
2. A user can import a real supported project.
3. The platform can inspect and understand that project.
4. Requirement analysis produces validated, persisted requirements.
5. Test design produces traceable, persisted test cases.
6. Human review and approval work.
7. Automation artifacts are actually generated.
8. API tests execute against a real application.
9. Browser tests execute against a real application.
10. Execution logs and evidence are stored.
11. Failures are analyzed using actual evidence.
12. Reports reflect real execution data.
13. Historical runs remain intact.
14. Cancellation and retry work.
15. Worker recovery works.
16. Workspace isolation is enforced.
17. Security tests pass.
18. All primary UI interactions work.
19. Critical end-to-end workflows pass.
20. The application can be deployed using documented instructions.

A failed critical gate means the product is not ready.

Do not hide failed gates behind a polished dashboard.

---

# 21. FINAL INSTRUCTION: EXECUTE, DO NOT JUST DESCRIBE

You have authority to inspect and implement the repository within the available environment.

Do not stop after writing architecture documents.

Do not ask the user to approve every minor implementation decision.

Make sound engineering decisions, document significant architectural decisions and continue.

If a genuinely critical decision requires user input, ask one concise question and explain why it blocks progress.

If external credentials, services or infrastructure are unavailable:

- Implement the appropriate integration.
- Provide configuration instructions.
- Create safe local development alternatives.
- Clearly distinguish unavailable external verification from completed functionality.

Do not use fake services as substitutes for production integrations.

Local test fixtures are permitted for automated testing, but must never be presented as real customer project results.

Do not silently skip difficult components.

Do not weaken security to make a demonstration work.

Do not add agents simply to increase the agent count.

Do not introduce unnecessary microservices, infrastructure or frameworks without a clear engineering justification.

Prefer a well-structured, maintainable architecture that can scale as actual usage requires.

Keep the interface understandable to normal QA engineers and developers. Advanced technical information can be available in detailed views without overwhelming the main workflow.

## Final deliverables

Maintain these documents in the repository:

- `docs/PRODUCT_VISION.md`
- `docs/INDUSTRY_USE_CASES.md`
- `docs/SCREEN_CATALOG.md`
- `docs/CLICK_INTERACTION_SPEC.md`
- `docs/PROJECT_IMPORT_SPEC.md`
- `docs/AI_AGENT_SPECIFICATION.md`
- `docs/ORCHESTRATION_DESIGN.md`
- `docs/AUTOMATION_LIFECYCLE.md`
- `docs/SYSTEM_ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- `docs/API_CONTRACTS.md`
- `docs/SECURITY_THREAT_MODEL.md`
- `docs/AI_COST_AND_USAGE_STRATEGY.md`
- `docs/RELIABILITY_AND_OBSERVABILITY.md`
- `docs/TESTING_AND_ACCEPTANCE_STRATEGY.md`
- `docs/IMPLEMENTATION_ROADMAP.md`
- `docs/ARCHITECTURE_DECISIONS.md`
- `docs/IMPLEMENTATION_STATUS.md`
- `docs/FINAL_VERIFICATION_REPORT.md`

Keep documentation synchronized with the implementation. Documentation must never claim a feature exists when it does not.

## FINAL ACCEPTANCE STANDARD

SoftwareTestPilot must become a genuine software quality engineering platform, not a mock AI product.

The experience should be:

**Import a real project. Understand it. Analyze its requirements. Design its tests. Automate them. Execute them. Investigate failures. Collect evidence. Report quality.**

Every agent must have a real responsibility.

Every orchestration step must have real state and validated outputs.

Every execution result must come from an actual runner.

Every important interaction must work.

Every critical claim must be backed by verification.

Build the product to this standard. Start with the repository reality audit, then continue through implementation and verification until all achievable acceptance gates pass. Do not stop at planning.