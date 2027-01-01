# Detached evidence signatures

- Document ID: `IG-EVIDENCE-SIGN-001`
- Status: Local implementation and regression complete; hosted CI pending
- Standards: DSSE Protocol v1.0.2; in-toto Attestation Framework v1.2 / Statement v1
- Decision: [ADR-0028](../adr/ADR-0028-detached-evidence-signatures.md)

## 1. Scope and trust boundary

InferSeal supports detached signatures for exactly two artifact kinds: `gate-receipt` (receipt schema v1 or v2) and `capsule` (capsule manifest v1 or v2). Signing does not change the artifact bytes. A signature is stored as a separate DSSE JSON envelope sidecar. This layer authenticates the exact bytes and signer identity relative to a caller-supplied offline trust policy; it does not establish that the evidence claims are true, that a model is correct/accurate, or that a trusted time existed.

The base package remains dependency-free. The optional cryptographic runtime is `inferseal[signing]`, pinned to `cryptography==51.0.1`. Imports of cryptography are lazy and restricted to the signing feature.

## 2. DSSE envelope and in-toto Statement

The envelope contains exactly the structure defined by `dsse-envelope.v1.schema.json`:

```json
{
  "payloadType": "application/vnd.in-toto+json",
  "payload": "<base64-encoded exact in-toto Statement v1 bytes>",
  "signatures": [
    {"keyid": "sha256:<64 lowercase hex characters>", "sig": "<base64 Ed25519 signature>"}
  ]
}
```

The decoded `payload` is UTF-8 JSON for an in-toto Statement v1 validated by `in-toto-statement.v1.schema.json`. It is serialized once using InferSeal's deterministic canonical JSON byte encoder. The schema requires `_type` equal to `https://in-toto.io/Statement/v1`, exactly one subject, a digest containing only `sha256`, the InferSeal evidence `predicateType`, and an exact versioned predicate.

`payloadType` is case-sensitive and authenticated with the body. `keyid` is not authenticated and cannot establish trust. The DSSE signature is:

```text
Sign( PAE( UTF8(payloadType), exact_payload_bytes ) )
```

`PAE(type, body)` is the byte concatenation:

```text
DSSEv1 SP decimal_byte_length(type) SP type SP decimal_byte_length(body) SP body
```

Lengths are ASCII decimal byte counts, without leading zeros. There is no JSON canonicalization or whitespace normalization of the envelope body after signature creation. Standard and URL-safe base64 payload/signature encodings are accepted by the verifier. The verifier verifies and then passes the same in-memory payload bytes to the strict Statement parser; it must never re-read/re-decode the envelope to obtain a different payload buffer.

## 3. Statement subject and predicate

`subject` has exactly one object:

- `name`: `inferseal/gate-receipt` or `inferseal/capsule`; no local filename, directory or host path.
- `digest.sha256`: lowercase SHA-256 hex of the entire exact receipt/capsule byte stream.

`predicateType` is `https://github.com/DevSpecOps/inferseal/attestation/evidence/v1`.

The predicate contains:

- `artifactKind`: `gate-receipt` or `capsule`.
- `artifactSizeBytes`: exact byte count of the subject artifact.
- `artifactSchemaVersion`: receipt-v1/v2 or capsule-v1/v2 identifier validated from the artifact itself.
- `claimScope`: the constant `artifact-integrity-and-signer-authenticity-only`.
- `modelCorrectnessClaimed`, `accuracyClaimed`, `trustedTimeClaimed`: all `false`.

The verifier cross-checks `subject.name`, predicate kind, embedded artifact schema version, exact byte size and SHA-256 against the bytes read from the explicit artifact path. A mismatch fails before any parsed artifact is exposed to application logic.

## 4. Ed25519 and key IDs

Phase 14 v1 accepts Ed25519 only. Key IDs are `sha256:` followed by the lowercase hex SHA-256 fingerprint of the 32-byte raw Ed25519 public key. DSSE signature entries contain `keyid` and `sig`; the algorithm is not included in the envelope. It is selected by the trusted key record and must equal `ed25519`.

Private keys must be unencrypted or encrypted PKCS#8 PEM Ed25519 files; OpenSSH/SEC1/PKCS#1 containers are rejected. Encrypted PKCS#8 PEM is supported; the passphrase is obtained only by naming an environment variable. The signer may add 1–64 signatures to one envelope. The output envelope is written with exclusive creation; an existing sidecar is never overwritten.

## 5. Offline signature trust policy

The trust file is a strict `inferseal.signature-trust.v1` JSON document validated by `signature-trust.v1.schema.json`:

```json
{
  "schema_version": "inferseal.signature-trust.v1",
  "threshold": 2,
  "keys": [
    {
      "keyid": "sha256:<fingerprint>",
      "algorithm": "ed25519",
      "public_key": "<base64 raw 32-byte Ed25519 public key>",
      "status": "active",
      "artifact_kinds": ["gate-receipt", "capsule"]
    }
  ]
}
```

