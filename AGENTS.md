# DBZ ROM PC

Work in this repository. The live Cargo workspace is `engine/`. A separate `buus-fury-decomp/` checkout, if present, is an ignored upstream reference. Keep private inputs, profiles, captures and build tools local.

## Iterations and GitHub

The owner requested that each completed iteration be pushed to [eshomali/dbz-rom-pc](https://github.com/eshomali/dbz-rom-pc). For each coherent change, inspect status, run the relevant checks, review the staged names and diff, commit the intended changes and push to the configured branch on origin. The primary branch is `main`. Verify the remote branch matches the commit. Report any failed check or push accurately. Never force-push or discard unrelated changes. Later explicit user instructions take precedence.

Treat this as a public repository. Publish source, documentation, synthetic fixtures and button-input scripts. Keep ROMs, extracted content, derivative media, game text dumps, saves, replay files, local reports, personal paths, credentials and build outputs out of Git. Never upload user content to run tests. Preserve attribution for upstream source.

## Verification

- After changes to Windows, game logic or loading, run `pwsh -NoProfile -File .\Build-Windows.ps1 -Test` on Windows. Run focused tests for affected crates.
- With locally installed content, run `python -B tests/regression.py` for the stock campaign, save, two load paths and battle. Use isolated profiles for all testing. Keep the stock campaign playable.
- For documentation changes, validate referenced paths, examples and factual claims against source.
- Keep the README accurate about playable features and separate proposed work from implemented behavior.
