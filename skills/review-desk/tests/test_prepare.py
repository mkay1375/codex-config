import importlib.util
from contextlib import closing
import json
from pathlib import Path
import sqlite3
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

    def test_explicit_ids_are_reserved_before_automatic_allocation_in_any_order(self):
        expected = None
        for cross_collection in (False, True):
            for explicit_first in (False, True):
                with self.subTest(cross_collection=cross_collection, explicit_first=explicit_first):
                    workspace = self.root/f'{cross_collection}-{explicit_first}'
                    workspace.mkdir()
                    if cross_collection:
                        automatic = collection('automatic', ('auto-source',))
                        explicit = collection('explicit', ('explicit-source',))
                        explicit['items'][0]['id'] = 'ITEM-000001'
                        prepared = document(*([explicit, automatic] if explicit_first else [automatic, explicit]))
                    else:
                        mixed = collection(keys=('auto-source', 'explicit-source'))
                        mixed['items'][1]['id'] = 'ITEM-000001'
                        if explicit_first:
                            mixed['items'].reverse()
                        prepared = document(mixed)
                    first = prepare.prepare(workspace, prepared, 'new')
                    path = workspace/'.review-desk/workspace.json'
                    imported = json.loads(path.read_text())
                    identities = {item['source_key']: item['id'] for group in imported['collections'] for item in group['items']}
                    self.assertEqual(identities['explicit-source'], 'ITEM-000001')
                    self.assertNotEqual(identities['auto-source'], 'ITEM-000001')
                    if expected is None:
                        expected = identities
                    self.assertEqual(identities, expected)
                    # Reimport in the opposite order and retain both identities.
                    prepared['collections'].reverse()
                    for group in prepared['collections']:
                        group['items'].reverse()
                    prepare.prepare(workspace, prepared, first['revision'])
                    reimported = json.loads(path.read_text())
                    self.assertEqual({item['source_key']: item['id'] for group in reimported['collections'] for item in group['items']}, identities)

    def test_duplicate_or_invalid_explicit_ids_are_rejected_before_allocation(self):
        duplicate = collection(keys=('one', 'two'))
        for item in duplicate['items']:
            item['id'] = 'ITEM-000001'
        with self.assertRaisesRegex(ValueError, 'Duplicate prepared item'):
            prepare.prepare(self.root, document(duplicate), 'new')
        self.assertFalse(self.path.exists())
        cross_a = collection('a', ('one',))
        cross_b = collection('b', ('two',))
        for group in (cross_a, cross_b):
            group['items'][0]['id'] = 'ITEM-000001'
        with self.assertRaisesRegex(ValueError, 'Duplicate prepared item'):
            prepare.prepare(self.root, document(cross_a, cross_b), 'new')
        self.assertFalse(self.path.exists())
        invalid = collection(keys=('one',))
        invalid['items'][0]['id'] = 1
        with self.assertRaisesRegex(ValueError, 'IDs must be text'):
            prepare.prepare(self.root, document(invalid), 'new')
        self.assertFalse(self.path.exists())

    def test_existing_id_cannot_be_reassigned_to_a_different_source(self):
        first = prepare.prepare(self.root, document(collection(keys=('one',))), 'new')
        before = self.path.read_bytes()
        original = json.loads(before)['collections'][0]['items'][0]
        changed = collection(keys=('unrelated-source',))
        changed['items'][0]['id'] = original['id']
        with self.assertRaisesRegex(ValueError, 'different source_key'):
            prepare.prepare(self.root, document(changed), first['revision'])
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse((self.path.parent/'workspace.previous.json').exists())
        # An explicit known ID can still update content without restating its key.
        changed['items'][0].pop('source_key')
        changed['items'][0]['body'] = 'Updated text for the same original item.'
        second = prepare.prepare(self.root, document(changed), first['revision'])
        updated = json.loads(self.path.read_text())['collections'][0]['items'][0]
        self.assertEqual(updated['id'], original['id'])
        self.assertEqual(updated['source_key'], original['source_key'])
        self.assertEqual(updated['body'], changed['items'][0]['body'])
        # Null is not an identity-erasure loophole.
        changed['items'][0]['source_key'] = None
        with self.assertRaisesRegex(ValueError, 'nonempty stable text key'):
            prepare.prepare(self.root, document(changed), second['revision'])
        self.assertEqual(json.loads(self.path.read_text())['collections'][0]['items'][0], updated)

    def test_oversized_serialized_workspace_rejected_before_dry_run_or_write(self):
        first = prepare.prepare(self.root, document(collection(keys=('one',))), 'new')
        revised = collection(keys=('one',))
        revised['items'][0]['body'] = 'A deliberate update establishes a previous backup.'
        second = prepare.prepare(self.root, document(revised), first['revision'])
        before = self.path.read_bytes()
        backup = (self.path.parent/'workspace.previous.json').read_bytes()
        oversized = collection(keys=tuple(f'large-{index}' for index in range(11)))
        # Every item is within its character limit, but UTF-8 bytes exceed 20 MB.
        for item in oversized['items']:
            item['body'] = 'ی' * 1_000_000
        runtime = prepare.validator()
        self.assertGreater(len(json.dumps(document(oversized), ensure_ascii=False).encode()), runtime.MAX_WORKSPACE_BYTES)
        for dry_run in (True, False):
            with self.subTest(dry_run=dry_run):
                with self.assertRaisesRegex(ValueError, 'smaller than 20 MB'):
                    prepare.prepare(self.root, document(oversized), second['revision'], dry_run=dry_run)
                self.assertEqual(self.path.read_bytes(), before)
                self.assertEqual((self.path.parent/'workspace.previous.json').read_bytes(), backup)
                self.assertFalse((self.path.parent/'review.sqlite3').exists())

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

    def test_removed_items_do_not_release_their_id_high_water_mark(self):
        prepare.prepare(self.root, document(collection(keys=('old',))), 'new')
        removed = json.loads(self.path.read_text())
        original_id = removed['collections'][0]['items'][0]['id']
        self.assertGreater(removed['next_item_number'], int(original_id[5:]))
        removed['collections'][0]['items'] = []
        self.path.write_text(json.dumps(removed))
        prepare.prepare(self.root, document(collection(keys=('new',))))
        current = json.loads(self.path.read_text())
        self.assertNotEqual(current['collections'][0]['items'][0]['id'], original_id)

    def test_removed_manifest_item_cannot_receive_another_items_saved_history(self):
        prepare.prepare(self.root, document(collection(keys=('old',))), 'new')
        removed = json.loads(self.path.read_text())
        original_id = removed['collections'][0]['items'][0]['id']
        database = self.path.parent/'review.sqlite3'
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute('CREATE TABLE reviews(id TEXT PRIMARY KEY, draft TEXT)')
            conn.execute('CREATE TABLE messages(issue TEXT, content TEXT)')
            conn.execute('CREATE TABLE processing(id TEXT PRIMARY KEY, processed INTEGER)')
            conn.execute('INSERT INTO reviews VALUES (?,?)', (original_id, 'Original saved draft'))
            conn.execute('INSERT INTO messages VALUES (?,?)', (original_id, 'Original private discussion'))
            conn.execute('INSERT INTO processing VALUES (?,1)', (original_id,))
        selected = self.root/'selected-items.md'
        selected.write_text(f'## Notes\n\n#### {original_id}\n\nOriginal selection\n\n<!-- issue-desk:end {original_id} -->\n')
        selected_before = selected.read_bytes()
        # Even an explicit manual edit removing the watermark cannot recycle history.
        removed['collections'][0]['items'] = []
        removed.pop('next_item_number')
        self.path.write_text(json.dumps(removed))
        prepare.prepare(self.root, document(collection(keys=('unrelated',))))
        current = json.loads(self.path.read_text())
        new_id = current['collections'][0]['items'][0]['id']
        self.assertNotEqual(new_id, original_id)
        with closing(sqlite3.connect(database)) as conn, conn:
            self.assertEqual(conn.execute('SELECT * FROM reviews').fetchall(), [(original_id, 'Original saved draft')])
            self.assertEqual(conn.execute('SELECT * FROM messages').fetchall(), [(original_id, 'Original private discussion')])
            self.assertEqual(conn.execute('SELECT * FROM processing').fetchall(), [(original_id, 1)])
        self.assertEqual(selected.read_bytes(), selected_before)
        reassign = collection(keys=('another-new-source',))
        reassign['items'][0]['id'] = original_id
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'belongs to saved review history'):
            prepare.prepare(self.root, document(reassign))
        self.assertEqual(self.path.read_bytes(), before)

    def test_custom_storage_and_selected_file_reserve_historical_ids(self):
        data = self.root/'custom-data'
        data.mkdir()
        with closing(sqlite3.connect(data/'review.sqlite3')) as conn, conn:
            conn.execute('CREATE TABLE reviews(id TEXT PRIMARY KEY, draft TEXT)')
            conn.execute('INSERT INTO reviews VALUES (?,?)', ('ITEM-000003', 'Original draft'))
        output = self.root/'custom-selected.md'
        output.write_text('#### ITEM-000005\n\nRetained selected item.\n')
        prepare.prepare(self.root, document(collection(keys=('new',))), 'new', data_dir=data, output=output)
        current = json.loads(self.path.read_text())
        self.assertEqual(current['collections'][0]['items'][0]['id'], 'ITEM-000006')
        self.assertFalse((self.path.parent/'review.sqlite3').exists())

    def test_content_without_identity_requires_codex_to_resolve_it(self):
        incoming = collection(keys=('one',))
        incoming['items'][0].pop('source_key')
        with self.assertRaisesRegex(ValueError, 'stable source_key'):
            prepare.prepare(self.root, document(incoming), 'new')
        self.assertFalse(self.path.exists())


if __name__ == '__main__':
    unittest.main()
