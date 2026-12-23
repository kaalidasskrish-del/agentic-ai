# Orchestration Design

## Responsibility split

Temporal workflows own durable sequencing, status transitions, timers, retry policy, cancellation,
and human approval waits. Activities own side effects. Deterministic application services validate
rules and persist records. Agents perform bounded reasoning and return typed output.

An agent receives only the context required for one task. It has no Temporal client, database
session, artifact credentials, or executor credentials. A workflow activity validates the agent
output and decides whether a deterministic service may persist it.

## Worker communication

The API starts or signals workflows through the Temporal client. Workers poll named task queues;
they are never invoked directly by the browser or API over an ad hoc internal HTTP endpoint.
Large payloads are passed by immutable artifact key and checksum, not through Temporal history.

The initial queue is `softwaretestpilot-platform`. Task 001 registers only
`PlatformProbeWorkflow`, a deterministic operational connectivity probe. Product workflows and
activities are intentionally absent.

Future task queues will separate orchestration, agent-provider calls, and executor submission when
their scaling or credential profiles diverge. Queue names are configuration, and workflow IDs will
be stable business keys to prevent duplicate starts.

## Reliability rules

- Activities are idempotent and receive stable operation IDs.
- Retryable provider and infrastructure failures are distinguished from validation failures.
- Timeouts include schedule-to-start, start-to-close, and heartbeat where applicable.
- Cancellation is propagated to activities and execution containers.
- Workflow inputs and outputs are versioned data contracts.
- Workflow code avoids wall-clock, random, network, filesystem, and database access; it uses
  Temporal deterministic APIs.
- Changes to live workflows use patching/versioning and replay tests before deployment.

## Projection consistency

Temporal is authoritative while a workflow is active. Query-oriented run status in PostgreSQL is
an activity-maintained projection and may lag briefly. UI responses should expose update times;
repair jobs can rebuild projections from workflow queries or event-derived records without
inventing transitions.
