"""Minimal Microsoft Graph client for Outlook mail.

Auth uses MSAL device code flow with delegated permissions (Mail.ReadWrite),
so it only ever touches the signed-in user's own mailbox.

Required env vars: GRAPH_CLIENT_ID, GRAPH_TENANT_ID (see .env.example).
"""
from __future__ import annotations

import os
from datetime import datetime

import requests

from .models import Email

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPES = ["Mail.ReadWrite"]


def get_token() -> str:
    import msal

    app = msal.PublicClientApplication(
        os.environ["GRAPH_CLIENT_ID"],
        authority=f"https://login.microsoftonline.com/{os.environ['GRAPH_TENANT_ID']}",
    )
    accounts = app.get_accounts()
    result = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
    if not result:
        flow = app.initiate_device_flow(scopes=SCOPES)
        print(flow["message"])  # tells the user which code to enter at microsoft.com/devicelogin
        result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        raise RuntimeError(result.get("error_description", "Sign-in failed"))
    return result["access_token"]


class OutlookMailbox:
    def __init__(self, token: str):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})

    def unread_inbox(self, top: int = 50) -> list[Email]:
        params = {
            "$filter": "isRead eq false",
            "$top": str(top),
            "$select": "id,subject,from,bodyPreview,receivedDateTime,hasAttachments",
            "$orderby": "receivedDateTime desc",
        }
        r = self.s.get(f"{GRAPH}/me/mailFolders/inbox/messages", params=params, timeout=30)
        r.raise_for_status()
        return [
            Email(
                id=m["id"],
                sender=m.get("from", {}).get("emailAddress", {}).get("address", ""),
                subject=m.get("subject") or "",
                body=m.get("bodyPreview") or "",
                received=datetime.fromisoformat(m["receivedDateTime"].replace("Z", "+00:00")),
                has_attachments=m.get("hasAttachments", False),
            )
            for m in r.json().get("value", [])
        ]

    def ensure_categories(self, names: list[str]) -> None:
        r = self.s.get(f"{GRAPH}/me/outlook/masterCategories", timeout=30)
        r.raise_for_status()
        existing = {c["displayName"] for c in r.json().get("value", [])}
        for name in names:
            if name not in existing:
                self.s.post(
                    f"{GRAPH}/me/outlook/masterCategories",
                    json={"displayName": name, "color": "preset7"},
                    timeout=30,
                ).raise_for_status()

    def tag(self, message_id: str, categories: list[str], flag: bool) -> None:
        body: dict = {"categories": categories}
        if flag:
            body["flag"] = {"flagStatus": "flagged"}
        self.s.patch(f"{GRAPH}/me/messages/{message_id}", json=body, timeout=30).raise_for_status()

    def folder_id(self, display_name: str) -> str:
        r = self.s.get(
            f"{GRAPH}/me/mailFolders",
            params={"$filter": f"displayName eq '{display_name}'"},
            timeout=30,
        )
        r.raise_for_status()
        hits = r.json().get("value", [])
        if hits:
            return hits[0]["id"]
        r = self.s.post(f"{GRAPH}/me/mailFolders", json={"displayName": display_name}, timeout=30)
        r.raise_for_status()
        return r.json()["id"]

    def move(self, message_id: str, folder_id: str) -> None:
        self.s.post(
            f"{GRAPH}/me/messages/{message_id}/move",
            json={"destinationId": folder_id},
            timeout=30,
        ).raise_for_status()
