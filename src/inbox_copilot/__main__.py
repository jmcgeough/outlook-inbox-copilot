"""Command line entry point.

  python -m inbox_copilot demo          Sort the sample emails offline and print a digest
  python -m inbox_copilot live          Preview what would happen to your real unread mail
  python -m inbox_copilot live apply    Tag, flag and file your real unread mail
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from .classifier import get_classifier, load_taxonomy
from .digest import build_digest
from .models import Email

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "data" / "sample_emails.json"
OUT = ROOT / "output"


def load_sample() -> list[Email]:
    raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
    return [
        Email(
            id=m["id"],
            sender=m["sender"],
            subject=m["subject"],
            body=m["body"],
            received=datetime.fromisoformat(m["received"]),
            has_attachments=m.get("has_attachments", False),
        )
        for m in raw
    ]


def run_demo() -> None:
    tax = load_taxonomy()
    clf = get_classifier(tax)
    emails = load_sample()
    pairs = [(e, clf.classify(e)) for e in emails]

    OUT.mkdir(exist_ok=True)
    results = [
        {
            "id": e.id,
            "subject": e.subject,
            "project": c.project,
            "stage": c.stage,
            "urgency": c.urgency,
            "outlook_categories": c.categories(tax["actions"]),
            "next_action": c.next_action,
            "reasons": c.reasons,
        }
        for e, c in pairs
    ]
    (OUT / "classified.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    digest = build_digest(pairs, title="Inbox Copilot digest (sample data)")
    (OUT / "digest.md").write_text(digest, encoding="utf-8")
    print(digest)
    print(f"Wrote {OUT / 'classified.json'} and {OUT / 'digest.md'}")


def run_live(apply: bool) -> None:
    from .graph_client import OutlookMailbox, get_token

    tax = load_taxonomy()
    actions = tax["actions"]
    clf = get_classifier(tax)
    box = OutlookMailbox(get_token())
    emails = box.unread_inbox()
    pairs = [(e, clf.classify(e)) for e in emails]

    if apply:
        all_cats = sorted({cat for _, c in pairs for cat in c.categories(actions)})
        box.ensure_categories(all_cats)
        ref_folder = box.folder_id(actions["move_low_to_folder"]) if actions.get("move_low_to_folder") else None
        for e, c in pairs:
            box.tag(e.id, c.categories(actions), flag=actions["flag_high_urgency"] and c.urgency == "High")
            if ref_folder and c.urgency == "Low":
                box.move(e.id, ref_folder)
        print(f"Applied categories to {len(pairs)} emails.")
    else:
        print("Preview only. Nothing in your mailbox was changed. Add 'apply' to make changes.\n")

    print(build_digest(pairs))


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else "demo"
    if cmd == "demo":
        run_demo()
    elif cmd == "live":
        run_live(apply=len(argv) > 1 and argv[1] == "apply")
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
