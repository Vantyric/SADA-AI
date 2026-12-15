# SADA-IQ paired cloud evaluation

The planner performs no inference. Use the same speaker-disjoint inventory described in the [dataset card](../DATASET-CARD.md), plus a checked reference per WAV and permission for transfers to both providers. Keep the encrypted dataset outside the checkout. The custodian verifies the original consent instruments, their restrictions, source provenance, retention terms and the fit between this study and the billing project. This program validates the supplied metadata and does not inspect the original consent instruments.

## Files in the protected directory

| File | Format |
|---|---|
| `inventory.jsonl` | Existing SADA-IQ inventory with train, validation and test, participant-disjoint and source-disjoint. |
| `references.json` | Maps each sample ID to its independently checked reference transcript. |
| `<sample_id>.wav` | Mono PCM16 at 16 kHz, from 0.25–30 seconds. Preserve the bytes throughout evaluation. |
| `cloud-permissions.json` | Maps sample ID to a record with `consent_id`, `sha256`, `purpose`, `providers`, and ISO date `expires`. Purpose must be `cloud_speech_evaluation` and providers must contain `openai` and `gemini`. Consent ID and hash must match the inventory; expiry cannot exceed the underlying consent expiry. |

```sh
# Read metadata and compute request counts and reservation. No upload.
.venv/bin/python -m benchmarks.hybrid /path/to/protected-corpus --custodian-cleared

# With paid Gemini project, both keys, cloud enabled and the exact quote approved.
.venv/bin/python -m benchmarks.hybrid /path/to/protected-corpus \
  --custodian-cleared --split test --frozen --execute \
  --approved-micro-usd APPROVED_INTEGER_AMOUNT
```

Validation is the default split. Choose profiles and whether to allow a second cloud provider on validation. Freeze the scoring, corpus and `--compare-on-conflict` selection before the final test. Keep participant-linked metrics and free text with the custodian. The runner writes only an aggregate report to ignored `private/hybrid/comparison.json`. At least three distinct speakers are required before this aggregate is shown in the browser. A benchmark that exhausts caps aborts and leaves the usage recorded. Avoid rerunning uploads until the used request count and cost are reviewed. Hardware, connectivity, account eligibility and model changes must be listed alongside a comparison.

The two paid arms receive identical WAV bytes once each. Hybrid timing sums measured components selected during replay. It estimates how often one or two providers would be called in real use and incurs no additional calls. The automatic semantic metric evaluates only transcripts whose reference belongs to a matched SADA rule and compares the expected normalized simplified text and rule. Have dialect reviewers evaluate the open-ended cases for a stronger general claim. Report both the size of the supported-rule subset and the complete sample size so a high subset score cannot substitute for evidence on natural conversation.
