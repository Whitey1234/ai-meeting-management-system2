# Evaluation report

No labeled invoice dataset is currently included in this repository, so extraction accuracy, invoice-level accuracy, success/failure rates, and validation detection metrics have **not been measured**. No metric is estimated or fabricated.

Run `python ai-service/evaluate.py --dataset path\to\labeled.jsonl` after assembling a labeled JSONL set. Each line must contain `text` and `expected` objects with invoice fields. The script reports field-level exact-match accuracy, invoice exact-match accuracy, extraction elapsed time, successes/failures, and true/false validation findings. It does not call Gemini unless `--use-gemini` is explicitly passed; prefer the mock/extractor interface for repeatable offline measurements.

The current automated tests verify deterministic parsing, validation, and API behavior with local fixtures and mocks. Those tests are functional checks, not an extraction accuracy study.
