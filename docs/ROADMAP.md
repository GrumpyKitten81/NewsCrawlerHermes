# Implementation and Remaining Acceptance

The application code for P0–P7 is implemented. Approval on real target systems
depends on available hardware, services and a manually evaluated dataset.

| Phase | Implemented | Still Requires Separate Acceptance |
| --- | --- | --- |
| P0 Inference Proof | Explicit key sources, doctor, models and JSON-Completion | 100 real manually evaluated articles, quality and p95 benchmark |
| P1 Persistence | Configuration, CLI, article versions, SQLite schema, OS locks, status | Long-term operation on each target platform |
| P2 Sources | Generic RSS/Atom/HTML parsers, private plugins and neutral templates | Individual source configuration and structural changes |
| P3 Evaluation | Shared Strata adapter, batching, ID/type contracts, resumption | Domain precision/recall against reference set |
| P4 Output | Persistent snapshots, HTML/Markdown/JSON, SMTP outbox and retry | Real SMTP delivery with approved test recipient |
| P5 Service | Persistent slots, DST, catch-up, stop/timeout and heartbeat | Reboot, sleep/wake and Strata availability before login per OS |
| P6 Hermes | Skill, standalone wrapper and script generator | Real cron run in deliberately activated operator configuration |
| P7 Delivery | Wheel, bundles, service generator, historical imports, backup/restore | Windows/Linux bundle and service installation, signing as needed |

Current proofs are available in [VALIDATION.md](VALIDATION.md). The original
[concept](concept/IMPLEMENTATION_PLAN_LOCAL_APP.md) is preserved in English; its original is in Git history. A web interface,
multi-user support and full-text crawling continue to belong to optional extensions.

OpenRouter is implemented as an explicit cloud opt-in via the same core (Issue #6).
A synthetic live run is documented in the validation report. Further
cloud providers as well as Claude/Codex CLI as a backend are separate extensions.
