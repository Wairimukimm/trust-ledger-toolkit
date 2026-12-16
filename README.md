<div align="center">

# ◈ Trust Ledger

**Make AI auditable for organizations that cannot afford AI governance teams.**

Open source · Apache-2.0 · Python standard library only · Everything runs locally

</div>

Small clinics, NGOs and schools are adopting AI agents that can read emails, records and documents. Trust Ledger lets them check, without hiring auditors:

- What data do our AI agents access, and where does it go?
- Did the vendor silently change the model?
- Is personal data leaving the building?
- Does the AI work as well in our local language as in English?

Results arrive as a plain-language report, a score over time, and a public transparency notice for reception or a website.

## Try it in 30 seconds

```bash
git clone https://github.com/<your-username>/trust-ledger
cd trust-ledger
python -m trustledger demo --open
```

The demo audits a fictional clinic, applies fixes, and writes two reports: before (**Act now**, 26/100) and after (**Low concern**, 100/100).

Sample reports: [before](docs/sample-report-before.html) and [after](docs/sample-report-after.html). Download and open in a browser.

## How it works

```
AI agent / app ──► Trust Ledger proxy ──► AI vendor API
                        │  (hashes + detected data types only)
                        ▼
                local SQLite store ◄── probe runner (fixed questions on a schedule)
                        │
                        ▼
                  audit engine (rules)
              ┌─────────┼──────────────┐
              ▼         ▼              ▼
          findings   HTML report   score history ──► registry (opt-in, anonymous)
```

Four checks: **agent access**, **privacy**, **model changes**, **language reliability**.

## Commands

| Command | What it does |
|---|---|
| `trustledger init` | create config and local database |
| `trustledger demo` | run the fictional clinic demo and write reports |
| `trustledger ingest log.json` | load events. Raw payloads are hashed and discarded |
| `trustledger probe --set all --vendor openai --model <model>` | run open probe sets (`--mock stable` works offline) |
| `trustledger audit` | run all checks and save the result |
| `trustledger report --open` | write the HTML report |
| `trustledger history` | score over time |
| `trustledger scan notes.txt` | find personal data (Kenyan phones, IDs, KRA PINs, M-Pesa refs, cards, keys) |
| `trustledger proxy` | local audit proxy for OpenAI-compatible and Anthropic APIs |
| `trustledger registry serve` / `sync` | run or use the anonymous drift registry |

### Use the proxy
```bash
trustledger init && trustledger proxy
# In your agent, change the base URL to http://127.0.0.1:8787/openai (or /anthropic)
# and send headers: X-TrustLedger-Agent: "Intake Assistant", X-TrustLedger-Class: sensitive
```
Streaming responses are passed through whole in v0.1.

## Privacy by design
- Only SHA-256 hashes and detected data *types* are stored. Never raw prompts.
- No network calls from the audit engine. Only the probe runner and the opt-in registry client use the network.
- Registry signals contain no content: vendor, model, week, similarity score, anonymous token. An alert needs **3 distinct organizations**.

## Open spec
Records and rules are defined in [SPEC.md](SPEC.md) with JSON Schemas in `trustledger/spec/`. Anyone can implement them.

## Roadmap
- [x] Spec v0.1 · core engine · CLI · proxy · history · registry server
- [ ] Pilots with partner organizations to tune thresholds
- [ ] Community-reviewed test sets in more languages
- [ ] Embedding-based similarity
- [ ] Streaming support in the proxy
- [ ] Registry hosting and governance by an advisory circle

## Status
Early prototype. Findings are indicators for review by a person, not certification.

## Licence
Apache-2.0. See [LICENSE](LICENSE).