The caller explicitly chooses the trust file; it is not discovered from the envelope or downloaded. Trust records are limited to 64. Public keys are supplied as canonical padded standard base64 for exactly 32 raw Ed25519 bytes; the verifier decodes and re-fingerprints them, and the declared key ID must match. The encoded point must be canonical, non-identity and in the prime-order Ed25519 subgroup; malformed encodings and small-order points (including the all-zero key) are rejected before signature verification. Duplicate key IDs and duplicate public key bytes are rejected, even under different IDs. `status` is `active` or `revoked`; only active keys may count. `artifact_kinds` must be a non-empty subset of the two supported kinds.

`threshold` is an integer from 1 to 64. For the selected artifact kind, the threshold must be achievable by the distinct active keys authorized for that kind. Verification counts distinct trusted public key bytes, never signature entries or key ID strings. Repeated signatures from the same public key count once. Invalid signatures, unknown keys and revoked/unauthorized keys do not count. A signature's `keyid` may narrow candidate selection only; a `keyid` alone is never sufficient to trust a signature.

Revocation is only as current as the trust file supplied by the caller. There is no online revocation lookup, timestamp authority or claim about when a key became revoked.

## 6. Artifact validation and exact-byte rules

The signer reads the selected artifact once, under the receipt/capsule format byte limit, validates its existing internal integrity and schema from that same byte buffer, determines its schema version, and hashes the same bytes. The signature verifier reads the artifact once, parses the envelope once, verifies PAE signatures, checks the in-toto subject/predicate against the exact artifact byte string, then validates the receipt/capsule from that same buffer. It must not re-open the artifact between signature verification and internal validation.

Receipt v1/v2 retain existing canonical JSON and self-hash checks. Capsule v1/v2 retain existing ZIP/container/member/manifest/hash checks. Signatures do not replace these internal validations; both layers must pass.

Bounds: artifact limits reuse the existing receipt and capsule maximums; trust policy and envelope each have a 1 MiB maximum; each PEM key file has a 64 KiB maximum; trust records/signatures are limited to 64. File contents are read through a single opened regular-file descriptor with a `limit + 1` read cap, not an unbounded whole-file read; POSIX private-key symlinks are rejected at open time and owner-only mode bits are checked on that same descriptor. Base64 accepts standard or URL-safe alphabets with canonical optional padding and rejects mixed alphabets, excessive padding and non-canonical pad bits. Trust public keys additionally require canonical padded standard base64 and mathematical Ed25519 point validation against the prime-order subgroup. Duplicate JSON object keys, non-finite numbers, invalid UTF-8, malformed base64, unknown fields in the DSSE envelope/trust policy/trust-key records/InferSeal predicate, unknown artifact types, unsupported algorithms, mismatched sizes/digests and invalid DSSE payload types fail closed. The in-toto Statement retains its standard extensible top-level and subject attributes while the verifier requires the supported `_type`, exactly one expected subject with a SHA-256 digest, and the exact InferSeal predicate.

## 7. CLI and Python API

Implemented CLI:

```text
inferseal sign --artifact PATH --artifact-kind gate-receipt|capsule \
  --private-key PEM [--private-key PEM ...] --out SIDEcar.dsse.json \
  [--password-env ENV_NAME] [--format human|json]

inferseal verify-signature --artifact PATH --artifact-kind gate-receipt|capsule \
  --signature SIDEcar.dsse.json --trust-policy TRUST.json [--format human|json]
```

`--private-key` is repeatable and accepts 1–64 keys. The optional environment-variable flag selects the PEM passphrase source; a password literal is never accepted on the command line. The signer rejects private-key symlinks/non-regular files, compares the opened descriptor identity with the non-following path metadata to detect path substitution, and bounds reads from the opened file descriptor. On POSIX, the signer also rejects group/world-accessible private-key permission bits. The Python API provides typed signing/verification entry points over explicit artifact/key/trust paths and safe verification result dataclasses. Existing `verify`, receipt, capsule, CLI v1 and root API signatures remain unchanged.

## 8. Platform and dependency support

`[project].dependencies` remains `[]`. `[project.optional-dependencies].signing` contains only `cryptography==51.0.1`; `requirements-signing.lock` is independently hash-pinned and audited. Mandatory optional-signing matrix: Linux x86_64, Linux ARM64, Windows x86_64 and Windows ARM64 × CPython 3.11–3.15 (20 jobs). macOS ARM64 has a published wheel and is checked in a separate manually dispatched 5-version lane. macOS Intel x86_64 is not supported by this optional extra for the pinned release because there is no corresponding published wheel; this has no effect on InferSeal base/REST/gRPC platform support.

## 9. Explicit non-goals

No KMS/cloud integration, PKCS#11, hardware token, transparency log, automatic key lookup, online trust root, remote trust policy, revocation oracle, trusted timestamp, signing daemon, key rotation service or key generation command is provided in Phase 14. Private key protection, distribution of trust roots and revocation freshness remain operator responsibilities.
