# InferSeal Product Principles

- Document ID: IG-PRODUCT-PRINCIPLES-001
- Version: 1.0.0
- Status: Owner-directed principles

1. **Trust is an evidence claim.** Every result states what was tested, how it was tested and what remains unknown.
2. **Fail closed.** Missing, malformed, incomplete or unsupported mandatory evidence never becomes PASS.
3. **Local-first by default.** Core workflows work without a hosted service, telemetry or account.
4. **Offline verification is a first-class capability.** Evidence should remain verifiable after the original CI job and network are unavailable.
5. **Bound every operation.** Requests, bytes, cases, attempts, time and retained data have explicit ceilings.
6. **No hidden side effects.** Validation/explain commands are offline; network calls are explicit; inference POSTs are not retried automatically.
7. **No arbitrary code execution.** Configurations and plans are declarative data, not Python, shell or plugin programs.
8. **Separate domain semantics from transport.** REST JSON, REST binary and gRPC adapters must not change policy or comparison meaning.
9. **Version persisted contracts.** Unknown major formats fail closed; migration is explicit, offline, deterministic and non-destructive.
10. **Protect user data.** Credentials and raw tensor values are excluded from diagnostics/evidence by default; export is deliberate.
11. **Measure non-functional claims.** Security, portability, reliability, installability and performance each need repeatable validation evidence.
12. **Prefer boring, inspectable mechanisms.** Standard formats and small explicit contracts are preferred over bespoke protocols or opaque services.
13. **Compatibility is a product feature.** Published 1.x contracts remain immutable for their support line; 2.0 changes are deliberate and documented.
14. **No roadmap theater.** Dates, release labels and candidate features are not commitments unless they have an owner-approved scope, dependencies and acceptance tests.
15. **Quality outranks calendar pressure.** An incomplete release moves; its acceptance bar is not quietly reduced.
