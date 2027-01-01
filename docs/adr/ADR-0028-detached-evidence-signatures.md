# ADR-0028: Detached DSSE/in-toto signatures for evidence artifacts

- Status: Accepted for Phase 14 implementation
- Date: 2027-01-01
- Scope: gate receipts and deterministic replay capsules

## Context

InferSeal gate receipts and replay capsules already carry SHA-256 integrity information. A self-hash detects accidental or malicious modification only when compared against a trusted expected digest; it does not identify an author or establish trust in the producer. Phase 14 adds a portable detached signature layer while preserving every existing receipt/capsule byte format and v1 schema.

The chosen standards are DSSE Protocol v1.0.2 and the in-toto Attestation Framework v1.2 / Statement v1. DSSE signs the exact serialized body and payload type through Pre-Authentication Encoding (PAE). Its key identifier is unauthenticated metadata only. Multi-signature verification counts unique trusted public keys, not signature entries. The in-toto Statement binds one subject artifact digest to a typed predicate. See [Detached Signatures Specification](../specifications/DETACHED_SIGNATURES.md).

## Decisions

1. **Standards and payload type.** Use the recommended DSSE JSON envelope and in-toto Statement v1. `payloadType` is exactly `application/vnd.in-toto+json`; `_type` is `https://in-toto.io/Statement/v1`; `predicateType` is `https://github.com/DevSpecOps/inferseal/attestation/evidence/v1`. The in-toto predicate uses a Phase 14 versioned InferSeal evidence descriptor.
2. **Artifact subjects.** One envelope authenticates exactly one gate receipt or one capsule. The subject name is a stable logical identifier (`inferseal/gate-receipt` or `inferseal/capsule`), never a local filesystem path. `subject.digest.sha256` is SHA-256 over the exact artifact bytes. The authenticated predicate repeats the byte size and identifies artifact kind/schema version; the verifier rejects any inconsistency.
3. **Exact-byte verification.** The signer reads a bounded artifact byte string once, validates the receipt/capsule from that same byte string, and hashes those exact bytes. The verifier decodes the DSSE body once, verifies signatures over PAE of the original decoded bytes, then parses that same in-memory buffer and compares its subject digest/size with the exact bounded artifact bytes. The verified artifact is then validated from the same buffer; no reopen/re-read/TOCTOU path is allowed.
4. **Signature algorithm.** Phase 14 v1 supports Ed25519 only, through the optional `cryptography==51.0.1` dependency. The algorithm is selected by trusted key policy and is not placed in the DSSE signature object. Unknown algorithms fail closed. No RSA/ECDSA fallback or algorithm negotiation is introduced.
5. **Detached sidecar.** `sign` writes a DSSE envelope to a separate sidecar file using exclusive creation. Receipt/capsule files and their v1 schemas are never modified. The sidecar writer must not overwrite an existing destination.
6. **Optional dependency.** Add only `inferseal[signing] = ["cryptography==51.0.1"]`. The base `dependencies=[]` and REST/gRPC non-signing import paths remain free of cryptography imports. A missing extra produces a clear `UnsupportedCapabilityError` with the install command. The signing runtime lock is separate, hash-pinned and separately audited.
7. **Offline trust.** Verification requires an explicitly supplied `inferseal.signature-trust.v1` document. It contains Ed25519 public keys, artifact-kind authorization, active/revoked status, and a threshold. It is the caller's trust root; the envelope cannot introduce or trust a key. No network/key discovery/KMS/transparency service is contacted.
8. **Key identifiers and uniqueness.** `keyid` is the canonical `sha256:<hex>` fingerprint of the 32-byte raw Ed25519 public key. It is a selection hint, never a trust decision. The verifier checks the fingerprint against the supplied trust store, validates that the public key is a canonical non-identity point in the prime-order Ed25519 subgroup (rejecting small-order points), and cryptographically verifies signatures. Duplicate key IDs or duplicate public key material in the trust store are rejected. Threshold counting uses the set of unique trusted public key bytes; repeated signatures from one key count once.
9. **Multi-signatures and thresholds.** A signing request may include 1–64 private keys. An envelope may contain up to 64 signatures. Verification accepts a signature only when it verifies under an active, artifact-authorized key from the supplied trust policy. Invalid/unknown/untrusted signatures do not count; verification succeeds only when the configured threshold of distinct trusted public keys is reached. The threshold must be satisfiable by the active keys authorized for the specific artifact kind.
10. **Revocation boundary.** A key with `status="revoked"` in the supplied trust policy never counts. This is an offline policy snapshot, not an online revocation service or proof of when revocation occurred. No trusted timestamp, expiry or historical-validity claim is made.
11. **Private-key handling.** Private keys remain user-managed PEM PKCS#8 Ed25519 files (OpenSSH/SEC1/PKCS#1 containers are rejected); encrypted keys may be unlocked only through a named environment variable, never a literal command-line password. Bounded single-descriptor regular-file reads and safe output diagnostics are mandatory. The opened private-key descriptor is checked against non-following path metadata to detect path substitution; symlinks/non-regular files are rejected and POSIX group/world permission bits must be clear. Private key bytes, passphrases and secret paths never appear in JSON reports, logs, receipts, envelopes or trust documents.
12. **Claims boundary.** The predicate states `artifact-integrity-and-signer-authenticity-only`; it explicitly makes no model correctness, accuracy, inference-server health, trusted-time or universal security claim. Cryptographic validity is distinct from whether the caller's trust policy is appropriate.
13. **Platform support.** The signing extra has a separately defined 20-cell mandatory platform/interpreter matrix: Linux x86_64, Linux ARM64, Windows x86_64 and Windows ARM64 × CPython 3.11–3.15. macOS ARM64 is an additional manually dispatched 5-version lane. macOS Intel x86_64 is excluded for this optional extra while the pinned cryptography release provides no compatible Intel wheel and upstream does not list Intel macOS among tested platforms. This does not change the base package 25-cell matrix, the gRPC 20-cell matrix or the Apple Silicon release exception.
14. **No bundled key management.** Phase 14 does not add a remote signer, key-generation daemon, key storage, cloud KMS, key discovery, transparency log, policy download or revocation oracle. It provides file-based Ed25519 signing and verification against caller-supplied public key material in an explicit offline trust file only; public-key generation, storage and export remain operator-managed.

