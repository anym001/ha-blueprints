"""Validate the blueprints in this repository.

This script is the single source of truth for the repository's blueprint rules;
CLAUDE.md deliberately does not repeat them. Run it locally and in CI:

    python tools/validate.py [FILE ...]   (default: all blueprints)

Checks, per blueprint file:

1. Home Assistant can load it (YAML incl. !input tags) and it passes Home
   Assistant's blueprint schema (metadata, selectors, defaults, min_version).
2. The folder matches the blueprint domain.
3. Repository metadata rules: a description with a collapsible "How it
   works" block, homeassistant.min_version, the canonical source_url, and a
   short name (MAX_NAME_LENGTH).
4. Inputs are grouped in sections (none at the top level); every section has
   a name, an icon, a description and `collapsed: true`. A blueprint that
   uses `visible` requires VISIBLE_MIN_VERSION.
   Every input has a name, a selector and a default (so every section can be
   collapsed); required inputs end their name with REQUIRED_MARK, default to
   "" and are explained by REQUIRED_NOTE in the description. Every !input
   reference is declared and every declared input is used.
5. No legacy syntax that Home Assistant still accepts but no longer documents
   (LEGACY_* below). Extend these lists when Home Assistant deprecates more.
6. No settings without effect: `max` outside queued/parallel mode,
   `max_exceeded` in restart mode, `continue_on_timeout` without `timeout`.
7. No built-in notifications: the body calls no notify or
   persistent_notification action, no mobile_app device action and no action
   whose name comes from a template or input. Users add their own actions
   through an `action` selector instead.
8. With every input filled in (its default, or a placeholder derived from its
   selector), the result passes Home Assistant's automation/script config
   schema. This is static: it does not catch unknown entity IDs or runtime
   template errors.
9. README.md links the blueprint with an import badge.

Home Assistant references:
- https://www.home-assistant.io/docs/blueprint/schema/
- https://www.home-assistant.io/docs/blueprint/selectors/
- https://www.home-assistant.io/docs/automation/yaml/
"""

from __future__ import annotations

import asyncio
import copy
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from homeassistant.components.automation.config import (
    AUTOMATION_BLUEPRINT_SCHEMA,
    PLATFORM_SCHEMA as AUTOMATION_SCHEMA,
)
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.components.blueprint.schemas import BLUEPRINT_SCHEMA
from homeassistant.components.script.config import SCRIPT_ENTITY_SCHEMA
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import frame
from homeassistant.util import yaml as yaml_util
from homeassistant.util.yaml.objects import Input

# Imported after homeassistant on purpose: newer releases replace voluptuous
# with a compatible implementation when homeassistant is first imported.
import voluptuous as vol  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SOURCE_URL_BASE = "https://github.com/anym001/ha-blueprints/blob/main"

# The blueprint name is the default name of every automation created from it
# and is shown in lists, so keep it short.
MAX_NAME_LENGTH = 40

# Collapsible block every blueprint description contains (see CLAUDE.md).
HOW_IT_WORKS = "<summary><b>How it works</b></summary>"

# Required inputs: name ends with this mark, default is "" (see CLAUDE.md).
REQUIRED_MARK = " *"
REQUIRED_NOTE = "Inputs marked with * are required."

# First Home Assistant release that supports `visible` on blueprint inputs.
VISIBLE_MIN_VERSION = (2026, 11, 0)

DOMAINS: dict[str, tuple[Any, Any]] = {
    "automation": (AUTOMATION_BLUEPRINT_SCHEMA, AUTOMATION_SCHEMA),
    "script": (BLUEPRINT_SCHEMA, SCRIPT_ENTITY_SCHEMA),
}

