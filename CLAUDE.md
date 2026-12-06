# CLAUDE.md

Guidance for working in this repository — for Claude Code and human contributors
alike. End-user documentation is in [`README.md`](README.md).

## What this is

A collection of Home Assistant blueprints, meant to be imported by anyone via the
GitHub URL or the "Import blueprint" badge in the README. Every blueprint is
validated in CI against Home Assistant's own schemas.

## Layout

- `automation/` — automation blueprints (`blueprint.domain: automation`)
- `script/` — script blueprints (`blueprint.domain: script`), if any; the folder
  name must equal the blueprint domain
- `tools/validate.py` — blueprint validator used locally and in CI
- `.github/workflows/validate.yml` — CI: yamllint + `tools/validate.py`
- `requirements.txt` — pinned `homeassistant` + `yamllint`; Dependabot bumps them,
  so every Home Assistant release re-validates all blueprints

## Commands

```bash
pip install -r requirements.txt   # Python 3.14 (required by homeassistant)
yamllint .
python tools/validate.py          # or: python tools/validate.py automation/<file>.yaml
```

`tools/validate.py` checks: Home Assistant YAML loading (`!input`), the blueprint schema
(metadata, selectors, `min_version`), folder ↔ domain, that every `!input` is
declared and every declared input is used, the name length (max 40), and — with defaults or selector-based
placeholders substituted — the automation config schema. It is a static check: it
does not catch wrong entity IDs or runtime template errors. Test behaviour in a
real Home Assistant instance before merging.

## Blueprint conventions

- **English everywhere** — names, descriptions, input labels, defaults, comments,
  commits, PRs.
- **Generic, not personal.** Blueprints may start from a personal use case, but
  must not contain personal entity IDs, device names, notify services, people,
  or language-specific defaults. Anything user-specific becomes an `input` with a
  sensible generic default (e.g. message text and button labels are inputs, so
  users can localise them).
- **Current syntax only:** `triggers:` / `conditions:` / `actions:`,
  `trigger: <platform>`, `action: <domain.service>` (never `platform:` or
  `service:`), `scene.turn_on` instead of the `scene:` shorthand.
- **Name:** short and descriptive, max 40 characters (enforced by
  `tools/validate.py`) — it becomes the default name of every automation
  created from the blueprint. No suffixes or implementation details in
  parentheses; put those in the description.
- **Required metadata:** `name`, `description` (what it does + requirements),
  `domain`, `homeassistant.min_version` (lowest version the syntax needs), and
  `source_url` pointing at
  `https://github.com/anym001/ha-blueprints/blob/main/<domain>/<file>.yaml`.
- **File names:** `snake_case.yaml`, describing the function, not a brand or
  person. Renaming a file changes `source_url` — note it in the PR.
- **Inputs:** every input has `name`, a `selector`, and a `default` unless it is
  genuinely required. Prefer `entity` selectors with a domain `filter`.
- **Templates:** use `| int(0)` / `| float(0)` defaults; guard against
  `unknown`/`unavailable` states where a trigger can see them.
- **Notifications with actions:** derive action IDs and tags from an input (e.g.
  the entity ID) so several instances of the same blueprint never collide.
- **Third-party origins:** if a blueprint is based on someone else's work, credit
  the original author with a link in the blueprint description and under
  "Credits" in the README.

## When adding or changing a blueprint

1. Add/modify the file in `<domain>/`.
2. `yamllint .` and `python tools/validate.py` must pass.
3. Update `README.md`: table row, section with description, requirements, and
   the import badge (URL-encoded `blob/main` URL of the file).
4. Breaking input changes (renamed/removed inputs) break existing automations
   on re-import — avoid them, or call them out in the PR description.

## Git workflow

- `main` is protected: changes only via pull request, CI must be green.
- Short-lived branches: `feat/…`, `fix/…`, `docs/…`, `ci/…`, `chore/…`.
- **Conventional Commits:** `type(scope): summary` (imperative, ≤ 72 chars, no
  trailing period). Types: `feat`, `fix`, `docs`, `ci`, `chore`, `refactor`.
  Scope = blueprint file stem (e.g. `appliance_cleaning_reminder`) or `ci`,
  `deps`. Body as bullets (what and why) when more than one file changes.
