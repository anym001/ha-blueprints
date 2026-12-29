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
- **README:** follow the [README style](https://github.com/anym001/.github/blob/HEAD/docs/readme-style.md); CI checks it.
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

## Uniform settings UI

All blueprints should look and feel the same in the Home Assistant editor. The
validator enforces the structural part (sections, `collapsed`, section name /
icon / description, the "How it works" block, defaults and the required-input
marking, the minimum version for `visible`); this is the part it can't check:

- **Description layout**, in this order:
  1. Two or three sentences on what the blueprint does.
  2. `**Requirements**` as a bullet list (entities, helpers, apps it needs),
     followed by "Inputs marked with * are required."
  3. A collapsible `<details><summary><b>How it works</b></summary> … </details>`
     with the logic step by step.
  4. Optionally further collapsible blocks (e.g. "Variables for your actions").
  5. Credits, if based on someone else's work.
- **Sections:** every input lives in a section, collapsed by default, so the
  editor opens tidy. Group by what the user is configuring (the device, when it
  starts, when it ends, notifications, …), not by input type. The section
  description is one short sentence; mark sections that are entirely optional
  with "(optional)" in the name.
- **Inputs:** a short `name`; a `description` only when the name isn't
  self-explanatory. Mark optional inputs with "(optional)" in the name and say
  what the disabled value is ("0 = disabled").
- **Notifications:** blueprints don't send any themselves. Each event gets an
  optional input with an `action` selector, so users pick the target, texts and
  conditions in the editor. Pass what they need as variables (`event` plus the
  data, named the same across blueprints) and list these in the "Variables for
  your actions" block. If a notification needs wiring (buttons, tags), ship
  working actions as the input's default, using `notify.notify`.
- **Required inputs** end their name with ` *` and use `default: ""`. Home
  Assistant only lets a section collapse when every input in it has a default;
  an empty string keeps that possible and still makes a forgotten entity or
  target a configuration error. Don't use `[]` or `{}` as the default — Home
  Assistant accepts those, and the automation silently does nothing.
- **`visible`:** hide inputs that only matter when another one is set (a
  delay for a disabled feature, the state of an unset blocker). A hidden input
  falls back to its default at runtime, so only hide an input whose default is
  harmless in that case — never one that another feature still reads.

## Git workflow

- `main` is protected: changes only via pull request, CI must be green.
- Short-lived branches: `feat/…`, `fix/…`, `docs/…`, `ci/…`, `chore/…`.
- **Conventional Commits:** `type(scope): summary` (imperative, ≤ 72 chars, no
  trailing period). Types: `feat`, `fix`, `docs`, `ci`, `chore`, `refactor`.
  Scope = blueprint file stem (e.g. `appliance_cleaning_reminder`) or `ci`,
  `deps`. Body as bullets (what and why) when more than one file changes.