# Legacy syntax: still accepted by Home Assistant, replaced in its docs.
LEGACY_TOP_LEVEL = {"trigger": "triggers", "condition": "conditions", "action": "actions"}
LEGACY_KEYS = {
    "service": "action",
    "service_template": "action",
    "data_template": "data",
}
# Keys whose values are free-form data, not automation syntax.
DATA_KEYS = {"data", "data_template", "event_data", "variables", "trigger_variables", "target", "metadata"}
# Actions that only the user adds, through an input with an `action` selector.
NOTIFY_DOMAINS = ("notify", "persistent_notification")
TRIGGER_LIST_KEYS = {"triggers", "trigger", "wait_for_trigger"}


def find_inputs(node: Any) -> set[str]:
    """Return the names of all !input references in a YAML tree."""
    if isinstance(node, Input):
        return {node.name}
    if isinstance(node, dict):
        return set().union(*(find_inputs(v) for v in node.values()), set())
    if isinstance(node, list):
        return set().union(*(find_inputs(v) for v in node), set())
    return set()


def find_legacy_syntax(node: Any, path: str = "", parent_key: str = "") -> list[str]:
    """Return legacy-syntax findings in an automation/script body."""
    found: list[str] = []
    if isinstance(node, list):
        for i, item in enumerate(node):
            item_path = f"{path}[{i}]"
            if parent_key in TRIGGER_LIST_KEYS and isinstance(item, dict) and "platform" in item:
                found.append(f"{item_path}: use 'trigger: {item['platform']}' instead of 'platform:'")
            found += find_legacy_syntax(item, item_path, parent_key)
    elif isinstance(node, dict):
        for key, value in node.items():
            key_path = f"{path}.{key}" if path else str(key)
            if key in DATA_KEYS:
                continue
            if key in LEGACY_KEYS:
                found.append(f"{key_path}: use '{LEGACY_KEYS[key]}:' instead of '{key}:'")
            elif key == "scene" and isinstance(value, (str, Input)):
                found.append(f"{key_path}: use 'action: scene.turn_on' instead of the 'scene:' shorthand")
            found += find_legacy_syntax(value, key_path, key)
    return found


def find_orphan_continue_on_timeout(node: Any, path: str = "") -> list[str]:
    """Return waits that set `continue_on_timeout` but can never time out."""
    found: list[str] = []
    if isinstance(node, list):
        for i, item in enumerate(node):
            found += find_orphan_continue_on_timeout(item, f"{path}[{i}]")
    elif isinstance(node, dict):
        if "continue_on_timeout" in node and "timeout" not in node:
            found.append(f"{path}: 'continue_on_timeout' has no effect without 'timeout'")
        for key, value in node.items():
            if key not in DATA_KEYS:
                found += find_orphan_continue_on_timeout(value, f"{path}.{key}" if path else str(key))
    return found


def find_notifications(node: Any, path: str = "") -> list[str]:
    """Return built-in notifications; input defaults are not part of the body."""
    found: list[str] = []
    if isinstance(node, list):
        for i, item in enumerate(node):
            found += find_notifications(item, f"{path}[{i}]")
    elif isinstance(node, dict):
        action = node.get("action")
        if isinstance(action, Input) or (isinstance(action, str) and "{" in action):
            found.append(f"{path}: the action name must be fixed; use an input with an action selector instead")
        elif isinstance(action, str) and action.split(".")[0] in NOTIFY_DOMAINS:
            found.append(f"{path}: built-in notification '{action}'; use an input with an action selector instead")
        if node.get("domain") == "mobile_app" and "device_id" in node:
            found.append(f"{path}: built-in mobile_app notification; use an input with an action selector instead")
        for key, value in node.items():
            if key not in DATA_KEYS:
                found += find_notifications(value, f"{path}.{key}" if path else str(key))
    return found


def is_required(spec: dict[str, Any]) -> bool:
    """Required inputs are marked with a trailing asterisk in their name."""
    return str(spec.get("name", "")).endswith(REQUIRED_MARK)


