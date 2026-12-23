# Product Vision

SoftwareTestPilot is an industrial software quality engineering platform that turns an explicit
test intent into traceable, repeatable work. It will coordinate bounded AI reasoning with
deterministic test generation, execution, evidence collection, and review.

## Product principles

- Evidence is more important than plausible prose. A result must be linked to inputs, execution
  metadata, logs, and artifacts.
- AI recommends or produces bounded outputs; it does not own durable workflow state.
- Temporal is the source of truth for in-flight orchestration. PostgreSQL is the source of truth
  for product records and durable projections.
- Customer code is untrusted. It is stored as an artifact and executed only in isolated execution
  containers, never in the API process.
- Human review points and policy gates will be explicit workflow states, not UI-only conventions.
- The product will expose only capabilities that have real persistence and execution paths.

## Foundation scope

Task 001 supplies the web shell, API conventions, persistence and migration plumbing, a Temporal
worker boundary, shared contracts, S3-compatible artifact storage, and local infrastructure. It
does not create projects, test plans, agents, runs, or synthetic dashboard data.

## Initial success criteria

The foundation is successful when a developer can validate configuration, start PostgreSQL,
Temporal, and the S3-compatible local artifact store, migrate the database, run the API and worker,
open the responsive web shell,
and execute automated checks from a clean checkout.
