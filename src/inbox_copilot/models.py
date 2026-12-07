from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Email:
    id: str
    sender: str
    subject: str
    body: str
    received: datetime
    has_attachments: bool = False

    @property
    def text(self) -> str:
        return f"{self.subject}\n{self.body}".lower()

    @property
    def sender_domain(self) -> str:
        return self.sender.split("@")[-1].lower()


@dataclass
class Classification:
    email_id: str
    project: str
    stage: str
    urgency: str  # High | Medium | Low
    reasons: list[str] = field(default_factory=list)
    next_action: str = ""
    method: str = "rules"  # rules | llm

    def categories(self, actions: dict) -> list[str]:
        prefixes = actions["category_prefixes"]
        return [
            f"{prefixes['project']}{self.project}",
            f"{prefixes['stage']}{self.stage}",
            actions["urgency_categories"][self.urgency],
        ]
