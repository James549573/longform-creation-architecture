"""Dependency-free validator for the JSON Schema 2020-12 subset used by ph1.

Supported keywords: $schema, $id, $defs, $ref (local JSON pointers),
type, enum, const, pattern, minLength, maxLength, minimum, maximum,
exclusiveMinimum, exclusiveMaximum, multipleOf, items, prefixItems,
minItems, maxItems, uniqueItems, properties, required,
additionalProperties, allOf, anyOf, oneOf, not, if/then/else,
dependentRequired, format (annotation only).

This is intentionally NOT a full meta-schema validator. `check_schema_keywords`
is used by tests to assert the committed schemas only use supported keywords.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

SUPPORTED_KEYWORDS = {
    "$schema", "$id", "$defs", "$ref", "$comment", "title", "description",
    "type", "enum", "const", "pattern", "minLength", "maxLength", "minimum",
    "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "items",
    "prefixItems", "minItems", "maxItems", "uniqueItems", "properties",
    "required", "additionalProperties", "allOf", "anyOf", "oneOf", "not",
    "if", "then", "else", "dependentRequired", "format", "default", "examples",
}


def _is_type(value: Any, t: str) -> bool:
    if t == "object":
        return isinstance(value, dict)
    if t == "array":
        return isinstance(value, list)
    if t == "string":
        return isinstance(value, str)
    if t == "boolean":
        return isinstance(value, bool)
    if t == "null":
        return value is None
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    raise ValueError(f"unknown type {t!r}")


def _resolve_pointer(root: Dict[str, Any], ref: str) -> Any:
    if not ref.startswith("#/"):
        raise ValueError(f"only local $ref supported, got {ref!r}")
    cur: Any = root
    for token in ref[2:].split("/"):
        token = token.replace("~1", "/").replace("~0", "~")
        cur = cur[token]
    return cur


def _path_join(path: str, key: Any) -> str:
    if isinstance(key, int):
        return f"{path}[{key}]"
    return f"{path}.{key}" if path else key


def _validate(instance: Any, schema: Any, root: Dict[str, Any], path: str,
              errors: List[Dict[str, str]]) -> None:
    if schema is True or schema == {}:
        return
    if schema is False:
        errors.append({"path": path, "keyword": "false_schema", "message": "schema is false"})
        return
    if "$ref" in schema:
        target = _resolve_pointer(root, schema["$ref"])
        _validate(instance, target, root, path, errors)
        # 2020-12: siblings of $ref are evaluated too; fall through for them
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, t) for t in types):
            errors.append({"path": path, "keyword": "type",
                           "message": f"expected {schema['type']!r}, got {type(instance).__name__}"})
            return
    if "const" in schema and instance != schema["const"]:
        errors.append({"path": path, "keyword": "const",
                       "message": f"expected const {schema['const']!r}, got {instance!r}"})
    if "enum" in schema and instance not in schema["enum"]:
        errors.append({"path": path, "keyword": "enum",
                       "message": f"{instance!r} not in enum {schema['enum']!r}"})
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append({"path": path, "keyword": "minLength",
                           "message": f"length {len(instance)} < {schema['minLength']}"})
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append({"path": path, "keyword": "maxLength",
                           "message": f"length {len(instance)} > {schema['maxLength']}"})
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append({"path": path, "keyword": "pattern",
                           "message": f"{instance!r} does not match {schema['pattern']!r}"})
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append({"path": path, "keyword": "minimum",
                           "message": f"{instance} < {schema['minimum']}"})
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append({"path": path, "keyword": "maximum",
                           "message": f"{instance} > {schema['maximum']}"})
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            errors.append({"path": path, "keyword": "exclusiveMinimum",
                           "message": f"{instance} <= {schema['exclusiveMinimum']}"})
        if "exclusiveMaximum" in schema and instance >= schema["exclusiveMaximum"]:
            errors.append({"path": path, "keyword": "exclusiveMaximum",
                           "message": f"{instance} >= {schema['exclusiveMaximum']}"})
        if "multipleOf" in schema:
            q = instance / schema["multipleOf"]
            if abs(q - round(q)) > 1e-9:
                errors.append({"path": path, "keyword": "multipleOf",
                               "message": f"{instance} not multiple of {schema['multipleOf']}"})
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append({"path": path, "keyword": "minItems",
                           "message": f"{len(instance)} items < {schema['minItems']}"})
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append({"path": path, "keyword": "maxItems",
                           "message": f"{len(instance)} items > {schema['maxItems']}"})
        if schema.get("uniqueItems"):
            seen = []
            for item in instance:
                if item in seen:
                    errors.append({"path": path, "keyword": "uniqueItems",
                                   "message": "duplicate items"})
                    break
                seen.append(item)
        if "prefixItems" in schema:
            for i, sub in enumerate(schema["prefixItems"]):
                if i < len(instance):
                    _validate(instance[i], sub, root, _path_join(path, i), errors)
        if "items" in schema:
            start = len(schema.get("prefixItems", []))
            for i in range(start, len(instance)):
                _validate(instance[i], schema["items"], root, _path_join(path, i), errors)
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in instance:
                errors.append({"path": _path_join(path, req), "keyword": "required",
                               "message": f"missing required property {req!r}"})
        for key, val in instance.items():
            if key in props:
                _validate(val, props[key], root, _path_join(path, key), errors)
            else:
                addl = schema.get("additionalProperties", True)
                if addl is False:
                    errors.append({"path": _path_join(path, key),
                                   "keyword": "additionalProperties",
                                   "message": f"additional property {key!r} not allowed"})
                elif isinstance(addl, dict):
                    _validate(val, addl, root, _path_join(path, key), errors)
        for key, deps in schema.get("dependentRequired", {}).items():
            if key in instance:
                for dep in deps:
                    if dep not in instance:
                        errors.append({"path": _path_join(path, dep),
                                       "keyword": "dependentRequired",
                                       "message": f"{dep!r} required when {key!r} present"})
    if "allOf" in schema:
        for sub in schema["allOf"]:
            _validate(instance, sub, root, path, errors)
    if "anyOf" in schema:
        branch_errors = []
        for sub in schema["anyOf"]:
            e: List[Dict[str, str]] = []
            _validate(instance, sub, root, path, e)
            if not e:
                branch_errors = []
                break
            branch_errors = e
        else:
            errors.append({"path": path, "keyword": "anyOf",
                           "message": "value matches no anyOf branch"})
    if "oneOf" in schema:
        ok = 0
        for sub in schema["oneOf"]:
            e = []
            _validate(instance, sub, root, path, e)
            if not e:
                ok += 1
        if ok != 1:
            errors.append({"path": path, "keyword": "oneOf",
                           "message": f"value matches {ok} oneOf branches (expected exactly 1)"})
    if "not" in schema:
        e = []
        _validate(instance, schema["not"], root, path, e)
        if not e:
            errors.append({"path": path, "keyword": "not",
                           "message": "value matches forbidden 'not' subschema"})
    if "if" in schema:
        cond_err: List[Dict[str, str]] = []
        _validate(instance, schema["if"], root, path, cond_err)
        branch = schema.get("then") if not cond_err else schema.get("else")
        if branch is not None:
            _validate(instance, branch, root, path, errors)


def validate(instance: Any, schema: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return a list of validation errors; empty list means valid."""
    errors: List[Dict[str, str]] = []
    _validate(instance, schema, schema, "", errors)
    return errors


def is_valid(instance: Any, schema: Dict[str, Any]) -> bool:
    return not validate(instance, schema)


def check_schema_keywords(schema: Any, path: str = "") -> List[str]:
    """Return unsupported keywords found anywhere in a schema document."""
    bad: List[str] = []
    if isinstance(schema, dict):
        for k, v in schema.items():
            # property names under 'properties' are data keys, not keywords
            if path.endswith(".properties"):
                bad.extend(check_schema_keywords(v, f"{path}.{k}"))
            else:
                if k not in SUPPORTED_KEYWORDS:
                    bad.append(f"{path}.{k}" if path else k)
                if k in ("properties", "$defs"):
                    for pk, pv in v.items():
                        bad.extend(check_schema_keywords(pv, f"{path}.{k}.{pk}"))
                elif k in ("items", "additionalProperties", "not", "if", "then", "else"):
                    bad.extend(check_schema_keywords(v, f"{path}.{k}"))
                elif k in ("allOf", "anyOf", "oneOf", "prefixItems"):
                    for i, sub in enumerate(v):
                        bad.extend(check_schema_keywords(sub, f"{path}.{k}[{i}]"))
    return bad


def load_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
