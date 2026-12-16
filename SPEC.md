# Trust Ledger Spec v0.1 (draft)

The spec is the product. Any tool can implement it. The reference implementation is this repository.

## Records

JSON Schemas live in [`trustledger/spec/`](trustledger/spec). All use JSON Schema draft 2020-12.

| Record | Purpose |
|---|---|
| `event` | One observed AI action: who, what resource, what data class, where it went, hash of payload, detected data types |
| `probe_set` | A versioned set of fixed questions with the facts a correct answer must contain |
| `probe_result` | One answer from one model at one time |
| `finding` | A rule result in plain language: why it matters and how to fix it |
| `audit_run` | A scored audit with findings, metrics and tool version |
| `signal` | An anonymous drift signal for the registry |

## Rules

- **Hashes, not payloads.** Events carry a SHA-256 of the payload and the list of detected data types. Raw prompts are never part of an event.
- **Plain language.** Every finding has `title`, `why` and `fix` written for a non-technical manager.
- **Rule IDs are stable.** `ACCESS-001`, `PRIV-001`, `DRIFT-001`, `LANG-001` and so on. Meanings never change within a major version.
- **Signals carry no content.** Vendor, model, ISO week, similarity score, probe set ID, anonymous token.

## Conformance levels

1. **Level 1:** produces valid `event` records.
2. **Level 2:** runs the four checks and produces valid `finding` and `audit_run` records.
3. **Level 3:** shares valid `signal` records with a registry.

## Versioning

Semantic versioning. Additive changes bump the minor version. Breaking changes bump the major version and are listed in the changelog below.

### Changelog
- **0.1:** first draft.
