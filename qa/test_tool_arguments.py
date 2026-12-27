"""Regression tests for the shared tool argument parser.

Covers valid, malformed, missing, unexpected, double-encoded and native-object
argument representations for both zero-argument tools and simulate.
"""

import json

from service.tool_arguments import (
    MISSING,
    ParsedArguments,
    parse_tool_arguments,
    validate_empty,
    validate_simulate,
)

OBJECTIVES = ("fewest", "time", "cost")


def parse(raw=MISSING) -> ParsedArguments:
    return parse_tool_arguments(raw)


def test_valid_empty_json_object_string():
    p = parse("{}")
    assert p.valid
    assert p.raw_type == "str"
    assert not p.missing and not p.null and not p.blank
    assert p.decoded_ok and p.decoded_type == "dict"
    assert p.field_count == 0
    assert p.value == {}
    assert not p.double_encoded
    assert p.category == ""
    assert validate_empty(p)


def test_valid_native_empty_dictionary():
    p = parse({})
    assert p.valid
    assert p.raw_type == "dict"
    assert p.decoded_ok and p.decoded_type == "dict"
    assert p.field_count == 0
    assert p.value == {}
    assert not p.double_encoded
    assert validate_empty(p)


def test_missing_arguments_key():
    p = parse()
    assert p.missing and not p.valid
    assert p.raw_type == "missing"
    assert p.category == "missing"
    assert not validate_empty(p)


def test_null_arguments():
    p = parse(None)
    assert p.null and not p.valid
    assert p.raw_type == "NoneType"
    assert p.category == "null"
    assert not p.decoded_ok


def test_blank_arguments():
    for raw in ("", "   ", "\t\n"):
        p = parse(raw)
        assert p.blank and not p.valid
        assert p.category == "blank"
        assert not p.decoded_ok


def test_malformed_json():
    p = parse("{not valid json")
    assert not p.decoded_ok and not p.valid
    assert p.category == "decode_failed"
    assert p.decoded_type is None


def test_double_encoded_json_string():
    encoded = json.dumps("{}")  # a JSON string whose content is "{}"
    p = parse(encoded)
    assert p.decoded_ok and p.decoded_type == "str"
    assert p.double_encoded and not p.valid
    assert p.category == "double_encoded"
    assert not validate_empty(p)


def test_unexpected_fields_string():
    p = parse('{"admin": true}')
    assert p.valid and p.field_count == 1
    assert p.category == ""
    assert not validate_empty(p)


def test_unexpected_fields_native_dict():
    p = parse({"objective": "time", "extra": 1})
    assert p.valid and p.field_count == 2
    assert p.category == ""
    assert not validate_empty(p)


def test_native_list_is_not_object():
    p = parse([1, 2, 3])
    assert p.decoded_ok and p.decoded_type == "list"
    assert p.category == "not_object"
    assert not p.valid


def test_native_number_is_not_object():
    p = parse(7)
    assert p.decoded_ok and p.decoded_type == "int"
    assert p.category == "not_object"
    assert not p.valid


def test_simulate_valid_string():
    p = parse('{"objective": "time"}')
    assert p.valid and p.field_count == 1
    assert validate_simulate(p, OBJECTIVES)


def test_simulate_valid_native_dict():
    p = parse({"objective": "cost"})
    assert p.valid and validate_simulate(p, OBJECTIVES)


def test_simulate_wrong_objective_rejected():
    p = parse('{"objective": "speed"}')
    assert p.valid and not validate_simulate(p, OBJECTIVES)


def test_simulate_empty_object_rejected():
    p = parse("{}")
    assert p.valid and not validate_simulate(p, OBJECTIVES)


def test_simulate_extra_field_rejected():
    p = parse('{"objective": "time", "mode": "fast"}')
    assert p.valid and not validate_simulate(p, OBJECTIVES)


def test_simulate_scalar_string_rejected():
    p = parse('"time"')
    assert p.decoded_ok and p.decoded_type == "str"
    assert p.category == "not_object"
    assert not p.valid and not validate_simulate(p, OBJECTIVES)


def test_dataclass_defaults_are_missing():
    p = ParsedArguments()
    assert p.missing and not p.valid
    assert p.category == "missing"
