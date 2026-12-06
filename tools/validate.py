"""Validate Home Assistant blueprints against Home Assistant's own schemas.

For every blueprint under automation/ and script/ this checks that:

1. the file loads with Home Assistant's YAML loader (including !input tags);
2. the blueprint metadata and inputs pass Home Assistant's blueprint schema
   (name, domain, selectors, defaults, min_version, ...);
3. the folder matches the blueprint domain;
4. every !input reference is declared, and every declared input is used;
5. the blueprint name is at most MAX_NAME_LENGTH characters;
6. with every input filled in (its default, or a placeholder derived from its
   selector), the result passes the automation/script config schema
   (triggers, conditions, actions, mode, ...).

Step 6 is a static schema check: it catches structural errors and typos in
keys, but not integration-specific problems such as unknown entity IDs.

Usage: python tools/validate.py [FILE ...]   (default: all blueprints)
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path
from typing import Any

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

# Repository conventions (see CLAUDE.md). The blueprint name is the default
# name of every automation created from it and is shown in lists, so keep it short.
MAX_NAME_LENGTH = 40

DOMAINS: dict[str, tuple[Any, Any]] = {
    "automation": (AUTOMATION_BLUEPRINT_SCHEMA, AUTOMATION_SCHEMA),
    "script": (BLUEPRINT_SCHEMA, SCRIPT_ENTITY_SCHEMA),
}


def find_inputs(node: Any) -> set[str]:
    """Return the names of all !input references in a YAML tree."""
    if isinstance(node, Input):
        return {node.name}
    if isinstance(node, dict):
        return set().union(*(find_inputs(v) for v in node.values()), set())
    if isinstance(node, list):
        return set().union(*(find_inputs(v) for v in node), set())
    return set()


def placeholder(spec: dict[str, Any] | None) -> Any:
    """Return a value for an input: its default, else one that fits its selector."""
    spec = spec or {}
    if "default" in spec:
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

    try:
        blueprint = Blueprint(data, path=str(path), expected_domain=domain, schema=blueprint_schema)
    except HomeAssistantError as err:
        return [f"blueprint schema: {err}"]

    errors: list[str] = []
    if len(blueprint.name) > MAX_NAME_LENGTH:
        errors.append(f"name {blueprint.name!r} is {len(blueprint.name)} characters (max {MAX_NAME_LENGTH})")

    declared = set(blueprint.inputs)
    used = find_inputs({k: v for k, v in data.items() if k != "blueprint"})
    errors += [f"!input {name!r} is used but not declared" for name in sorted(used - declared)]
    errors += [f"input {name!r} is declared but never used" for name in sorted(declared - used)]
    if errors:
        return errors

    inputs = {name: placeholder(spec) for name, spec in blueprint.inputs.items()}
    config = yaml_util.substitute({k: v for k, v in data.items() if k != "blueprint"}, inputs)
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
