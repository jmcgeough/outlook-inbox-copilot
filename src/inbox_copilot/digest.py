"""Build a Markdown daily digest: what is urgent, grouped by project and stage."""
from __future__ import annotations

from collections import Counter, defaultdict

from .models import Classification, Email

ORDER = {"High": 0, "Medium": 1, "Low": 2}


def build_digest(pairs: list[tuple[Email, Classification]], title: str = "Inbox Copilot digest") -> str:
    lines = [f"# {title}", ""]
    urgency_counts = Counter(c.urgency for _, c in pairs)
    lines.append(
        f"**{len(pairs)} emails sorted:** {urgency_counts['High']} high, "
        f"{urgency_counts['Medium']} medium, {urgency_counts['Low']} low"
    )
    lines.append("")

    high = [(e, c) for e, c in pairs if c.urgency == "High"]
    if high:
        lines += ["## Do these first", ""]
        for e, c in high:
            lines.append(f"- **{e.subject}** ({c.project}, {c.stage})  ")
            lines.append(f"  From {e.sender}. Next step: {c.next_action}")
        lines.append("")

    lines += ["## By project", "", "| Project | Stage | Urgency | Subject |", "|:-|:-|:-|:-|"]
    by_project: dict[str, list] = defaultdict(list)
    for e, c in pairs:
        by_project[c.project].append((e, c))
    for project in sorted(by_project):
        for e, c in sorted(by_project[project], key=lambda p: ORDER[p[1].urgency]):
            lines.append(f"| {project} | {c.stage} | {c.urgency} | {e.subject} |")
    lines.append("")
    return "\n".join(lines)
