# Copilot Studio build: Inbox Copilot agent

This is the no-code version of the same agent, built in Microsoft Copilot Studio and Power Automate. It uses the same taxonomy as the Python version, so both produce the same labels.

## 1. Create the agent

In Copilot Studio, choose **Create > New agent** and skip the conversational setup. Then fill in:

**Name:** Inbox Copilot

**Description:** Sorts a brand manager's Outlook email by project, stage and urgency, and suggests the next step.

**Instructions** (paste into the Instructions box):

```
You triage email for an associate brand manager at a wine company.

For every email you receive, return only JSON with these keys:
  project: one of Cedar Bluff Cabernet, Laguna Rose, Harvest Moon Sparkling,
           Holiday Gift Packs, General / Admin
  stage: one of Concept & Brief, Packaging & Label, Compliance (TTB/COLA),
         Pricing & Programming, Production & Bottling, Launch & Distribution,
         Reporting & Insights, Admin / Other
  urgency: High, Medium or Low
  next_action: one short sentence telling the brand manager what to do
  reasons: a list of the words or facts in the email that led to your answer

Urgency rules:
  High: a deadline within 2 days, a TTB/COLA rejection, a stockout, or an explicit
        request for speed (ASAP, today, EOD).
  Medium: needs a reply or an action, or comes from a distributor, TTB, or the VP of Marketing.
  Low: newsletters, FYIs, webinars, anything marked no action needed.

If you are not sure about the project, use General / Admin. Never invent a project or stage
that is not on the list. Do not draft or send replies.
```

## 2. Add knowledge (optional)

Upload a one-page brand list (brand names, SKUs, key distributors, launch dates) as a knowledge source. This helps the agent match nicknames like "CBC" to the right project.

## 3. Build the Power Automate flow

Create an automated cloud flow:

1. **Trigger:** Office 365 Outlook, *When a new email arrives (V3)*. Folder: Inbox.
2. **Action:** *Execute Agent and wait* (Microsoft Copilot Studio connector). Agent: Inbox Copilot. Message: the subject, sender and body preview, joined together.
3. **Action:** *Parse JSON* on the agent's reply using the schema in `flow-schema.json`.
4. **Action:** Office 365 Outlook, *Assign Outlook categories* (or an HTTP request to Graph `PATCH /me/messages/{id}`) with:
   `Proj: <project>`, `Stage: <stage>`, and `Urgent`, `Follow Up` or `FYI` for the urgency.
5. **Condition:** urgency equals High
   - Yes: *Flag email (V2)*, and optionally *Post message in a chat* to yourself in Teams with the next action.
   - No: if urgency equals Low, *Move email (V2)* to the Reference folder.
6. **Scheduled flow (optional):** every weekday at 7:30 AM, collect yesterday's results from a SharePoint list or Excel table and email yourself the digest.

## 4. Test

Send yourself three or four of the emails in `data/sample_emails.json` and check that the categories, flags and folder moves match `output/classified.json` from the Python demo.

## Why two versions?

The Copilot Studio version is what a business team can own and change without IT. The Python version shows the same logic in code, with tests, an offline demo and a rules engine that works without any AI licence.
