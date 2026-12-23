"""公開中の版の元コミットが HEAD に無いとき、公開の準備を止める（2026-12-23。12/21の直し5件が12/22の公開で消えた）。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[2] / 'database_android' / 'tool'
sys.path.insert(0, str(TOOL))

import published_source  # noqa: E402
import stage_share_viewer  # noqa: E402
import stage_viewer  # noqa: E402


def git(cwd, *args):
    return subprocess.run(['git', '-c', 'user.name=test', '-c', 'user.email=test@example.com', *args],
                          cwd=cwd, check=True, capture_output=True, text=True, encoding='utf-8').stdout.strip()


class PublishedSourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.repo, self.page = Path(temp.name) / 'repo', Path(temp.name) / 'page'
        for folder in (self.repo, self.page):
            git(temp.name, 'init', '-q', '-b', 'main', str(folder))
        self.base = self.commit(self.repo, 'base')

    def commit(self, folder, message):
        git(folder, 'commit', '-q', '--allow-empty', '-m', message)
        return git(folder, 'rev-parse', 'HEAD')

    def check(self, **environ):
        with patch('sys.stdout'):
            return published_source.require_published_source(self.page, self.repo, environ)

    def test_a_source_that_only_exists_on_an_unmerged_branch_stops_until_it_is_merged(self):
        git(self.repo, 'switch', '-q', '-c', 'cloud/x')
        cloud = self.commit(self.repo, 'cloud fix')
        git(self.repo, 'switch', '-q', 'main')
        self.commit(self.repo, 'other work')
        self.commit(self.page, f'Publish fixes (source {cloud[:7]})')
        with self.assertRaisesRegex(SystemExit, '含まれていません'):
            self.check()
        git(self.repo, 'merge', '-q', '--no-edit', 'cloud/x')
        self.assertEqual(self.check(), cloud[:7])

    def test_unknown_or_missing_source_stops(self):
        self.commit(self.page, 'Publish (source 1234567)')
        with self.assertRaisesRegex(SystemExit, '手元にありません'):
            self.check()
        self.commit(self.page, 'Publish something')
        with self.assertRaisesRegex(SystemExit, '書かれていません'):
            self.check()
        self.assertEqual(self.check(PUBLISHED_SOURCE=self.base), self.base)

    def test_a_folder_that_is_not_a_clone_or_has_no_commit_is_not_checked(self):
        self.assertIsNone(self.check())
        self.assertIsNone(published_source.require_published_source(self.repo.parent / 'plain', self.repo, {}))

    def test_the_wordings_used_in_the_public_repositories(self):
        for message, source in (
                ('Publish two-tab fix (source 9258d36)', '9258d36'),
                ('Learn SAO patterns (source 1c9bb2b, vea967cbab100)', '1c9bb2b'),
                ('Improve share calendar (from 21add8f, version bff2c49b5eb6)', '21add8f'),
                ('Viewer: x (source: database-ci 7bba80d, built by the pre-build gate)', '7bba80d'),
                ('Publish share calendar 1f96fd934b28 (missing; source 9dd792e)', '9dd792e'),
                ('Publish store event candidates in database viewer', None)):
            self.assertEqual(published_source.source_in(message), source, message)

    def test_a_commit_named_in_the_summary_is_not_taken_for_the_source(self):
        # 2026-12-23：要約に古いコミットや日付があると、それを元のコミットと取り違えた。
        git(self.repo, 'switch', '-q', '-c', 'cloud/x')
        cloud = self.commit(self.repo, 'cloud fix')
        git(self.repo, 'switch', '-q', 'main')
        self.commit(self.page, f'Fix regression from {self.base[:7]} (from {cloud[:7]}, version bff2c49b5eb6)')
        with self.assertRaisesRegex(SystemExit, '含まれていません'):
            self.check()
        self.commit(self.page, f'Restore fixes lost from 20261221 (from {self.base[:7]}, version bff2c49b5eb6)')
        self.assertEqual(self.check(), self.base[:7])

    def test_the_publish_workflow_can_be_given_the_source(self):
        text = (TOOL.parents[1] / '.github' / 'workflows' / 'publish_share.yml').read_text(encoding='utf-8')
        self.assertIn('PUBLISHED_SOURCE: ${{ inputs.published_source }}', text)
        self.assertEqual(text.count('inputs.published_source'), 1, 'シェルの文へ直接埋め込まない')

    def test_both_stage_scripts_stop_before_touching_the_published_files(self):
        self.commit(self.page, 'Publish (source 1234567)')
        kept = self.page / 'index.html'
        kept.write_text('published', encoding='utf-8')
        build = self.page.parent / 'build'
        build.mkdir()
        (build / 'index.html').write_text('new', encoding='utf-8')
        with patch.object(stage_viewer, 'BUILD', build):
            for stage in (stage_viewer.main, stage_viewer.stage_pscube, stage_share_viewer.main):
                with self.assertRaisesRegex(SystemExit, '手元にありません'):
                    stage(self.page)
        self.assertEqual(kept.read_text(encoding='utf-8'), 'published')


if __name__ == '__main__':
    unittest.main()
