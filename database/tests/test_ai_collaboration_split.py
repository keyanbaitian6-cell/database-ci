"""tools/split_ai_collaboration.py の単体試験。"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import split_ai_collaboration as splitter  # noqa: E402


class SplitAiCollaborationTests(unittest.TestCase):
    def _make_sec(self, heading: str, body_kb: int = 1) -> str:
        filler = ('あ' * 300 + '\n') * max(1, body_kb)
        return f'{heading}\n\n- 記録本体\n{filler}\n'

    def test_previous_month_large_splits_into_three_decades_losslessly(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / 'ai_collaboration').mkdir()
            (repo / 'ai_collaboration' / '2026-09.md').write_text('# 9月\n\n## 2026-09-10 既存\n\n- old\n', encoding='utf-8')

            header = '# database AI共同作業メモ\n\n## この記録の使い方\n\n- 説明\n\n'
            s1 = self._make_sec('## 2026-11-02 Claude：上旬', body_kb=4)
            s2 = self._make_sec('### 2026-11-15 Gemini：中旬', body_kb=4)
            s3 = self._make_sec('## 2026-11-28 Codex：下旬', body_kb=4)
            s4 = self._make_sec('### 日付なし補足', body_kb=1)  # 直前 11/28 に引き継ぐ
            s5 = self._make_sec('### 2026-12-03 Gemini：今月', body_kb=1)
            (repo / 'AI_COLLABORATION.md').write_text(header + s1 + s2 + s3 + s4 + s5, encoding='utf-8')

            # しきい値 5KB にして11月が10日分割になることを確認
            res = splitter.run_split(repo, today_jst='2026-12-03', threshold_bytes=5 * 1024, mode='auto', allow_dirty=True)
            self.assertTrue(res['written'])
            self.assertEqual(sorted(res['archives'].keys()), ['2026-11-01_10.md', '2026-11-11_20.md', '2026-11-21_30.md'])

            # 各アーカイブに本文が1文字も欠けず移動していること
            self.assertIn(s1.strip(), (repo / 'ai_collaboration' / '2026-11-01_10.md').read_text(encoding='utf-8'))
            self.assertIn(s2.strip(), (repo / 'ai_collaboration' / '2026-11-11_20.md').read_text(encoding='utf-8'))
            late = (repo / 'ai_collaboration' / '2026-11-21_30.md').read_text(encoding='utf-8')
            self.assertIn(s3.strip(), late)
            self.assertIn(s4.strip(), late)

            # AI_COLLABORATION.md には12月分＋引き継ぎボード＋アーカイブ一覧だけ残る
            kept = (repo / 'AI_COLLABORATION.md').read_text(encoding='utf-8')
            self.assertIn(s5.strip(), kept)
            self.assertNotIn('2026-11-02 Claude', kept)
            self.assertIn('## いま生きている引き継ぎ', kept)
            self.assertIn('[2026-11-21_30](ai_collaboration/2026-11-21_30.md)', kept)

            # INDEX.md に過去9月・11月3ファイル・12月の見出しがすべて載ること
            idx = (repo / 'ai_collaboration' / 'INDEX.md').read_text(encoding='utf-8')
            for marker in ('2026-09-10 既存', '2026-11-02 Claude：上旬', '2026-11-15 Gemini：中旬', '2026-11-28 Codex：下旬', '2026-12-03 Gemini：今月'):
                self.assertIn(marker, idx)

            # 2回目を実行しても冪等（分割不要で何もしない）
            res2 = splitter.run_split(repo, today_jst='2026-12-03', threshold_bytes=5 * 1024, mode='auto', allow_dirty=True)
            self.assertFalse(res2['needs_split'])

    def test_mid_month_threshold_retires_finished_decade_and_keeps_handoff_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            board = '## いま生きている引き継ぎ（未公開・未送信・確認待ち）\n\n- 独自メモ：共有カレンダー公開待ち\n\n'
            header = '# database AI共同作業メモ\n\n## この記録の使い方\n\n- 説明\n\n' + board
            s1 = self._make_sec('## 2026-12-05 Claude：上旬', body_kb=6)
            s2 = self._make_sec('## 2026-12-12 Gemini：中旬', body_kb=2)
            (repo / 'AI_COLLABORATION.md').write_text(header + s1 + s2, encoding='utf-8')

            res = splitter.run_split(repo, today_jst='2026-12-12', threshold_bytes=5 * 1024, mode='auto', allow_dirty=True)
            self.assertTrue(res['written'])
            self.assertEqual(list(res['archives'].keys()), ['2026-12-01_10.md'])
            kept = (repo / 'AI_COLLABORATION.md').read_text(encoding='utf-8')
            self.assertIn('独自メモ：共有カレンダー公開待ち', kept)
            self.assertIn('2026-12-12 Gemini：中旬', kept)
            self.assertNotIn('2026-12-05 Claude：上旬', kept)

    def test_previous_month_small_uses_single_monthly_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            header = '# database AI共同作業メモ\n\n## この記録の使い方\n\n- 説明\n\n'
            s1 = self._make_sec('## 2026-11-05 Claude：小規模', body_kb=1)
            s2 = self._make_sec('## 2026-12-01 Gemini：今月', body_kb=1)
            (repo / 'AI_COLLABORATION.md').write_text(header + s1 + s2, encoding='utf-8')

            res = splitter.run_split(repo, today_jst='2026-12-03', threshold_bytes=500 * 1024, mode='auto', allow_dirty=True)
            self.assertEqual(list(res['archives'].keys()), ['2026-11.md'])

    def test_check_mode_exits_2_when_split_needed_without_modifying_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            orig = '# database AI共同作業メモ\n\n## 2026-11-30 記録\n\n- a\n\n## 2026-12-01 記録\n\n- b\n'
            (repo / 'AI_COLLABORATION.md').write_text(orig, encoding='utf-8')
            code = splitter.main(['--check', '--repo', str(repo), '--today', '2026-12-03'])
            self.assertEqual(code, 2)
            self.assertEqual((repo / 'AI_COLLABORATION.md').read_text(encoding='utf-8'), orig)
            self.assertFalse((repo / 'ai_collaboration').exists())


if __name__ == '__main__':
    unittest.main()
