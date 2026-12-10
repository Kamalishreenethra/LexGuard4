# LexGuard 4.0 / architecture and engineering decisions

## Implemented single-node architecture
```mermaid
flowchart TD
  U[Browser dashboard] -->|same-origin HTTPS in hosted deployment| G[FastAPI guard: auth, size and rate limits]
  G --> Q[Bounded execution: two slots]
  Q --> A[Language analysis]
  Q --> R[Evidence retrieval]
  Q --> V[Quote verification]
  Q --> C[Claim comparison]
  A --> H[Rules + evidence offsets]
  A --> L[TF-IDF and logistic regression]
  A --> M[Optional local DeBERTa NLI]
  C --> M
  R -->|consented claim; fixed URL| W[Wikimedia REST API]
  V -->|page ID; fixed URL| W2[MediaWiki Action API]
  R --> M
  Q --> D[(SQLite operation metadata)]
  G --> U
  T[Train / held-out synthetic dataset] --> L
  T --> E[Evaluation script and CI artifact]
```

### Architectural decisions
- Modular monolith first: one deployable, no unnecessary network hops. The baseline always runs; contextual transformer is opt-in and local-only. On failure or low margin, abstain rather than fabricate a result. Direct NLI uses evidence as premise and claim as hypothesis. Both model scores and lexical scores are uncalibrated. Character/token truncation can drop relevant context.
- Evidence search retrieves up to three Wikipedia excerpts, with source URL, ID, timestamp and hash. A 5-minute/128-key process-local cache limits repeated searches. Quote verification checks the current article lead and returns revision metadata; it does not check cited primary literature or exact archival revision content. No arbitrary URL fetching. Wikipedia is a discovery source, not authority on every subject.
- Synchronous operations with two bounded execution slots; single Uvicorn worker. 30 requests/minute per observed peer IP, bounded map, 32 KiB request cap, 12k text cap, response size limits and upstream timeouts. The app does not trust forwarded IP headers; behind a proxy clients may share a rate bucket. No total deadline across all requests or distributed quota yet.
- Optional single-operator bearer token, constant-time comparison, fail-closed default; explicit public demo mode. No multi-tenant account system, RBAC, SSO or session cookies. CSP and text-node DOM rendering. Never commit a key. Use TLS in hosted mode. No raw text stored in SQLite; 7-day metadata retention is enforced on successful operations, not by background scheduler. Reverse proxy logs, infrastructure logs and browser downloads need separate controls.
- Performance view reports browser-session request latency and server-side operation counts/mean/p50/p95/max from at most the newest 5,000 audit records. These are observed measurements, not SLOs. Process-local model and evidence caches are not shared across workers.
- SQLite is sufficient for a low-volume, single-worker demo. Health endpoint is liveness only; configured transformer is not necessarily ready. Deployment secrets and model weights are external. Dependency pins are not a full transitive lock or security audit.

## AWS target architecture (design, not deployed)
```mermaid
flowchart LR
  B[Browser] --> CF[CloudFront + WAF]
  CF --> ALB[Application Load Balancer]
  ALB --> API[ECS Fargate API tasks]
  API --> COG[Cognito / OIDC validation]
  API --> REDIS[ElastiCache quotas and cache]
  API --> DB[(RDS PostgreSQL metadata)]
  API --> SQS[SQS bounded inference jobs]
  SQS --> WORK[ECS model workers or SageMaker endpoint]
  WORK --> S3[S3 versioned model artifacts]
  API --> NAT[Controlled outbound egress]
  NAT --> W[Approved evidence APIs]
  API --> OBS[CloudWatch metrics and alarms]
  WORK --> OBS
  CI[GitHub Actions with AWS OIDC] --> ECR[ECR image registry]
  ECR --> API
  ECR --> WORK
```

Migration: replace SQLite with PostgreSQL migrations; move rate limits to Redis; separate model workers when latency requires it; add queue visibility timeout, DLQ, idempotency keys, retry budgets, cancellation, model hash verification, signed images, secrets manager, workload IAM roles, private subnets, backups, tracing and canary rollout. Keep synchronous baseline available if the queue is overloaded. Add privacy review and deletion controls before storing user content. This infrastructure is NOT supplied as working IaC and would incur AWS charges; do not assume a free tier covers it.

## Research and interview questions
- Why not truth classification? Text cues and textual entailment are not external factual verification.
- How do you avoid evaluation leakage? Source-based splits and a frozen independent test set; current synthetic data is only a smoke benchmark.
- How do you scale? Measure latency, memory, throughput and errors first; split model serving only when justified.
- How do you prevent SSRF and prompt injection? Fixed outbound origins, no redirects, no arbitrary URLs, no tool-executing LLM. Untrusted excerpt is rendered as text. Egress firewall is still desirable.
- Define SLOs only after representative load testing. Track p50/p95 latency, 429/503 rates, coverage, upstream error rates and model abstention. Current dashboard shows request counts and means, not production SLO compliance.