## Consequences

- The original gate receipt and capsule byte streams remain independently verifiable with their existing integrity rules. Signatures are optional detached statements layered on top.
- DSSE interoperability is based on exact PAE bytes and in-toto Statement v1 rather than a custom signed JSON object.
- Users must protect private key files and distribute the trust policy through their own trusted channel.
- A valid signature proves that an accepted key signed an attestation about the exact artifact digest; it does not prove that the artifact's claims are true or that the signer is trusted outside the supplied policy.
- Base users pay no dependency cost unless they explicitly install `inferseal[signing]`.

## Verification obligations

- DSSE PAE known vectors; independent Ed25519 verification of emitted envelopes; in-toto Statement/payload-type compatibility.
- Receipt v1/v2 and capsule v1/v2 signing/verification; one-byte tamper rejection; exact size/digest binding; no artifact re-read between verification and parsing.
- Trust policy schema and strict parsing; duplicate keys; invalid/small-order/non-canonical Ed25519 points; unknown/revoked key; wrong artifact-kind; unknown algorithm; malformed base64/URL-safe base64; invalid signatures; duplicate signer counting; thresholds 1..n.
- Encrypted/unencrypted PEM handling; bad passphrase; unsupported key type; private-key symlink/path-substitution/permission tests; no secret leakage; sidecar exclusive creation.
- Base install without cryptography, optional signing clean install, separate hash-lock audit, mandatory 20-cell signing matrix and manual macOS ARM64 lane.
