# Contributing

Thank you for helping small organizations audit their AI.

## Setup
```bash
git clone https://github.com/<wairimukimm>/trust-ledger
cd trust-ledger
python -m unittest discover -s tests -v
python -m trustledger demo --open
```
No dependencies to install. The project uses the Python standard library only.

## Ways to help
- **Test sets:** add probe sets or languages in `trustledger/probes/`. Native speakers who can review questions and expected facts are especially welcome.
- **Rules:** propose a rule with a plain-language `title`, `why` and `fix`. Add a test.
- **Vendor adapters:** the proxy and probe runner support OpenAI-compatible and Anthropic APIs. Add others behind the same interface.
- **Spec feedback:** open an issue before proposing schema changes.

## Principles
Local first. Hashes not payloads. Plain language. No new dependencies without discussion.
