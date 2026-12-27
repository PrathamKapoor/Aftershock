"""Run bounded NVIDIA probes and print only sanitized response metadata."""

import argparse
import getpass
import json
import os
import re
import sys
import time
import warnings
from unittest.mock import patch

from event_io import example
from service import agent, intake
from service.tool_arguments import (
    MISSING,
    parse_tool_arguments,
    validate_simulate,
)


def identifier(value):
    if isinstance(value, str) and re.fullmatch(
        r"[a-zA-Z0-9][\w./:-]{0,127}", value, re.ASCII
    ):
        return value
    return None


def arguments(call, name):
    function = call.get("function") if isinstance(call, dict) else None
    raw = function.get("arguments", MISSING) if isinstance(function, dict) else MISSING
    parsed = parse_tool_arguments(raw)
    if name in ("lookup_schedule", "inspect_commitments"):
        valid = parsed.valid and parsed.value == {"scope": "current_event"}
    elif name == "simulate":
        valid = validate_simulate(parsed, agent._OBJECTIVES)
    else:
        valid = False
    return {
        "valid": valid,
        "type": parsed.raw_type,
        "missing": parsed.missing,
        "null": parsed.null,
        "blank": parsed.blank,
        "decoded": parsed.decoded_ok,
        "decoded_type": parsed.decoded_type,
        "field_count": parsed.field_count,
        "double_encoded": parsed.double_encoded,
        "category": parsed.category if not valid else "",
    }


def metadata(data, status, payload, key):
    # Scrub known secret values as well as credential-shaped substrings.
    def safe(value):
        if isinstance(value, str):
            value = re.sub(
                r"(?i)(?:nvapi-|bearer\s+)\S+",
                "[redacted]",
                value.replace(key, "[redacted]"),
            )
        return value

    data = data if isinstance(data, dict) else {}
    first = data.get("choices")
    first = (
        first[0]
        if isinstance(first, list) and first and isinstance(first[0], dict)
        else {}
    )
    message = first.get("message")
    message = message if isinstance(message, dict) else {}
    calls = message.get("tool_calls")
    usage = data.get("usage")
    usage = usage if isinstance(usage, dict) else {}
    details = usage.get("completion_tokens_details")
    error = data.get("error", data.get("detail"))
    error = error if isinstance(error, dict) else {}
    raw_message = error.get("message", data.get("message"))
    raw_message = safe(raw_message) if isinstance(raw_message, str) else ""
    # Retain diagnostic terms from arbitrary provider text. Quoted values,
    # opaque identifiers and request fragments are suppressed.
    allowed = set(
        (
            "invalid request validation error unsupported unknown parameter expected "
            "model tool tools tool_choice response_format required auto none reasoning_effort "
            "chat_template_kwargs max_tokens temperature json schema unauthorized forbidden "
            "authentication authorization token api key expired incorrect missing quota "
            "credit credits exceeded insufficient rate limit too many requests "
            "not allowed found server unavailable internal timeout access denied "
            "billing payment permission enabled disabled parallel_tool_calls"
        ).split()
    )
    words = re.findall(r"[a-z_]+", raw_message.lower())
    safe_message = " ".join(
        word if word in allowed else "[redacted]" for word in words[:36]
    )
    safe_message = re.sub(r"(?:\[redacted\] )+\[redacted\]", "[redacted]", safe_message)
    category = {
        401: "authentication",
        403: "authorization",
        402: "credits_or_billing",
        404: "unknown_model_or_route",
        429: "rate_limit_or_quota",
    }.get(status)
    if status in (400, 422):
        category = (
            "unsupported_parameter"
            if re.search(
                r"unsupported|not supported|unknown parameter|extra inputs",
                raw_message,
                re.I,
            )
            else "invalid_request"
        )
    if status and status >= 500:
        category = "provider_error"
    reported = []
    for call in calls if isinstance(calls, list) else []:
        function = call.get("function") if isinstance(call, dict) else None
        name = function.get("name") if isinstance(function, dict) else None
        safe_name = (
            name
            if name in ("lookup_schedule", "inspect_commitments", "simulate")
            else "[unrecognized]"
        )
        info = arguments(call, name)
        reported.append(
            {
                "name": safe_name,
                "arguments_valid": info["valid"],
                "arguments_type": info["type"],
                "arguments_missing": info["missing"],
                "arguments_null": info["null"],
                "arguments_blank": info["blank"],
                "arguments_decoded": info["decoded"],
                "arguments_decoded_type": info["decoded_type"],
                "arguments_field_count": info["field_count"],
                "arguments_double_encoded": info["double_encoded"],
                "arguments_category": info["category"],
            }
        )
    result = dict(
        http_status=status,
        category=category,
        provider_error_code=identifier(safe(error.get("code") or error.get("type")))
        if status and status >= 400
        else None,
        provider_error_message=safe_message or None,
        requested_model=payload["model"],
        returned_model=identifier(safe(data.get("model"))),
        finish_reason=identifier(safe(first.get("finish_reason"))),
        usage={
            k: usage[k]
            for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            if type(usage.get(k)) is int
        },
        content_present=bool(message.get("content")),
        reasoning_present=bool(
            message.get("reasoning_content") or message.get("reasoning")
        ),
        tool_calls_present=bool(calls),
        tool_calls=reported,
        tool_choice=payload.get("tool_choice"),
        max_tokens=payload.get("max_tokens"),
        reasoning_effort=payload.get("reasoning_effort"),
    )
    if isinstance(details, dict) and type(details.get("reasoning_tokens")) is int:
        result["usage"]["reasoning_tokens"] = details["reasoning_tokens"]
    identity = intake.model_identity(payload["model"], data.get("model"))
    result["model_identity"] = identity
    if status and status < 300:
        if not message:
            result["category"] = "invalid_response_shape"
        elif identity in ("missing", "mismatch"):
            result["category"] = "model_identity_" + identity
        elif first.get("finish_reason") == "length":
            result["category"] = "max_tokens_exhausted"
    return result


