"""Only explicit, single-sentence edits can change constraints in a live note."""

import re
from copy import deepcopy

from service import Error


def confirmed(text, event, consent):
    result = deepcopy(event)
    changes = []
    seen = set()
    for raw in re.split(r"[.!?;\n]", text):
        clause = raw.strip().lower()
        if not clause:
            continue
        if re.search(r"\b(speaker|cutoff|leaves|deadline)\b", clause):
            match = re.fullmatch(
                r"(?:the )?(.+?) (?:speaker )?(?:leaves at|cutoff(?: at)?|deadline(?: at)?|must finish by) ([01]?\d|2[0-3]):([0-5]\d)",
                clause,
            )
            if not match:
                raise Error(
                    422,
                    "Speaker cutoff unclear. Use a separate sentence such as ‘Opening keynote speaker leaves at 11:30’.",
                )
            target = match[1].removeprefix("speaker ")
            matches = [
                s
                for s in result["sessions"]
                if s.get("speaker")
                and target
                in {
                    s["name"].lower(),
                    s["speaker"].lower(),
                    s["id"].lower(),
                    s["name"].lower().split()[-1],
                }
            ]
            if len(matches) != 1 or matches[0]["id"] in seen:
                raise Error(
                    422, "Speaker cutoff must identify exactly one session once."
                )
            session = matches[0]
            seen.add(session["id"])
            value = int(match[2]) * 60 + int(match[3])
            if value == 0:
                raise Error(422, "Speaker cutoff must be after midnight.")
            if session["until"] != value:
                session["until"] = value
                changes.append(
                    f"{session['name']} must finish by {int(match[2]):02}:{match[3]} IST"
                )
        elif re.search(r"\b(budget|spend|rupees|inr|paise)\b|₹", clause):
            m = re.fullmatch(
                r"(?:set )?(?:the )?budget(?: is| to| of)? (?:₹|inr )?(\d{1,8})(?: rupees| inr| paise)?",
                clause,
            )
            if ("budget",) in seen or (not m and clause != "no extra budget"):
                raise Error(
                    422,
                    "Budget unclear. Use ‘Budget 500 INR’ once, in whole rupees, or specify paise.",
                )
            seen.add(("budget",))
            value = int(m[1]) * (1 if clause.endswith(" paise") else 100) if m else 0
            if value > 1000000000:
                raise Error(422, "Budget exceeds 1 billion paise.")
            if value != event["budget"]:
                result["budget"] = value
                changes.append(f"total room budget ₹{value / 100:.2f}")
        elif not re.search(
            r"\b(closed|closes|close|shut|closure)\b", clause
        ) and not re.fullmatch(
            r"(?:disturb the )?fewest (?:sessions|changes|moves)|keep the keynote at (?:ten|10(?::00)?)(?: if possible)?|lowest cost|cheapest|time objective|cost objective|minimi[sz]e (?:cost|delay|time)|earliest",
            clause,
        ):
            raise Error(
                422,
                "Unsupported instruction. Use separate sentences for a closure, speaker cutoff, budget or objective.",
            )
        elif re.search(
            r"\b(cancel|move|reschedule|capacity|increase|decrease|ignore|pin|unlock|allow|except|skip|change|override|tomorrow|yesterday)\b",
            clause,
        ):
            raise Error(
                422,
                "Unsupported closure modifier. Edit room, date or session details in the event editor.",
            )
    if changes and not consent:
        raise Error(422, "Confirm changes: " + ", ".join(changes))
    return result if changes else None


def ground_note(text, event, consent):
    """Offer the published event window only with explicit organizer confirmation."""
    first, sep, rest = text.strip().partition(".")
    match = re.fullmatch(r"(.+?) is unavailable", first.strip(), re.I)
    if not match:
        return text
    rooms = [
        r
        for r in event["rooms"]
        if match[1].casefold() in (r["name"].casefold(), r["id"].casefold())
    ]
    if len(rooms) != 1:
        raise Error(422, "Which room is unavailable, and when?")
    start = min(s["start"] for s in event["sessions"])
    end = max(s["start"] + s["duration"] for s in event["sessions"])
    span = f"{start // 60:02d}:{start % 60:02d}–{end // 60:02d}:{end % 60:02d}"
    if end >= 1440:
        raise Error(422, "Specify an explicit closure interval before midnight.")
    if not consent:
        raise Error(
            422,
            f"Confirm changes: treat {rooms[0]['name']} as closed for the event window {span} IST.",
        )
    rest = re.sub(
        r"^keep the keynote at 10 am if possible\.?$",
        "Keep the keynote at ten if possible",
        rest.strip(),
        flags=re.I,
    )
    rest = re.sub(
        r"^minimize the number of sessions that need to change\.?$",
        "Disturb the fewest sessions",
        rest,
        flags=re.I,
    )
    return f"{rooms[0]['id']} closes {span}. {rest}"
