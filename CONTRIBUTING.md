# Contributing

1. Open a focused issue or pull request with the problem, expected behavior and a synthetic reproduction.
2. Keep Python standard-library-only and maintain the offline, no-side-effect boundary.
3. Add regression tests for changes, especially ambiguous data, duplicate records and unknown or missing evidence.
4. Run `python3 -m unittest discover -s tests -v` before submitting.
5. Never include real payment, click, account, staff or customer identifiers; no secrets, logs or provider exports.

Prefer explicit failure or a held result to guessing. Discuss any proposed live integration separately; this project intentionally accepts synthetic input only.
