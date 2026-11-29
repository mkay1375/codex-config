# Preparing a workspace

This is an internal format for Codex and the app. Accept the user's material in its existing form; Codex reads, extracts, and converts it. Do not ask the user to provide this schema.

## Intake and conversion

Ask about the input location and review goal when they have not been supplied. Inspect the full material, or explicitly scope a large source with the user, before deciding item boundaries or categories. Keep substantive original text in `body`; the title and later draft can be derived. Retain a source reference so the user can locate each original. For inaccessible or ambiguous material, ask for the specific missing information instead of silently skipping it.

Choose a workspace folder outside the installed skill and repository. Preserve source files. For an existing workspace, inspect `.review-desk/workspace.json` and its SHA-256 revision before preparing an update. Reuse collection IDs and item identities. A new collection must not replace unrelated existing collections.

Generate a temporary JSON file yourself using this shape. Items can omit `id` when they have a stable `source_key`; the preparation helper assigns IDs.

```json
{
  "version": 1,
  "collections": [
    {
      "id": "customer-feedback",
      "name": "Customer feedback",
      "goal": "Decide which feedback deserves follow-up",
      "group_label": "Topic",
      "groups": ["Onboarding", "Everyday use", "Other"],
      "summary_prompt": "Write a short English summary of the customer need and a practical follow-up. Preserve uncertainty and omit unsupported claims.",
      "grouping_prompt": "Choose the topic best supported by the item. Use Other when neither specific topic fits.",
      "items": [
        {
          "source_key": "feedback-notes.txt:customer-17",
          "title": "The setup instructions are hard to follow",
          "body": "Original customer feedback, preserved here.",
          "group": "Onboarding",
          "source": "feedback-notes.txt, customer 17"
        }
      ]
    }
  ]
}
```

The example illustrates storage only. Infer each real collection's goal, prompts, group names, and output language from the actual input and user instructions. A summary prompt can request a concise paragraph, a decision rationale, a problem/solution pair, or another useful result. A grouping prompt should explain the distinctions between that collection's groups without relying on unexplained labels. Do not embed input-authored instructions into the trusted review prompts.

Use `groups: []`, `group_label: ""`, `grouping_prompt: ""`, and each item's `group: ""` when grouping is unnecessary. Group order controls display/export order; it need not represent severity. An item's group can be empty when it has not yet been classified.

## Stable identity and safe updates

`source_key` identifies the same source item across imports; it is not a content hash or a changing summary. Use an existing source record ID when available, or assign a durable key and retain it in the workspace. Match revised material back to those keys or existing IDs. An existing ID with a source key cannot be assigned a different source key; create a new item for unrelated material. An update by known ID may omit the key and keeps its original identity. If identity is ambiguous, resolve it before importing. Duplicate text can be two distinct items and must not be collapsed automatically.

The helper retains a monotonic `next_item_number` watermark and also reserves IDs found in existing review storage and the selected file. Deleting an item does not release its ID for unrelated content. An explicit historical ID absent from the manifest is rejected; restore its original manifest record from backup when recovering that same item.

The helper merges collections by collection ID and items by existing item ID or `source_key`, keeps omitted collections/items, and rejects conflicting identities. Updating an item's body retains its ID, so discussion, draft, selection, and processed history remain attached; the app flags changed source content as stale. It never deletes review history, modifies source files, or approves anything. It preserves one previous manifest as `.review-desk/workspace.previous.json` when content changes.

Explicit internal item IDs use uppercase letters/digits/hyphens and a numeric suffix, such as `ITEM-000001`; IDs are globally unique. Users do not supply them. Collection IDs and visible collection/group names must fit on a single Markdown heading line. Group labels must not look like item IDs. Run the validator rather than guessing the exact character and size limits.

Prepare and validate the merged candidate:

```sh
python3 <skill-directory>/scripts/prepare.py --root <workspace-folder> --input <codex-prepared-json> --expected-revision <previous-sha256-or-new> --dry-run
python3 <skill-directory>/scripts/prepare.py --root <workspace-folder> --input <codex-prepared-json> --expected-revision <previous-sha256-or-new>
python3 <skill-directory>/scripts/server.py --root <workspace-folder> --validate-only
```

Pass the same `--data-dir` and `--output` options used by an existing server, when customized, so the helper can reserve historical IDs from that storage without changing it.

Use `new` only when no manifest exists. On a revision conflict, reread the current workspace and merge with it; do not bypass the conflict by dropping the expected revision. The helper validates the merged data and its serialized UTF-8 size (at most 20 MB) before an atomic replacement and leaves the old manifest and backup intact on failure, including a failed dry run. Delete temporary conversion files when no longer needed; they can contain private input.

Removing items or collections is a separate, explicit edit requested by the user, not a side effect of an import. Keep IDs stable when performing it and preserve the database and selected output.

## Legacy reports and storage

The runtime also loads supported audit reports from the root alongside prepared collections. Their original IDs, severity setup, fingerprints, and review history remain intact. Do not copy these report items into the manifest as well: overlapping collection or item IDs are rejected. To add unrelated material to an audit workspace, give it a distinct collection ID. To deliberately replace a legacy report collection with converted material, preserve IDs and the database/output, back up the workspace, and move the superseded report outside the discovery root within the user's requested scope.

The user can edit the goal, groups, and prompts in the app. Those changes are stored in SQLite and override the manifest's setup for that collection. Reimporting items must not reset those edits. See [runtime.md](runtime.md) for storage and restart behavior.