def run(key, through, choice, effort, protocol="native"):
    stage = "A"
    last = {}
    count = 0
    normal_post = intake._post

    def report(payload, data, status, elapsed, failure):
        nonlocal last
        last = metadata(data, status, payload, key)
        if failure and not last["category"]:
            last["category"] = failure
        print(
            json.dumps(dict(stage=stage, elapsed_ms=round(elapsed * 1000), **last)),
            flush=True,
        )

    def post(payload, remaining):
        nonlocal count, stage
        if count >= 11:
            raise RuntimeError("Diagnostic request limit reached")
        count += 1
        if stage in ("E", "F") and any(
            message.get("role") == "system" and message.get("content") == agent._SYSTEM
            for message in payload.get("messages", [])
        ):
            stage = "F"
        payload = dict(payload)
        if effort:
            payload["reasoning_effort"] = effort
        if payload.get("tool_choice") == "required":
            payload["tool_choice"] = choice
        data = normal_post(payload, remaining)
        if last.get("category"):
            raise RuntimeError("Response metadata failed validation")
        return data

    def probe(messages, **options):
        return post(
            dict(
                model=intake.selected_model(),
                messages=messages,
                temperature=0,
                **intake.request_options(),
                **options,
            ),
            12,
        )["choices"][0]["message"]

    activity = intake.Investigation(
        time.monotonic() + 80, lambda *_: None, observe=report, key=key
    )
    token = intake.active.set(activity)
    protocol_token = intake.protocol_override.set(protocol)
    try:
        message = probe([{"role": "user", "content": "Reply with READY."}])
        if (message.get("content") or "").strip() != "READY":
            raise ValueError("Basic completion check failed")
        if through == stage:
            return
        stage = "B"
        message = probe(
            [
                {
                    "role": "user",
                    "content": 'Return only the JSON object {"ready":true}.',
                }
            ],
            response_format={"type": "json_object"},
        )
        if json.loads(message.get("content") or "") != {"ready": True}:
            raise ValueError("Structured JSON check failed")
        if through == stage:
            return

        def tool_probe(mode):
            nonlocal stage
            intake.protocol_override.set(mode)
            turns = [
                {
                    "role": "user",
                    "content": "Call lookup_schedule once with scope current_event, then return JSON with room set to the room returned.",
                }
            ]

            def request(choice):
                payload = {
                    "model": intake.selected_model(),
                    "messages": turns,
                    "temperature": 0,
                    **intake.request_options(),
                    "tools": intake._TOOLS[:1],
                    "tool_choice": choice,
                }
                with patch.object(intake, "_post", post):
                    return intake.protocol_post(payload, 12)["choices"][0]["message"]

            stage = "C"
            message = request("required")
            calls = message.get("tool_calls")
            if (
                not isinstance(calls, list)
                or len(calls) != 1
                or calls[0].get("function", {}).get("name") != "lookup_schedule"
                or not arguments(calls[0], "lookup_schedule")["valid"]
            ):
                last["category"] = "tool_argument_validation_failed"
                raise ValueError("Tool call check failed")
            if through == "C":
                return
            stage = "D"
            turns.extend(
                [
                    {
                        "role": "assistant",
                        "content": message.get("content"),
                        "tool_calls": calls,
                    },
                    {
                        "role": "tool",
                        "tool_call_id": calls[0]["id"],
                        "content": json.dumps({"room": "Reef"}),
                    },
                ]
            )
            message = request("none")
            if message.get("tool_calls") or not re.search(
                r"\bReef\b", message.get("content") or ""
            ):
                last["category"] = "tool_continuation_failed"
                raise ValueError("Tool continuation check failed")

        try:
            tool_probe(protocol)
        except (RuntimeError, ValueError, TypeError, KeyError, IndexError):
            category = last.get("category") or "tool_response_invalid"
            if protocol != "native" or category not in (
                "unsupported_parameter",
                "invalid_request",
                "invalid_response_shape",
                "tool_response_invalid",
                "tool_argument_validation_failed",
                "tool_continuation_failed",
            ):
                raise
            print(
                json.dumps(
                    {"stage": stage, "native_failed": category, "fallback": "json"}
                ),
                flush=True,
            )
            protocol = "json"
            tool_probe(protocol)
        if through in ("C", "D"):
            return
        stage = "E"
        activity.requests = 0
        activity.deadline = time.monotonic() + 25
        event = example("harbour")
        note = "A closes 10:00\u201314:00. Keep the keynote at ten if possible"
        with (
            patch.object(intake, "_post", post),
            patch.object(intake, "configured", return_value=True),
        ):
            if through == "E":
                result, _ = intake.interpret(note, event)
                passed = result == [{"room": "A", "start": 600, "end": 840}]
            else:
                result = agent.investigate(
                    note, {"event": event}, activity.emit, meter=activity
                )
                passed = (
                    result["closures"] == [{"room": "A", "start": 600, "end": 840}]
                    and result["objective"] == "time"
                    and result["recommended"] == "B10"
                    and any(o["tool"] == "simulate" for o in result["observations"])
                )
        if not passed:
            last["category"] = (
                "intake_canary_failed"
                if through == "E"
                else "investigate_canary_failed"
            )
            raise ValueError("Aftershock canary check failed")
    except (RuntimeError, ValueError, TypeError, KeyError, IndexError):
        print(
            json.dumps(
                dict(
                    stage=stage,
                    passed=False,
                    requests=count,
                    classification=last.get("category")
                    or "parser_or_canary_validation",
                )
            )
        )
        return 1
    finally:
        intake.protocol_override.reset(protocol_token)
        intake.active.reset(token)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", choices="ABCDEF", default="F")
    parser.add_argument(
        "--tool-choice", choices=("required", "auto"), default="required"
    )
    parser.add_argument("--reasoning-effort", choices=("none", "low", "high"))
    parser.add_argument(
        "--protocol",
        choices=("native", "json"),
        default=os.getenv("AFTERSHOCK_PROTOCOL", "native"),
    )
    args = parser.parse_args()
    key = os.getenv("AFTERSHOCK_API_KEY", "").strip()
    if not key:
        if not sys.stdin.isatty():
            parser.exit(
                2, "Set AFTERSHOCK_API_KEY or run from an interactive terminal.\n"
            )
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                key = getpass.getpass(
                    "Dedicated NVIDIA application key (hidden): "
                ).strip()
        except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
            parser.exit(2, "Masked key entry unavailable or canceled.\n")
    if not key:
        parser.exit(2, "Application key required.\n")
    status = run(
        key, args.through, args.tool_choice, args.reasoning_effort, args.protocol
    )
    if not status:
        print(json.dumps({"passed": True, "through": args.through}))
    return status or 0


if __name__ == "__main__":
    sys.exit(main())
