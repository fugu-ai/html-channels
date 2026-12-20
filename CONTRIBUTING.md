# Checks and versions

Run the same checks as CI from the repository root.

Use Node.js 22 or newer with npm.

Use Python 3.11 or newer with uv. The type check runs a pinned mypy using Python 3.13.

```sh
npm ci --min-release-age=2 --ignore-scripts
uv sync --locked
bash scripts/check.sh
```

Setup and tooling may download dependencies. Tests use offline fixtures.
The final check installs each built package in a temporary directory and imports it.

## Before 1.0

Keep compatible fixes in the patch number. Increment the minor number for
new features or incompatible changes. Describe any migration in the changelog.
Consumers should pin a Git tag or commit and review each minor upgrade.

Update both package manifests and their lockfiles together.
Add a matching `## X.Y.Z` section to CHANGELOG.md. After the merge passes
CI, tag that commit `vX.Y.Z`. Never move a published tag. Tags run the
same checks and do not upload packages to a registry.