def placeholder(spec: dict[str, Any] | None) -> Any:
    """Return a value for an input: its default, else one that fits its selector."""
    spec = spec or {}
    if "default" in spec and not is_required(spec):
        return spec["default"]
    selector = spec.get("selector") or {}
    kind, options = next(iter(selector.items()), ("text", {}))
    options = options or {}
    if kind == "entity":
        domain = options.get("domain")
        if domain is None:
            filters = options.get("filter") or [{}]
            filters = filters if isinstance(filters, list) else [filters]
            domain = filters[0].get("domain")
        if isinstance(domain, list):
            domain = domain[0]
        entity = f"{domain or 'sensor'}.ci_placeholder"
        return [entity] if options.get("multiple") else entity
    if kind == "target":
        return {"entity_id": "light.ci_placeholder"}
    if kind == "number":
        return options.get("min", 0)
    if kind == "boolean":
        return False
    if kind == "time":
        return "00:00:00"
    if kind == "duration":
        return {"seconds": 0}
    return "ci_placeholder"


def check_metadata(blueprint: Blueprint, domain: str, path: Path) -> list[str]:
    """Repository rules for blueprint metadata."""
    errors: list[str] = []
    meta = blueprint.metadata
    if len(blueprint.name) > MAX_NAME_LENGTH:
        errors.append(f"name {blueprint.name!r} is {len(blueprint.name)} characters (max {MAX_NAME_LENGTH})")
    if not str(meta.get("description") or "").strip():
        errors.append("description is missing")
    elif HOW_IT_WORKS not in meta["description"]:
        errors.append(f"description has no collapsible '{HOW_IT_WORKS}' block")
    if not (meta.get("homeassistant") or {}).get("min_version"):
        errors.append("homeassistant.min_version is missing")
    expected = f"{SOURCE_URL_BASE}/{domain}/{path.name}"
    if meta.get("source_url") != expected:
        errors.append(f"source_url must be {expected}")
    return errors


def check_sections(blueprint: Blueprint) -> list[str]:
    """Inputs live in sections; `visible` needs a recent enough min_version."""
    errors: list[str] = []
    uses_visible = False
    for key, spec in (blueprint.metadata.get("input") or {}).items():
        spec = spec or {}
        if "input" not in spec:
            errors.append(f"input {key!r} is not inside a section")
            continue
        missing = [k for k in ("name", "icon", "description") if not spec.get(k)]
        if missing:
            errors.append(f"section {key!r} has no {' / '.join(missing)}")
        if spec.get("collapsed") is not True:
            errors.append(f"section {key!r} must set `collapsed: true`")
        uses_visible |= "visible" in spec or any("visible" in (i or {}) for i in spec["input"].values())
    min_version = str((blueprint.metadata.get("homeassistant") or {}).get("min_version") or "0.0.0")
    if uses_visible and tuple(int(p) for p in min_version.split(".")) < VISIBLE_MIN_VERSION:
        needed = ".".join(map(str, VISIBLE_MIN_VERSION))
        errors.append(f"uses `visible`, so homeassistant.min_version must be at least {needed}")
    return errors


def check_inputs(blueprint: Blueprint, body: dict[str, Any]) -> list[str]:
    """Every input is labelled, has a selector, and is actually used."""
    errors: list[str] = []
    for name, spec in blueprint.inputs.items():
        spec = spec or {}
        missing = [key for key in ("name", "selector", "default") if key not in spec]
        if missing:
            errors.append(f"input {name!r} has no {' / '.join(missing)}")
        if is_required(spec) and spec.get("default") != "":
            errors.append(f"required input {name!r} must have `default: \"\"`")
    if any(is_required(spec or {}) for spec in blueprint.inputs.values()) and REQUIRED_NOTE not in str(
        blueprint.metadata.get("description", "")
    ):
        errors.append(f"description must contain {REQUIRED_NOTE!r}")
    declared = set(blueprint.inputs)
    used = find_inputs(body)
    errors += [f"!input {name!r} is used but not declared" for name in sorted(used - declared)]
    errors += [f"input {name!r} is declared but never used" for name in sorted(declared - used)]
    return errors


