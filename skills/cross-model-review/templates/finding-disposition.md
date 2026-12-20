```json
{
  "schema": "disposition/1",
  "review_id": "<REVIEW ID>",
  "review_sha256": "<sha256 of the review file>",
  "findings": [
    {"id": "F1", "validation": "CONFIRMED", "evidence": "<file:line read, or reproduction>", "action": "fixed", "note": null},
    {"id": "F2", "validation": "FALSE", "evidence": "<counter-evidence>", "action": "no-action", "note": null},
    {"id": "F3", "validation": "UNVERIFIED", "evidence": "<what was tried>", "action": "limitation",
     "note": "<why it cannot be verified now, and why the risk is acceptable>"}
  ],
  "decided_at": "<ISO-8601 with offset>"
}
```

The lead writes this after checking each finding. Every finding gets exactly one entry. Allowed pairs: CONFIRMED → fixed | open | limitation (MINOR only); FALSE → no-action; UNVERIFIED → open | limitation. A limitation needs a note.
