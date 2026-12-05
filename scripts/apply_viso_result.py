"""Apply a Viso result from a GitHub Actions event to the public recommendations."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

STATUS = {
    "favourable": "Gentler surf for whitewater practice",
    "mixed": "Conditions look mixed",
    "unfavourable": "Look for gentler waves elsewhere",
    "insufficient_evidence": "Insufficient visible evidence",
}
FILENAME = re.compile(r"([a-z][a-z0-9-]*)_(\d{8}T\d{6}Z)\.mp4")


def apply(event, data, received_at):
    if event.get("action") != "viso_result":
        raise ValueError("Expected the viso_result event")
    payload = event["client_payload"]
    filename = FILENAME.fullmatch(payload["filename"])
    if not filename:
        raise ValueError("Expected a beach ID and UTC capture time in the clip filename")
    beach_id, captured = filename.groups()
    captured_at = datetime.strptime(captured, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    if captured_at > received_at + timedelta(minutes=5):
        raise ValueError("Capture timestamp is in the future")

    beach = next((item for item in data["beaches"] if item["id"] == beach_id), None)
    if beach is None:
        raise ValueError("Unknown beach ID")
    if beach.get("capturedAt") and captured_at <= datetime.fromisoformat(beach["capturedAt"]):
        return False

    tags = payload["tags"]
    if not isinstance(tags, list) or any(not isinstance(tag, str) for tag in tags):
        raise ValueError("Viso tags must be a JSON array of strings")
    matches = STATUS.keys() & set(tags)
    if len(matches) != 1:
        raise ValueError("Expected exactly one surf suitability tag")

    summary = payload["summary"]
    if not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 1000:
        raise ValueError("Expected a short, non-empty summary")
    suitability = matches.pop()
    levels = payload.get("skillLevels", {})
    if any(level not in STATUS for level in levels.values()):
        raise ValueError("Invalid skill-level suitability")
    beach.update(
        skillLevels={"beginner": suitability, **levels},
        suitability=suitability,
        recommendation=STATUS[suitability],
        explanation=summary.strip(),
        source="viso",
        capturedAt=captured_at.isoformat(),
        analysedAt=received_at.isoformat(),
    )
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("event", type=Path)
    parser.add_argument("--data", type=Path, default=Path("recommendations.json"))
    args = parser.parse_args()
    try:
        event = json.loads(args.event.read_text(encoding="utf-8"))
        if "inputs" in event:
            inputs = event["inputs"]
            event = {
                "action": "viso_result",
                "client_payload": {
                    "filename": inputs["filename"],
                    "tags": [inputs["suitability"]],
                    "summary": inputs["summary"],
                    "skillLevels": {
                        skill: inputs[skill]
                        for skill in ("intermediate", "advanced")
                        if inputs.get(skill) not in (None, "not_reported")
                    },
                },
            }
        data = json.loads(args.data.read_text(encoding="utf-8"))
        if apply(event, data, datetime.now(timezone.utc)):
            temporary = args.data.with_suffix(".tmp")
            temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temporary.replace(args.data)
        else:
            print("Ignoring an already published or older capture.")
    except (TypeError, KeyError, ValueError) as error:
        parser.exit(1, f"Unable to publish Viso result: {error}\n")


if __name__ == "__main__":
    main()