def check_legacy(body: dict[str, Any], domain: str) -> list[str]:
    errors: list[str] = []
    if domain == "automation":
        errors += [
            f"use '{new}:' instead of top-level '{old}:'" for old, new in LEGACY_TOP_LEVEL.items() if old in body
        ]
    errors += find_legacy_syntax(body)
    return errors


def check_no_effect(body: dict[str, Any]) -> list[str]:
    """Settings Home Assistant accepts but ignores in the given context."""
    errors: list[str] = []
    mode = body.get("mode", "single")
    # A mode set through an input is only known at runtime.
    if isinstance(mode, str):
        if "max" in body and mode not in ("queued", "parallel"):
            errors.append(f"'max' has no effect with 'mode: {mode}'")
        if "max_exceeded" in body and mode == "restart":
            errors.append("'max_exceeded' has no effect with 'mode: restart'")
    return errors + find_orphan_continue_on_timeout(body)


def check_readme(domain: str, path: Path) -> list[str]:
    if not path.is_relative_to(ROOT) or not README.exists():
        return []
    url = quote(f"{SOURCE_URL_BASE}/{domain}/{path.name}", safe="")
    if f"blueprint_url={url}" not in README.read_text(encoding="utf-8"):
        return ["README.md has no import badge for this blueprint"]
    return []


def validate(path: Path) -> list[str]:
    """Return a list of problems found in one blueprint file."""
    try:
        data = yaml_util.load_yaml(path)
    except HomeAssistantError as err:
        return [f"YAML: {err}"]
    if not isinstance(data, dict) or "blueprint" not in data:
        return ["not a blueprint (no top-level 'blueprint' key)"]

    domain = data["blueprint"].get("domain")
    if domain not in DOMAINS:
        return [f"unsupported domain {domain!r} (expected one of {sorted(DOMAINS)})"]
    blueprint_schema, config_schema = DOMAINS[domain]

    if path.parent.name != domain:
        return [f"blueprint domain is {domain!r} but the file is in {path.parent.name}/"]

    # Home Assistant's schema normalises legacy keys in place, so keep the body
    # exactly as written for the legacy-syntax check.
    body = copy.deepcopy({k: v for k, v in data.items() if k != "blueprint"})
    try:
        blueprint = Blueprint(data, path=str(path), expected_domain=domain, schema=blueprint_schema)
    except HomeAssistantError as err:
        return [f"blueprint schema: {err}"]
    errors = check_metadata(blueprint, domain, path)
    errors += check_sections(blueprint)
    input_errors = check_inputs(blueprint, body)
    errors += input_errors
    errors += check_legacy(body, domain)
    errors += check_no_effect(body)
    errors += find_notifications(body)
    errors += check_readme(domain, path)

    # Substitution needs every !input to be declared.
    if not any("!input" in e for e in input_errors):
        inputs = {name: placeholder(spec) for name, spec in blueprint.inputs.items()}
        config = yaml_util.substitute(body, inputs)
        try:
            config_schema(config)
        except vol.Invalid as err:
            errors.append(f"{domain} schema: {vol.humanize.humanize_error(config, err)}")
    return errors


async def main(argv: list[str]) -> int:
    # Template validation must run inside the event loop of a (minimal) Home
    # Assistant instance; nothing is loaded or started besides the frame helper.
    with tempfile.TemporaryDirectory() as config_dir:
        hass = HomeAssistant(config_dir)
        frame.async_setup(hass)
        try:
            return run(argv)
        finally:
            await hass.async_stop(force=True)


def run(argv: list[str]) -> int:
    files = [Path(a).resolve() for a in argv] or sorted(
        p for d in DOMAINS for p in (ROOT / d).glob("*.yaml")
    )
    if not files:
        print("No blueprints found.")
        return 1

    failed = 0
    for path in files:
        errors = validate(path)
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        if errors:
            failed += 1
            print(f"FAIL {rel}")
            for error in errors:
                print(f"     - {error}")
        else:
            print(f"OK   {rel}")

    print(f"\n{len(files) - failed}/{len(files)} blueprints valid")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
