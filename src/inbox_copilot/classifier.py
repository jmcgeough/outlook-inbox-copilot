"""Classify emails by project, stage and urgency.

Two engines share one output format:
  * RuleClassifier: keyword scoring driven by taxonomy.yaml. Free, fast, explainable,
    and runs offline. This is what the demo uses.
  * LLMClassifier: sends the email plus the taxonomy to a model (Azure OpenAI by
    default) and asks for strict JSON. Falls back to the rules engine on any error.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from .models import Classification, Email

DEFAULT_TAXONOMY = Path(__file__).with_name("taxonomy.yaml")
FALLBACK_PROJECT = "General / Admin"
FALLBACK_STAGE = "Admin / Other"

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

NEXT_ACTIONS = {
    "Concept & Brief": "Review the brief and reply with feedback or questions.",
    "Packaging & Label": "Review the proof and approve or send markups to the printer.",
    "Compliance (TTB/COLA)": "Check the TTB/COLA status and send any corrections to compliance.",
    "Pricing & Programming": "Confirm pricing or programming details with sales and finance.",
    "Production & Bottling": "Confirm supply, bottling dates or inventory with operations.",
    "Launch & Distribution": "Update the distributor or retailer and confirm launch timing.",
    "Reporting & Insights": "Skim the numbers and note anything to raise in the weekly recap.",
    "Admin / Other": "Read when you have time; no brand action needed.",
}


def load_taxonomy(path: str | Path | None = None) -> dict:
    with open(path or DEFAULT_TAXONOMY, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _count_hits(text: str, keywords: list[str]) -> list[str]:
    hits = []
    for kw in keywords:
        if re.search(rf"\b{re.escape(kw.lower())}", text):
            hits.append(kw)
    return hits


def find_deadline(text: str, received: datetime) -> date | None:
    """Find the earliest explicit deadline such as 'by Friday', 'due 12/8' or 'EOD'."""
    found: list[date] = []
    start = received.date()

    if re.search(r"\b(eod|end of day|today)\b", text):
        found.append(start)
    if "tomorrow" in text:
        found.append(start + timedelta(days=1))

    for m in re.finditer(r"\b(?:by|due|before|no later than)\s+(\w+)", text):
        word = m.group(1)
        if word in WEEKDAYS:
            delta = (WEEKDAYS.index(word) - start.weekday()) % 7 or 7
            found.append(start + timedelta(days=delta))

    for m in re.finditer(r"\b(?:by|due|before|deadline:?)\s+(\d{1,2})/(\d{1,2})\b", text):
        month, day = int(m.group(1)), int(m.group(2))
        try:
            d = date(start.year, month, day)
            if d < start:
                d = date(start.year + 1, month, day)
            found.append(d)
        except ValueError:
            pass

    return min(found) if found else None


class RuleClassifier:
    method = "rules"

    def __init__(self, taxonomy: dict | None = None):
        self.tax = taxonomy or load_taxonomy()

    def classify(self, email: Email) -> Classification:
        text = email.text
        reasons: list[str] = []

        # Project: most keyword hits wins
        project, best = FALLBACK_PROJECT, 0
        for name, spec in self.tax["projects"].items():
            hits = _count_hits(text, spec.get("keywords", []))
            if len(hits) > best:
                project, best = name, len(hits)
                proj_hits = hits
        if best:
            reasons.append(f"project keywords: {', '.join(proj_hits)}")

        # Stage: most hits wins; ties go to the later lifecycle stage
        stage, best = None, 0
        for name, spec in self.tax["stages"].items():
            hits = _count_hits(text, spec.get("keywords", []))
            if hits and len(hits) >= best:
                stage, best = name, len(hits)
                stage_hits = hits
        if stage:
            reasons.append(f"stage keywords: {', '.join(stage_hits)}")
        else:
            stage = FALLBACK_STAGE

        urgency, why = self._urgency(email, text)
        reasons.extend(why)

        return Classification(
            email_id=email.id,
            project=project,
            stage=stage,
            urgency=urgency,
            reasons=reasons,
            next_action=NEXT_ACTIONS.get(stage, "Review and reply."),
            method=self.method,
        )

    def _urgency(self, email: Email, text: str) -> tuple[str, list[str]]:
        u = self.tax["urgency"]
        why: list[str] = []

        high = _count_hits(text, u["high_keywords"])
        low = _count_hits(text, u["low_keywords"])
        vip = email.sender_domain in u["vip_domains"] or email.sender.lower() in u["vip_senders"]
        deadline = find_deadline(text, email.received)
        soon = deadline is not None and (deadline - email.received.date()).days <= u["deadline_window_days"]

        if high:
            why.append(f"urgent language: {', '.join(high)}")
        if soon:
            why.append(f"deadline {deadline.isoformat()} is within {u['deadline_window_days']} days")
        if vip:
            why.append(f"VIP sender: {email.sender}")
        if low:
            why.append(f"low-priority signals: {', '.join(low)}")

        if high or soon:
            return "High", why
        if low and not vip:
            return "Low", why
        return "Medium", why


class LLMClassifier:
    """Model-backed classifier. Uses Azure OpenAI when these env vars are set:
    AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, AZURE_OPENAI_DEPLOYMENT.
    """

    method = "llm"

    def __init__(self, taxonomy: dict | None = None):
        self.tax = taxonomy or load_taxonomy()
        self.fallback = RuleClassifier(self.tax)
        from openai import AzureOpenAI  # optional dependency

        self.client = AzureOpenAI(
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )
        self.deployment = os.environ["AZURE_OPENAI_DEPLOYMENT"]

    def _prompt(self, email: Email) -> str:
        return (
            "You triage email for an associate brand manager at a wine company.\n"
            f"Projects: {list(self.tax['projects'])}\n"
            f"Stages: {list(self.tax['stages'])}\n"
            "Urgency: High (deadline within 2 days, a rejection, a stockout or an explicit ask for "
            "speed), Medium (needs a reply or action), Low (FYI, newsletters).\n"
            "Return only JSON with keys project, stage, urgency, next_action, reasons (list).\n\n"
            f"From: {email.sender}\nReceived: {email.received.isoformat()}\n"
            f"Subject: {email.subject}\n\n{email.body[:4000]}"
        )

    def classify(self, email: Email) -> Classification:
        try:
            resp = self.client.chat.completions.create(
                model=self.deployment,
                messages=[{"role": "user", "content": self._prompt(email)}],
                response_format={"type": "json_object"},
                temperature=0,
            )
            data = json.loads(resp.choices[0].message.content)
            if data["project"] not in self.tax["projects"] or data["stage"] not in self.tax["stages"]:
                raise ValueError("model returned a label outside the taxonomy")
            if data["urgency"] not in ("High", "Medium", "Low"):
                raise ValueError("bad urgency")
            return Classification(
                email_id=email.id,
                project=data["project"],
                stage=data["stage"],
                urgency=data["urgency"],
                reasons=list(data.get("reasons", [])),
                next_action=data.get("next_action", ""),
                method=self.method,
            )
        except Exception as exc:  # keep the inbox moving even if the model fails
            result = self.fallback.classify(email)
            result.reasons.append(f"LLM fallback: {exc}")
            return result


def get_classifier(taxonomy: dict | None = None):
    if os.environ.get("INBOX_COPILOT_ENGINE", "rules").lower() == "llm":
        return LLMClassifier(taxonomy)
    return RuleClassifier(taxonomy)
