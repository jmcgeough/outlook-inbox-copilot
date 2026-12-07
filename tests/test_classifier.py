from datetime import datetime

import pytest

from inbox_copilot.__main__ import load_sample
from inbox_copilot.classifier import RuleClassifier, find_deadline
from inbox_copilot.digest import build_digest
from inbox_copilot.models import Email

MONDAY = datetime(2026, 12, 7, 9, 0)


def make(subject, body, sender="someone@ridgelinewine.example"):
    return Email(id="t", sender=sender, subject=subject, body=body, received=MONDAY)


@pytest.fixture(scope="module")
def clf():
    return RuleClassifier()


def test_cola_rejection_is_high_compliance(clf):
    c = clf.classify(make("COLA rejected", "TTB rejected the Laguna rose label, needs a correction"))
    assert (c.project, c.stage, c.urgency) == ("Laguna Rose", "Compliance (TTB/COLA)", "High")


def test_newsletter_is_low_admin(clf):
    c = clf.classify(make("Weekly newsletter", "Industry news. Unsubscribe anytime.", "news@example.com"))
    assert (c.project, c.stage, c.urgency) == ("General / Admin", "Admin / Other", "Low")


def test_vip_sender_never_low(clf):
    c = clf.classify(make("FYI", "fyi on the Cedar Bluff placement", "rep@southernglazers.com"))
    assert c.urgency == "Medium"


def test_deadline_parsing():
    assert find_deadline("please send by tuesday", MONDAY).isoformat() == "2026-12-08"
    assert find_deadline("deadline: 12/9", MONDAY).isoformat() == "2026-12-09"
    assert find_deadline("need it eod", MONDAY).isoformat() == "2026-12-07"
    assert find_deadline("no dates here", MONDAY) is None


def test_categories_match_taxonomy(clf):
    c = clf.classify(make("Proof v3", "Harvest Moon label proof attached"))
    assert c.categories(clf.tax["actions"]) == [
        "Proj: Harvest Moon Sparkling",
        "Stage: Packaging & Label",
        "Follow Up",
    ]


def test_sample_set_runs_end_to_end(clf):
    emails = load_sample()
    pairs = [(e, clf.classify(e)) for e in emails]
    assert len(pairs) == 12
    assert sum(c.urgency == "High" for _, c in pairs) == 3
    assert "Do these first" in build_digest(pairs)
