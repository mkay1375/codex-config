import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('generic_review', Path(__file__).resolve().parents[1] / 'scripts/server.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


def manifest():
    return dict(version=1, collections=[dict(
        id='ideas', name='Product ideas', goal='Choose ideas to investigate.', group_label='Theme',
        groups=['Onboarding', 'Retention'], summary_prompt='Describe the idea and the smallest useful experiment in two bullets.',
        grouping_prompt='Group by the customer journey affected.',
        items=[dict(id='ITEM-0001', title='Welcome checklist', body='Offer a checklist for new teams.', group='Onboarding', source='Raw notes, line 1'),
               dict(id='ITEM-0002', title='Weekly digest', body='Send a weekly progress digest.', group='Retention')]),
        dict(id='reading', name='Reading list', goal='Choose the next book.', group_label='', groups=[],
             summary_prompt='Write one short sentence explaining why this book is interesting.', grouping_prompt='',
             items=[dict(id='BOOK-0001', title='A book', body='An informal paragraph about the book.')])])


class GenericReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [patch.object(app, 'ROOT', root), patch.object(app, 'DATA', root / '.review-desk'),
                        patch.object(app, 'EXPORT', root / 'selected-items.md')]
        for item in self.patches:
            item.start()
        app.DATA.mkdir()
        (app.DATA / 'workspace.json').write_text(json.dumps(manifest()))
        app.initialize()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def review(self, ident='ITEM-0001'):
        with app.connect() as conn:
            return app.state(conn, ident)

    def profile(self, ident='ideas'):
        return next(profile for profile in app.collection_profiles() if profile['id'] == ident)

    def job(self, answer, kind, callback=None):
        class Result:
            returncode = 0
        captured = {}
        def fake_run(command, **kwargs):
            captured['input'] = kwargs['input']
            if callback:
                callback()
            Path(command[command.index('--output-last-message') + 1]).write_text(answer)
            return Result()
        app.JOBS['generic-test'] = dict(status='queued')
        with patch.object(app.subprocess, 'run', side_effect=fake_run):
            app.run_job('generic-test', 'ITEM-0001', kind, '', self.review()['version'])
        return app.JOBS['generic-test'], captured

    def test_arbitrary_grouped_and_ungrouped_items_keep_original_content(self):
        self.assertEqual(app.ISSUES['ITEM-0001']['body'], 'Offer a checklist for new teams.')
        self.assertEqual(app.ISSUES['ITEM-0001']['evidence_path'], '')
        app.update_review('ITEM-0001', '- Test the checklist with five new teams.', True, 0, 'Retention')
        app.update_review('BOOK-0001', 'Read this next.', True, 0, '')
        content = app.EXPORT.read_text()
        self.assertIn('## ideas\n\n### Retention\n\n#### ITEM-0001', content)
        self.assertIn('## reading\n\n#### BOOK-0001', content)
        self.assertNotIn('### \n', content)
        self.assertTrue(self.review()['processed'])
        self.assertEqual(app.ISSUES['ITEM-0001']['severity'], 'Onboarding')
        app.initialize()
        self.assertTrue(self.review()['approved'])

    def test_grouped_item_can_be_selected_without_a_group(self):
        app.update_review('ITEM-0002', 'The digest experiment.', True, 0, 'Retention')
        app.update_review('ITEM-0001', 'Try the checklist.', True, 0, '')
        sections, _ = app.selection_sections(app.EXPORT.read_text())
        self.assertEqual(sections['ITEM-0001']['severity'], '')
        self.assertEqual(sections['ITEM-0002']['severity'], 'Retention')
        self.assertLess(app.EXPORT.read_text().index('#### ITEM-0001'), app.EXPORT.read_text().index('### Retention'))

    def test_generic_generation_uses_collection_prompt_without_issue_format(self):
        job, captured = self.job('- Try a checklist.\n- Measure activation.', 'draft')
        self.assertEqual(job['status'], 'done')
        self.assertIn(manifest()['collections'][0]['summary_prompt'], captured['input'])
        self.assertNotIn('exactly two lines', captured['input'])
        self.assertEqual(self.review()['draft'], '- Try a checklist.\n- Measure activation.')
        self.assertFalse(self.review()['processed'])
        self.assertFalse(self.review()['approved'])

    def test_discussion_receives_the_collection_review_setup(self):
        job, captured = self.job('A grounded answer.', 'ask')
        self.assertEqual(job['status'], 'done')
        self.assertIn(manifest()['collections'][0]['summary_prompt'], captured['input'])
        self.assertIn(manifest()['collections'][0]['grouping_prompt'], captured['input'])
        self.assertFalse(self.review()['processed'])

    def test_group_suggestion_is_validated_without_selecting_or_processing(self):
        job, captured = self.job('{"group":"Retention"}', 'group')
        self.assertEqual(job['status'], 'done')
        self.assertEqual(job['group'], 'Retention')
        self.assertIn(manifest()['collections'][0]['grouping_prompt'], captured['input'])
        self.assertFalse(self.review()['processed'])
        self.assertFalse(self.review()['approved'])
        self.assertEqual(self.review()['selected_severity'], 'Onboarding')
        invalid, _ = self.job('{"group":"Urgent"}', 'group')
        self.assertEqual(invalid['status'], 'error')

    def test_profile_persists_with_optimistic_conflict_and_generation_guard(self):
        original = self.profile()
        updated = dict(original, goal='Find the quickest experiment.', summary_prompt='Use one sentence.')
        app.save_profile('ideas', updated, original['revision'])
        with self.assertRaisesRegex(ValueError, 'setup changed'):
            app.save_profile('ideas', original, original['revision'])
        app.initialize()
        self.assertEqual(self.profile()['goal'], 'Find the quickest experiment.')
        def change_setup():
            current = self.profile()
            app.save_profile('ideas', dict(current, summary_prompt='Use three bullets.'), current['revision'])
        job, _ = self.job('A generated sentence.', 'draft', change_setup)
        self.assertEqual(job['status'], 'error')
        self.assertEqual(self.review()['draft'], '')

    def test_removed_group_keeps_selected_content_and_can_move_without_losing_notes(self):
        app.update_review('ITEM-0001', 'Checklist experiment.', True, 0, 'Onboarding')
        app.update_review('ITEM-0002', 'Digest experiment.', True, 0, 'Retention')
        doc = app.selection_document()
        app.save_selection(doc['content'] + '\n## Personal notes\n\nKeep this note.\n', doc['revision'])
        profile = self.profile()
        app.save_profile('ideas', dict(profile, groups=['Retention']), profile['revision'])
        app.initialize()
        with app.connect() as conn:
            app.sync_selection(conn)
        self.assertEqual(self.review()['selected_severity'], 'Onboarding')
        self.assertEqual(self.review()['draft'], 'Checklist experiment.')
        with self.assertRaisesRegex(ValueError, 'Choose one'):
            app.update_review('ITEM-0001', 'Checklist experiment.', True, self.review()['version'], 'Onboarding')
        app.update_review('ITEM-0001', 'Revised experiment.', True, self.review()['version'], '')
        sections, _ = app.selection_sections(app.EXPORT.read_text())
        self.assertEqual(sections['ITEM-0001']['severity'], '')
        self.assertEqual(sections['ITEM-0002']['body'], 'Digest experiment.')
        self.assertIn('Keep this note.', app.EXPORT.read_text())

    def test_removed_group_does_not_block_draft_save_or_removal(self):
        drafts = {'ITEM-0001': 'Keep this edited draft.', 'ITEM-0002': 'Keep this existing draft.'}
        for ident, draft in drafts.items():
            app.update_review(ident, draft, True, 0, 'Onboarding')
        profile = self.profile()
        app.save_profile('ideas', dict(profile, groups=['Retention']), profile['revision'])
        self.assertEqual(self.profile()['groups'], ['Retention'])
        current = self.review()
        with self.assertRaisesRegex(ValueError, 'Choose one'):
            app.update_review('ITEM-0001', current['draft'], True, current['version'])
        with self.assertRaisesRegex(ValueError, 'must be text'):
            app.update_review('ITEM-0001', current['draft'], False, current['version'], [])
        for ident, draft in drafts.items():
            current = self.review(ident)
            group = 'Onboarding' if ident == 'ITEM-0001' else None
            result = app.update_review(ident, draft, False, current['version'], group)
            self.assertFalse(result['approved'])
            self.assertEqual(result['draft'], draft)
            self.assertEqual(result['selected_severity'], '')
            self.assertTrue(result['processed'])
            self.assertNotIn(f'#### {ident}', app.EXPORT.read_text())
        app.initialize()
        for ident, draft in drafts.items():
            self.assertEqual(self.review(ident)['draft'], draft)
            self.assertTrue(self.review(ident)['processed'])
            self.assertFalse(self.review(ident)['approved'])

    def test_manifest_rejects_ambiguous_ids_and_heading_injection(self):
        raw = manifest()
        raw['collections'][0]['items'][1]['id'] = 'ITEM-0001'
        with self.assertRaisesRegex(ValueError, 'Duplicate item'):
            app.validate_manifest(raw)
        raw = manifest()
        raw['collections'][0]['groups'].append('Retention\n## Injected')
        with self.assertRaises(ValueError):
            app.validate_manifest(raw)
        with self.assertRaisesRegex(ValueError, 'reserved'):
            app.update_review('ITEM-0001', 'Text\n<!-- issue-desk:end ITEM-0001 -->', True, 0)

    def test_original_long_item_can_be_selected_then_edited_in_selected_file(self):
        raw = manifest()
        original = 'آ' * 600_001  # Supported input larger than the old draft and file limits.
        raw['collections'][0]['items'][0]['body'] = original
        (app.DATA / 'workspace.json').write_text(json.dumps(raw, ensure_ascii=False))
        app.initialize()
        app.update_review('ITEM-0001', app.ISSUES['ITEM-0001']['body'], True, 0, 'Onboarding')
        doc = app.selection_document()
        self.assertGreater(len(doc['content'].encode('utf-8')), 1_000_000)
        edited = doc['content'].replace(original, original + ' edited')
        app.save_selection(edited, doc['revision'])
        self.assertEqual(self.review()['draft'], original + ' edited')
        self.assertTrue(self.review()['approved'])
        self.assertTrue(self.review()['processed'])

    def test_selected_size_rejection_preserves_file_reviews_and_processing(self):
        app.update_review('ITEM-0001', 'Keep the existing selection.', True, 0, 'Onboarding')
        doc = app.selection_document()
        before = self.review('ITEM-0002')
        with patch.object(app, 'MAX_SELECTION_BYTES', len(doc['content'].encode('utf-8')) + 5):
            with self.assertRaisesRegex(ValueError, 'UTF-8 bytes'):
                app.update_review('ITEM-0002', 'A second selected item must not exceed the document limit.', True, 0, 'Retention')
            self.assertEqual(self.review('ITEM-0002'), before)
            self.assertEqual(app.selection_document(), doc)
            with self.assertRaisesRegex(ValueError, 'UTF-8 bytes'):
                app.save_selection(doc['content'] + 'Another note.', doc['revision'])
        self.assertEqual(app.selection_document(), doc)
        self.assertEqual(self.review()['draft'], 'Keep the existing selection.')

    def test_empty_state_literals_inside_items_and_notes_survive_later_additions(self):
        original = 'Display the following empty-state messages:\nNo items approved yet.\nNo issues approved yet.\nKeep the next line.'
        notes = '\n## Personal notes\n\nNo items approved yet.\nNo issues approved yet.\nKeep these notes.\n'
        app.update_review('ITEM-0001', original, True, 0, 'Onboarding')
        doc = app.selection_document()
        app.save_selection(doc['content'] + notes, doc['revision'])
        app.update_review('ITEM-0002', 'A later selected item.', True, 0, 'Retention')
        with app.connect() as conn:
            app.sync_selection(conn)
        content = app.EXPORT.read_text()
        self.assertIn(original, content)
        self.assertTrue(content.endswith(notes))
        self.assertEqual(self.review()['draft'], original)
        app.initialize()
        self.assertEqual(self.review()['draft'], original)

    def test_complete_legacy_empty_document_is_cleaned_without_new_placeholders(self):
        self.assertEqual(app.EXPORT.read_text(), app.HEADER)
        legacy = app.LEGACY_HEADER + '\nNo issues approved yet.\n'
        app.EXPORT.write_text(legacy)
        app.update_review('ITEM-0001', 'Selected text.', True, 0, 'Onboarding')
        self.assertNotIn('No issues approved yet.', app.EXPORT.read_text())
        self.assertTrue(app.EXPORT.read_text().startswith(app.LEGACY_HEADER))

    def test_legacy_reports_coexist_and_ambiguous_collisions_fail(self):
        report = ('| ID | Severity | Area | Finding | Evidence anchor |\n'
                  '|---|---|---|---|---|\n'
                  '| [APP-01](#app-01) | High | Testing | Old item | [demo.py:1](demo.py:1) |\n\n'
                  '<a id="app-01"></a>\n\n### APP-01 — Old item\n\nOld evidence.\n')
        path = app.ROOT / 'app-audit-report-2026-01-01.md'
        path.write_text(report)
        app.initialize()
        self.assertIn('APP-01', app.ISSUES)
        self.assertIn('ITEM-0001', app.ISSUES)
        app.update_review('APP-01', 'Problem: Old issue.\nSolution: Fix it.', True, 0, 'High')
        app.initialize()
        self.assertTrue(self.review('APP-01')['approved'])
        raw = manifest()
        raw['collections'][0]['id'] = 'app'
        (app.DATA / 'workspace.json').write_text(json.dumps(raw))
        with self.assertRaisesRegex(ValueError, 'overlap'):
            app.initialize()


if __name__ == '__main__':
    unittest.main()
