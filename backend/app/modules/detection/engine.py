from typing import Any

ALLOWED_BASE_FIELDS = {
    "event_type",
    "event_category",
    "severity",
    "source",
    "actor",
    "source_ip",
    "destination_ip",
}

ALLOWED_GROUP_BY_FIELDS = {
    "event_type",
    "event_category",
    "severity",
    "source",
    "actor",
    "source_ip",
    "destination_ip",
    "asset_id",
}

ALLOWED_OPERATORS = {
    "eq",
    "neq",
    "in",
    "not_in",
    "gt",
    "gte",
    "lt",
    "lte",
    "exists",
    "prefix",
    "suffix",
    "contains",
}

RESERVED_CONDITION_KEYS = {"group_by", "threshold", "window_seconds"}


def validate_rule_conditions(conditions: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(conditions, dict) or not conditions:
        return ["Conditions must be a non-empty JSON object."]

    for key, val in conditions.items():
        if key == "group_by":
            if not isinstance(val, list) or not all(
                isinstance(f, str) and f in ALLOWED_GROUP_BY_FIELDS for f in val
            ):
                errors.append(
                    f"group_by must be a list of allowed fields: {sorted(ALLOWED_GROUP_BY_FIELDS)}"
                )
        elif key == "threshold":
            if not isinstance(val, int) or val < 1 or val > 10000:
                errors.append("threshold must be an integer between 1 and 10000.")
        elif key == "window_seconds":
            if not isinstance(val, int) or val < 10 or val > 86400:
                errors.append("window_seconds must be an integer between 10 and 86400.")
        else:
            if key not in ALLOWED_BASE_FIELDS and not key.startswith("payload."):
                errors.append(f"Field '{key}' is not in the allowlist.")
                continue
            if isinstance(val, dict):
                for op, operand in val.items():
                    if op not in ALLOWED_OPERATORS:
                        errors.append(f"Unsupported operator '{op}' on field '{key}'.")
                    if op in {"prefix", "suffix", "contains"} and (
                        not isinstance(operand, str) or len(operand) > 200
                    ):
                        errors.append(f"String operator '{op}' requires a string <= 200 chars.")
                    if op in {"in", "not_in"} and not isinstance(operand, list):
                        errors.append(f"Operator '{op}' requires a list operand.")
    return errors


def _get_field_value(event_dict: dict[str, Any], field: str) -> Any:
    if field.startswith("payload."):
        path = field[len("payload.") :].split(".")
        cur: Any = event_dict.get("payload") or {}
        for part in path:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                return None
        return cur
    return event_dict.get(field)


def _match_operator(actual: Any, op: str, expected: Any) -> bool:
    if op == "exists":
        return (actual is not None) is bool(expected)
    if actual is None:
        return op == "neq"
    if op == "eq":
        return actual == expected
    if op == "neq":
        return actual != expected
    if op == "in":
        return actual in expected
    if op == "not_in":
        return actual not in expected
    if op == "gt":
        return actual > expected
    if op == "gte":
        return actual >= expected
    if op == "lt":
        return actual < expected
    if op == "lte":
        return actual <= expected
    if op == "prefix":
        return str(actual).startswith(str(expected))
    if op == "suffix":
        return str(actual).endswith(str(expected))
    if op == "contains":
        return str(expected).lower() in str(actual).lower()
    return False


def evaluate_single_event_conditions(
    event_dict: dict[str, Any], conditions: dict[str, Any]
) -> tuple[bool, list[str]]:
    matched_fields: list[str] = []
    for key, expected in conditions.items():
        if key in RESERVED_CONDITION_KEYS:
            continue
        actual = _get_field_value(event_dict, key)
        if isinstance(expected, dict):
            for op, operand in expected.items():
                if not _match_operator(actual, op, operand):
                    return False, []
            matched_fields.append(key)
        else:
            if actual != expected:
                return False, []
            matched_fields.append(key)
    return True, matched_fields
