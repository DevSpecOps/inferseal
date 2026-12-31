# ADR-0002: KServe V2 HTTP/REST as Initial Protocol

- Status: ACCEPTED
- Decision date: 2026-12-31

## Context

InferSeal needs a framework-independent interface to inspect readiness/metadata and submit inference requests. The product should avoid bespoke framework clients.

## Decision

Implement the JSON-over-HTTP portion of Open Inference Protocol V2 (KServe V2) first. Use its standard server health, server metadata, model readiness, model metadata and inference endpoints. gRPC, binary tensor transport and server-specific extension behavior are deferred.

## Consequences

- The first protocol adapter has a clear upstream specification.
- The domain core stays serving-framework independent.
- MVP support is limited to V2 REST JSON and an explicitly documented datatype profile.
- Upstream protocol changes require a forward-compatibility review before each major release.
