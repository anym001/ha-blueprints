# CLAUDE.md

Guidance for working in this repository — for Claude Code and human contributors
alike. End-user documentation is in [`README.md`](README.md).

## What this is

A collection of Home Assistant blueprints, meant to be imported by anyone via the
GitHub URL or the "Import blueprint" badge in the README. Every blueprint is
validated in CI against Home Assistant's own schemas and the repository's rules.

## Layout

- `automation/` — automation blueprints; `script/` — script blueprints, if any.
  The folder name must equal the blueprint domain.
- `tools/validate.py` — blueprint validator, used locally and in CI
- `.github/workflows/validate.yml` — CI: yamllint + `tools/validate.py`
- `requirements.txt` — pinned `homeassistant` + `yamllint`; Dependabot bumps them,
  so every Home Assistant release re-validates all blueprints

## Commands

```bash
pip install -r requirements.txt   # Python version: see homeassistant's requirement
yamllint .
python tools/validate.py          # or: python tools/validate.py automation/<file>.yaml
```

## Rules live in the validator

`tools/validate.py` is the single source of truth for technical rules (syntax,
required metadata, naming, inputs, README badges). Its docstring lists what it
checks. Don't restate those rules here — they go stale:

- A rule that can be checked belongs in `tools/validate.py`, with a negative
  test run before committing (a deliberately broken blueprint must fail).
- When Home Assistant deprecates syntax, extend the validator, then fix the
  blueprints until CI is green.
- For Home Assistant syntax and features, follow the official docs:
  [blueprint schema](https://www.home-assistant.io/docs/blueprint/schema/),
  [selectors](https://www.home-assistant.io/docs/blueprint/selectors/),
  [automation YAML](https://www.home-assistant.io/docs/automation/yaml/),
  [templating](https://www.home-assistant.io/docs/configuration/templating/).

The validator is static: it does not catch wrong entity IDs or runtime template
errors. Test behaviour in a real Home Assistant instance before merging.

## Principles (not machine-checkable)

- **English everywhere** — blueprints, docs, commits, PRs.
- **Generic, not personal.** Blueprints may start from a personal use case, but
  contain no personal entity IDs, device names, notify services, people or
  language-specific texts. Anything user-specific becomes an input with a
  sensible generic default, so users can adapt and localise it.
- **No personal data anywhere in the repository** — not in blueprints, docs,
  examples, commit messages or PR texts. No real names, addresses, locations,
  or entity IDs and device names from a real setup, even when a request
  includes them. Use neutral placeholders in examples (e.g. `person.alex`,
  `notify.mobile_app_alex_phone`).
- **Several instances must coexist.** Anything global (notification action IDs,
  tags, helper names) is derived from an input, never hard-coded.
- **Don't break existing users.** Renamed or removed inputs and renamed files
  (new `source_url`) break automations on re-import — avoid them, or call them
  out in the PR description.
- **Credit third-party work** in the blueprint description and under "Credits"
  in the README.

## Git workflow

- `main` is protected: changes only via pull request, CI must be green.
- Short-lived branches: `feat/…`, `fix/…`, `docs/…`, `ci/…`, `chore/…`.
- **Conventional Commits:** `type(scope): summary` (imperative, ≤ 72 chars, no
  trailing period). Types: `feat`, `fix`, `docs`, `ci`, `chore`, `refactor`.
  Scope = blueprint file stem (e.g. `appliance_cleaning_reminder`) or `ci`,
  `deps`. Body as bullets (what and why) when more than one file changes.
