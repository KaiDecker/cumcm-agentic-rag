## Summary

Describe the user-visible and architectural change.

## Trust and private-data boundary

- [ ] No private PDF content, identifiers, exact hashes, review notes, keys, or
      ignored artifacts are included.
- [ ] Automated tests use synthetic fixtures only.
- [ ] New model-derived artifacts remain candidates until the documented trust
      boundary is satisfied.

## Documentation

- [ ] Feature-specific documentation was added or updated.
- [ ] README commands and links were updated where applicable.
- [ ] `docs/PROJECT_HANDOFF.md` reflects the real current state and next PR.
- [ ] `docs/roadmap.md` reflects completed/current/planned/deferred work.
- [ ] `CHANGELOG.md` was updated.
- [ ] Architecture/security docs were updated when boundaries changed.
- [ ] Documented commands were checked against actual script and CLI names.

## Validation

- [ ] `./scripts/format.ps1`
- [ ] `./scripts/lint.ps1`
- [ ] `./scripts/test.ps1`
- [ ] `git diff --check`
- [ ] CI passed.
- [ ] Exact validation counts are recorded without inventing historical values.

## Manual acceptance

Describe only anonymous aggregate results. Keep private document IDs, content,
hashes, provider secrets, and reviewer notes in ignored local records.
