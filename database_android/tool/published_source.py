"""公開中の版の元コミットが、これから公開する HEAD に含まれるかを確かめる（2026-12-23）。

12/21にクラウドのブランチから公開した直し5件が、main に取り込まれないまま 12/22 に main から公開し直され、
公開ページから消えた。公開先の写し（.git のあるフォルダ）へ stage するとき、中身を入れ替える前に確かめて止める。

公開コミットの文には、元のコミットを、件名の最後の括弧に「source <コミット>」または「from <コミット>」と書く。
最新の公開コミットに書かれていないときは、分かっている元のコミットを環境変数 PUBLISHED_SOURCE で渡す（渡した値も
同じく確かめる）。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SOURCE = re.compile(r'\b(?:source|from)\b[^()\n]{0,40}?\b([0-9a-f]{7,40})\b', re.I)


def git(folder, *args):
    return subprocess.run(['git', '-C', str(folder), *args], capture_output=True, text=True, encoding='utf-8')


def source_in(message):
    """公開コミットの文に書かれた元のコミット。無ければ None。

    件名は「自由な要約 (from <コミット>, version <版>)」の形なので、括弧の中を後ろから先に見る。要約に古いコミットや
    日付（from 20261221）があると、それを元のコミットと取り違えて、通る・止まるを誤った（2026-12-23）。"""
    for line in message.splitlines():
        for text in (*reversed(re.findall(r'\(([^()]*)\)', line)), line):
            found = SOURCE.findall(text)
            if found:
                return found[-1]
    return None


def require_published_source(target, repo=REPO, environ=os.environ):
    """公開先の写しなら元コミットを返す。HEAD に含まれなければ止める。写しでないフォルダ（試験の stage）は None。"""
    target = Path(target)
    if not (target / '.git').exists():
        return None
    log = git(target, 'log', '-1', '--format=%B')
    if log.returncode:
        if git(target, 'rev-parse', '--verify', '-q', 'HEAD').returncode:
            return None   # まだ1つも公開していない
        sys.exit(f'公開先の履歴を読めません。公開しません：{log.stderr.strip()}')
    source = environ.get('PUBLISHED_SOURCE', '').strip() or source_in(log.stdout)
    if not source:
        sys.exit('公開中の版の元コミットが、最新の公開コミットの文に書かれていません。公開しません。\n'
                 '元のコミットを調べ、環境変数 PUBLISHED_SOURCE に入れてやり直してください。')
    if git(repo, 'cat-file', '-e', source + '^{commit}').returncode:
        sys.exit(f'公開中の版の元コミット {source} が手元にありません。公開しません。\n'
                 '両方の main と、main に入っていない cloud/* ブランチを取得して確かめてください。')
    if git(repo, 'merge-base', '--is-ancestor', source, 'HEAD').returncode:
        sys.exit(f'公開中の版の元コミット {source} が、今の HEAD に含まれていません。公開しません。\n'
                 'このまま公開すると、公開中の直しが消えます。先にそのコミットを main へ取り込んでください（merge）。')
    print(f'公開中の版の元コミット {source} は HEAD に含まれています。')
    return source
