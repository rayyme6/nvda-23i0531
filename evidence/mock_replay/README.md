# Mock replay evidence

These records came from `tests/test_agent.py` with a local HTTPX mock, roll number `test-roll`, and session `local-mock`. They use development bars and controlled test conditions. No instructor endpoint was contacted.

- `accepted_once/` records one prediction receipt and the operational evidence receipts after duplicate polls.
- `receipt_recovery/` records a transport timeout followed by a restart and an HTTP 200 receipt for the identical prediction payload.
- `invalid_data/` records the invalid-volume abstention, the validation failure and the evidence receipts.
- `ci_adaptation.txt` records the measured distribution shift and the two CI test cases that trained, promoted or rejected an MLflow candidate and verified the actual serving version.

To reproduce full case directories with raw snapshots and model files, run `python -m pytest -q tests/test_agent.py --basetemp /tmp/nvda-replay-evidence` with a fresh temporary path. The committed samples retain the original log lines and artifact references from that run. Actual graded replay records will be stored on the persistent Compose evidence volume.
