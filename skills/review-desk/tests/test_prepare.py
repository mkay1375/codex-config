import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


spec = importlib.util.spec_from_file_location('prepare_review', Path(__file__).resolve().parents[1] / 'scripts/prepare.py')
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


def collection(ident='notes', keys=('one', 'two')):
    return dict(id=ident, name=ident.title(), goal='Choose ideas to try.', group_label='Theme',
                groups=['Learning', 'Habits'], summary_prompt='Summarize the idea and next step in one sentence.',
                grouping_prompt='Choose Learning for learning ideas and Habits for routines.',
                items=[dict(source_key=key, title=key.title(), body='Original text for ' + key,
                            group='Learning', source='notes.txt') for key in keys])


def document(*collections):
    return dict(version=1, collections=list(collections))


class Preparation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = self.root / '.review-desk/workspace.json'

    def tearDown(self):
        self.tmp.cleanup()

    def test_reimport_keeps_ids_unseen_items_collections_and_originals(self):
        first = prepare.prepare(self.root, document(collection(), collection('other', ('three',))), 'new')
        previous = json.loads(self.path.read_text())
        changed = collection(keys=('one', 'four'))
        changed['items'][0]['body'] = 'Revised original source text.'
        prepare.prepare(self.root, document(changed), first['revision'])
        updated = json.loads(self.path.read_text())
        old_items = previous['collections'][0]['items']
        new_items = updated['collections'][0]['items']
        self.assertEqual(new_items[0]['id'], old_items[0]['id'])
        self.assertEqual(new_items[0]['body'], 'Revised original source text.')
        self.assertEqual(new_items[1], old_items[1])
        self.assertEqual(updated['collections'][1], previous['collections'][1])
        self.assertEqual(len({item['id'] for group in updated['collections'] for item in group['items']}), 4)
        self.assertEqual(json.loads((self.path.parent/'workspace.previous.json').read_text()), previous)
        self.assertFalse((self.path.parent/'review.sqlite3').exists())

    def test_conflict_and_invalid_data_never_replace_existing_manifest(self):
        first = prepare.prepare(self.root, document(collection()), 'new')
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Workspace changed'):
            prepare.prepare(self.root, document(collection()), 'new')
        bad = collection(keys=('one',))
        bad['items'][0]['body'] = ''
        with self.assertRaises(ValueError):
            prepare.prepare(self.root, document(bad), first['revision'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse((self.path.parent/'workspace.previous.json').exists())

    def test_ambiguous_identity_rejected_instead_of_combining_items(self):
        duplicate = collection(keys=('one', 'one'))
        with self.assertRaisesRegex(ValueError, 'Duplicate prepared source_key'):
            prepare.prepare(self.root, document(duplicate), 'new')
        self.assertFalse(self.path.exists())
        first = prepare.prepare(self.root, document(collection()), 'new')
        current = json.loads(self.path.read_text())
        conflict = collection(keys=('one',))
        conflict['items'][0]['id'] = 'ITEM-999999'
        with self.assertRaisesRegex(ValueError, 'ID conflicts'):
            prepare.prepare(self.root, document(conflict), first['revision'])
        self.assertEqual(json.loads(self.path.read_text()), current)

    def test_dry_run_validates_without_creating_manifest_or_database(self):
        result = prepare.prepare(self.root, document(collection()), 'new', dry_run=True)
        self.assertFalse(result['written'])
        self.assertEqual(result['items'], 2)
        self.assertFalse(self.path.exists())
        self.assertFalse((self.path.parent/'review.sqlite3').exists())

    def test_legacy_ids_are_reserved_and_overlaps_rejected_before_write(self):
        (self.root/'audit-audit-report-2026-01-01.md').write_text(
            '| ID | Severity | Area | Finding | Evidence anchor |\n'
            '|---|---|---|---|---|\n'
            '| [ITEM-000001](#item-000001) | High | Demo | Existing audit item | [demo.py:1](demo.py:1) |\n\n'
            '<a id="item-000001"></a>\n\n### ITEM-000001 — Existing audit item\n\nOriginal audit evidence.\n')
        prepare.prepare(self.root, document(collection(keys=('new',))), 'new')
        prepared = json.loads(self.path.read_text())
        self.assertEqual(prepared['collections'][0]['items'][0]['id'], 'ITEM-000002')
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'overlap existing audit reports'):
            prepare.prepare(self.root, document(collection('audit', ('new-audit',))))
        self.assertEqual(self.path.read_bytes(), before)

    def test_content_without_identity_requires_codex_to_resolve_it(self):
        incoming = collection(keys=('one',))
        incoming['items'][0].pop('source_key')
        with self.assertRaisesRegex(ValueError, 'stable source_key'):
            prepare.prepare(self.root, document(incoming), 'new')
        self.assertFalse(self.path.exists())


if __name__ == '__main__':
    unittest.main()
