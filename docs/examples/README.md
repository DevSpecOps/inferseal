# InferSeal input examples

- [`target.json`](target.json) — local loopback target configuration. Remote targets must use HTTPS.
- [`policy.json`](policy.json) — a non-empty example release policy. The check IDs are illustrative until the corresponding protocol/application checks are implemented.
- [`golden.jsonl`](golden.jsonl) — a versioned JSONL header plus one synthetic tensor test case. The expected output is an example, not a prediction InferSeal generates.

All example values are synthetic. Replace endpoint, model and test-vector values with reviewed values from the system under test. Never place credential values in these files.


## Optional KServe V2 gRPC target (Phase 13 development line)

- [`target-grpc.json`](target-grpc.json) — explicit `inferseal.target.v3` target for the opt-in `inferseal[grpc]` extra. It uses HTTPS, an explicit port and no embedded credentials. See [the gRPC transport specification](../specifications/KServe_V2_GRPC.md) before configuring CA or mTLS paths.


## Offline signing trust policy (Phase 14 development line)

- [`signature-trust.json`](signature-trust.json) — synthetic public-only Ed25519 trust policy for DSSE/in-toto signatures. Its valid public key has no corresponding private key in the repository; replace it with public keys distributed through an independently trusted channel. No private key or passphrase belongs in this file.
