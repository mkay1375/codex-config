---
name: issue-desk
description: Open existing Issue Desk audit reviews with Review Desk, preserving audit reports, selected issues, chats, drafts, and processed status.
---

# Issue Desk compatibility

Use [Review Desk](../review-desk/SKILL.md), which now provides this app and its workflow. Read that skill before continuing. Existing supported audit-report folders work without conversion and retain severity grouping and two-line English drafts. Reuse the same root, database, and selected file.

The compatibility command remains:

```sh
python3 <issue-desk-directory>/scripts/server.py --root <reports-folder> --port 8765
```

For new material of any format, follow Review Desk's input conversation and preparation workflow. The user does not need to write the app's internal format.
