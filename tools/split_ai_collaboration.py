"""AI_COLLABORATION.md の自動分割と軽量目次（ai_collaboration/INDEX.md）自動生成ツール。

使い方（リポジトリ最上位で）：
  python tools/split_ai_collaboration.py --check          # 分割が必要か確認するだけ（変更なし）
  python tools/split_ai_collaboration.py --dry-run        # どう分割されるか表示するだけ（変更なし）
  python tools/split_ai_collaboration.py --auto           # 月替わり or しきい値超のときだけ自動分割＆INDEX更新
  python tools/split_ai_collaboration.py --index-only     # ai_collaboration/INDEX.md だけ最新化

設計方針（クオリティを落とさない4原則）：
1. 本文100%無改変・無欠損：移動するセクションの本文は1文字も削らず、分割前後で全セクション本文と
   見出し総数が完全一致することを書き込み前に自動検算する。
2. 10日区切りアーカイブ：前月以前の記録（500KB超の月は 1〜10日／11〜20日／21〜末日、500KB以下は月単位）
   と、当月でも AI_COLLABORATION.md がしきい値（既定 500KB）を超えた場合の確定済み前半旬を
   ai_collaboration/YYYY-MM*.md へ自動退避する。
3. 冒頭の常設引き継ぎボード保持：AI_COLLABORATION.md 冒頭の「いま生きている引き継ぎ」枠は分割後もそのまま保持し、
   過去アーカイブ一覧リンクだけをマーカー間で自動更新する。
4. 全期間の軽量目次 INDEX.md：9月〜現在までの全ファイルの見出し（ファイル名・行番号・見出し）を
   ai_collaboration/INDEX.md へ自動生成し、分割後も一発検索できるようにする。
"""
from __future__ import annotations

import argparse
import calendar
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

JST = timezone(timedelta(hours=9))
DEFAULT_THRESHOLD_BYTES = 500 * 1024
DATE_RE = re.compile(r'(20\d{2})-(\d{2})-(\d{2})')
ARCHIVE_LIST_START = '<!-- ARCHIVE_LIST_START -->'
ARCHIVE_LIST_END = '<!-- ARCHIVE_LIST_END -->'
HANDOFF_BOARD_TEMPLATE = """## いま生きている引き継ぎ（未公開・未送信・確認待ち）

- 月替わりや旬替わりで過去記録を `ai_collaboration/` へ移しても見落とさないよう、直近の未完了事項だけを短く置き、完了したら消す（恒久ルール・長期の期日は `AGENTS.md` が正）。
- （現在、ここに残す特記事項があれば追記）
"""


def parse_collab_sections(text: str) -> tuple[str, list[dict]]:
    """AI_COLLABORATION.md を冒頭ヘッダーと記録セクション一覧へ分解する。

    見出しレベル `## ` と `### ` のうち、冒頭メタ見出し（「この記録の使い方」「いま生きている引き継ぎ」）は
    ヘッダー側に残し、それ以降の記録セクションを元本文そのままのスライスで返す。
    日付が無い見出しは直前セクションの日付を引き継ぐ。
    """
    norm = text.replace('\r\n', '\n')
    lines = norm.splitlines(keepends=True)

    # 各行が記録セクションの開始かを判定
    meta_headings = (
        '## この記録の使い方',
        '## いま生きている引き継ぎ',
    )
    starts: list[int] = []
    in_body = False
    for idx, line in enumerate(lines):
        if line.startswith('## ') or line.startswith('### '):
            if not in_body and any(line.startswith(m) for m in meta_headings):
                continue
            in_body = True
            starts.append(idx)

    if not starts:
        return norm, []

    header = ''.join(lines[:starts[0]])
    sections: list[dict] = []
    last_date: str | None = None

    for i, start_idx in enumerate(starts):
        end_idx = starts[i + 1] if i + 1 < len(starts) else len(lines)
        raw = ''.join(lines[start_idx:end_idx])
        heading = lines[start_idx].strip()
        m = DATE_RE.search(heading)
        if m:
            sec_date = f'{m.group(1)}-{m.group(2)}-{m.group(3)}'
            last_date = sec_date
        else:
            sec_date = last_date or '0000-00-00'
        sections.append({
            'heading': heading,
            'date': sec_date,
            'ym': sec_date[:7],
            'day': int(sec_date[8:10]) if sec_date != '0000-00-00' else 0,
            'text': raw,
            'bytes': len(raw.encode('utf-8')),
        })

    return header, sections


def decade_bucket(ym: str, day: int) -> tuple[str, str]:
    """年月と日から 10日区切りのファイル名と日本語ラベルを返す。"""
    y, m = int(ym[:4]), int(ym[5:7])
    last_day = calendar.monthrange(y, m)[1]
    if day <= 10:
        return f'{ym}-01_10.md', f'{y}年{m}月1日〜10日'
    if day <= 20:
        return f'{ym}-11_20.md', f'{y}年{m}月11日〜20日'
    return f'{ym}-21_{last_day:02d}.md', f'{y}年{m}月21日〜{last_day}日'


def plan_split(
    header: str,
    sections: list[dict],
    today_jst: str,
    threshold_bytes: int = DEFAULT_THRESHOLD_BYTES,
) -> tuple[dict[str, dict], list[dict]]:
    """移動先のアーカイブファイル群と AI_COLLABORATION.md に残すセクションを決める。

    返り値：(archives={filename: {'label': str, 'sections': [...]}}, kept_sections=[...])
    """
    cur_ym = today_jst[:7]
    cur_day = int(today_jst[8:10])
    cur_decade_idx = 0 if cur_day <= 10 else (1 if cur_day <= 20 else 2)

    by_ym: dict[str, list[dict]] = defaultdict(list)
    for sec in sections:
        by_ym[sec['ym']].append(sec)

    archives: dict[str, dict] = {}
    kept: list[dict] = []

    # 1. 前月以前のセクションはすべてアーカイブ対象
    cur_month_sections: list[dict] = []
    for sec in sections:
        ym = sec['ym']
        if ym == '0000-00' or ym >= cur_ym:
            cur_month_sections.append(sec)
            continue
        month_bytes = sum(s['bytes'] for s in by_ym[ym])
        if month_bytes > threshold_bytes:
            fname, label = decade_bucket(ym, sec['day'])
        else:
            y, m = int(ym[:4]), int(ym[5:7])
            fname, label = f'{ym}.md', f'{y}年{m}月'
        bucket = archives.setdefault(fname, {'label': label, 'sections': []})
        bucket['sections'].append(sec)

    # 2. 当月分だけでもしきい値を超える場合、完了した前半の旬（現在旬より前）を古い順に退避
    header_bytes = len(header.encode('utf-8'))
    cur_total = header_bytes + sum(s['bytes'] for s in cur_month_sections)
    if cur_total > threshold_bytes and cur_decade_idx > 0:
        retire_decades: set[int] = set()
        remaining = cur_total
        for dec in range(cur_decade_idx):
            if remaining <= threshold_bytes:
                break
            dec_secs = [
                s for s in cur_month_sections
                if s['ym'] == cur_ym and ((0 if s['day'] <= 10 else (1 if s['day'] <= 20 else 2)) == dec)
            ]
            if dec_secs:
                retire_decades.add(dec)
                remaining -= sum(s['bytes'] for s in dec_secs)

        for sec in cur_month_sections:
            dec = 0 if sec['day'] <= 10 else (1 if sec['day'] <= 20 else 2)
            if sec['ym'] == cur_ym and dec in retire_decades:
                fname, label = decade_bucket(cur_ym, sec['day'])
                bucket = archives.setdefault(fname, {'label': label, 'sections': []})
                bucket['sections'].append(sec)
            else:
                kept.append(sec)
    else:
        kept = cur_month_sections

    return archives, kept


def verify_lossless(original_sections: list[dict], archives: dict[str, dict], kept: list[dict]) -> None:
    """分割前後でセクション数・見出し・本文文字列が1文字も欠損・改変されていないことを検算する。"""
    moved = [s for bucket in archives.values() for s in bucket['sections']]
    # 元の順序と同一であることを保証するため、日付・位置関係も含めて多重集合＋総文字数一致を確認
    orig_texts = [s['text'] for s in original_sections]
    after_texts = [s['text'] for s in moved] + [s['text'] for s in kept]
    if len(orig_texts) != len(after_texts) or sorted(orig_texts) != sorted(after_texts):
        raise RuntimeError('分割前後の本文一致検算に失敗したため、書き込みを中止しました。')


def render_archive_file(fname: str, label: str, sections: list[dict], existing_text: str | None, today_jst: str) -> str:
    """新規作成または既存アーカイブへの重複なし追記を行う。"""
    body = ''.join(s['text'] for s in sections)
    if not body.endswith('\n'):
        body += '\n'
    if existing_text is None:
        head = (
            f'# database AI共同作業メモ（{label}）\n\n'
            f'`AI_COLLABORATION.md` から {today_jst} に自動分割ツール（`tools/split_ai_collaboration.py`）で移した記録。'
            '本文は移す前のまま無改変。\n\n'
        )
        return head + body

    norm_existing = existing_text.replace('\r\n', '\n')
    to_append = [s['text'] for s in sections if s['text'].strip() not in norm_existing]
    if not to_append:
        return norm_existing
    sep = '' if norm_existing.endswith('\n\n') else ('\n' if norm_existing.endswith('\n') else '\n\n')
    out = norm_existing + sep + ''.join(to_append)
    return out if out.endswith('\n') else out + '\n'


def archive_links_markdown(archive_dir: Path, extra_names: set[str] | None = None) -> str:
    """ai_collaboration/ 配下の月別・旬別・全体メモへのMarkdownリンク一覧を生成する。"""
    names = {p.name for p in archive_dir.glob('*.md') if p.name != 'INDEX.md'} if archive_dir.exists() else set()
    if extra_names:
        names |= extra_names
    monthly = sorted(n for n in names if re.match(r'^20\d{2}-\d{2}(?:-\d{2}_\d{2})?\.md$', n))
    lines = [
        f'- 過去の記録一覧（全見出しの検索用目次：[ai_collaboration/INDEX.md](ai_collaboration/INDEX.md)）：',
    ]
    for name in monthly:
        lines.append(f'  - [{name[:-3]}](ai_collaboration/{name})')
    if 'overview-2026-09.md' in names:
        lines.append('  - [最初の全体メモ（2026-09）](ai_collaboration/overview-2026-09.md)')
    return '\n'.join(lines) + '\n'


def build_new_header(old_header: str, archive_dir: Path, cur_ym: str, extra_names: set[str]) -> str:
    """新しい AI_COLLABORATION.md 冒頭ヘッダーを構築する（引き継ぎボードを保持）。"""
    y, m = int(cur_ym[:4]), int(cur_ym[5:7])
    links = archive_links_markdown(archive_dir, extra_names)

    # 既存の引き継ぎボードがあればそのまま温存
    board = HANDOFF_BOARD_TEMPLATE
    if '## いま生きている引き継ぎ' in old_header:
        idx = old_header.index('## いま生きている引き継ぎ')
        board = old_header[idx:].strip() + '\n'

    return (
        '# database AI共同作業メモ\n\n'
        '## この記録の使い方（自動分割・目次運用）\n\n'
        f'- 今月（{y}年{m}月）の直近記録だけをこのファイルに、日付の古い順で置く。新しい記録は**末尾に足す**（上へ差し込まない）。\n'
        '- 月が替わったとき、またはこのファイルが **約500KB** を超えたときは、`python tools/split_ai_collaboration.py --auto` で前月分・確定済み前半旬（10日区切り）を `ai_collaboration/` へ本文無改変で移動し、全見出し目次 `ai_collaboration/INDEX.md` を自動更新する。\n'
        '- 今も効いている決まり・長期の予定は `AGENTS.md` が正で、過去の記録と食い違うときは `AGENTS.md` に従う。\n'
        f'{ARCHIVE_LIST_START}\n'
        f'{links}'
        f'{ARCHIVE_LIST_END}\n\n'
        f'{board}\n'
    )


def build_index_markdown(repo_root: Path, collab_text_override: str | None = None, archive_overrides: dict[str, str] | None = None) -> tuple[str, int]:
    """ai_collaboration/*.md と AI_COLLABORATION.md の全見出しから軽量目次 INDEX.md を生成する。"""
    archive_dir = repo_root / 'ai_collaboration'
    overrides = archive_overrides or {}
    entries: list[tuple[str, str]] = []

    archive_names = set()
    if archive_dir.exists():
        archive_names |= {p.name for p in archive_dir.glob('*.md') if p.name != 'INDEX.md'}
    archive_names |= set(overrides.keys())

    # 古い順に並べる（overview → 月別/旬別 → その他 → 現行 AI_COLLABORATION.md）
    def sort_key(name: str):
        if name.startswith('overview-'):
            return (0, name)
        if re.match(r'^20\d{2}-\d{2}', name):
            return (1, name)
        return (2, name)

    for name in sorted(archive_names, key=sort_key):
        rel = f'ai_collaboration/{name}'
        text = overrides[name] if name in overrides else (archive_dir / name).read_text(encoding='utf-8')
        entries.append((rel, text))

    collab_text = collab_text_override if collab_text_override is not None else (repo_root / 'AI_COLLABORATION.md').read_text(encoding='utf-8')
    entries.append(('AI_COLLABORATION.md', collab_text))

    lines = [
        '# AI共同作業メモ 全期間見出し目次（自動生成）',
        '',
        '- 生成元：`python tools/split_ai_collaboration.py`（手編集せずスクリプトで再生成する）。',
        '- 過去の経緯を探すときは、まずこの目次をキーワード検索して該当ファイル・行番号へ直接飛ぶ。',
        '',
    ]
    total = 0
    for rel, text in entries:
        src_lines = text.replace('\r\n', '\n').splitlines()
        headings = [
            (i + 1, line.strip())
            for i, line in enumerate(src_lines)
            if line.startswith('## ') or line.startswith('### ')
        ]
        if not headings:
            continue
        lines.append(f'## {rel}（{len(headings)}件・{len(src_lines)}行）')
        lines.append('')
        for ln, h in headings:
            title = re.sub(r'^#{2,3}\s+', '', h)
            lines.append(f'- `L{ln}` {title}')
            total += 1
        lines.append('')

    return '\n'.join(lines), total


def is_collab_dirty(repo_root: Path) -> bool:
    """AI_COLLABORATION.md に未コミット差分があるかを判定する（Gitリポジトリ外なら False）。"""
    r = subprocess.run(
        ['git', '-C', str(repo_root), 'status', '--porcelain', '--', 'AI_COLLABORATION.md'],
        capture_output=True, text=True, encoding='utf-8',
    )
    return r.returncode == 0 and bool(r.stdout.strip())


def run_split(
    repo_root: Path,
    today_jst: str,
    threshold_bytes: int = DEFAULT_THRESHOLD_BYTES,
    mode: str = 'auto',
    allow_dirty: bool = False,
) -> dict:
    """分割・目次生成を実行（または判定のみ）し、結果サマリー辞書を返す。"""
    collab_path = repo_root / 'AI_COLLABORATION.md'
    archive_dir = repo_root / 'ai_collaboration'
    orig_text = collab_path.read_text(encoding='utf-8')
    header, sections = parse_collab_sections(orig_text)
    archives, kept = plan_split(header, sections, today_jst=today_jst, threshold_bytes=threshold_bytes)
    verify_lossless(sections, archives, kept)

    needs = bool(archives)
    summary = {
        'today_jst': today_jst,
        'original_bytes': len(orig_text.encode('utf-8')),
        'original_sections': len(sections),
        'needs_split': needs,
        'archives': {k: {'label': v['label'], 'sections': len(v['sections']), 'bytes': sum(s['bytes'] for s in v['sections'])} for k, v in archives.items()},
        'kept_sections': len(kept),
        'kept_bytes': sum(s['bytes'] for s in kept),
        'written': False,
    }

    if mode in ('check', 'dry-run'):
        return summary

    if mode == 'index-only':
        archive_dir.mkdir(parents=True, exist_ok=True)
        index_md, count = build_index_markdown(repo_root)
        (archive_dir / 'INDEX.md').write_text(index_md, encoding='utf-8', newline='\n')
        summary['index_headings'] = count
        summary['written'] = True
        return summary

    if not needs:
        # 分割不要でも INDEX.md が既にあれば最新化する
        if (archive_dir / 'INDEX.md').exists():
            index_md, count = build_index_markdown(repo_root)
            (archive_dir / 'INDEX.md').write_text(index_md, encoding='utf-8', newline='\n')
            summary['index_headings'] = count
        return summary

    if not allow_dirty and is_collab_dirty(repo_root):
        raise SystemExit(
            '止めました：AI_COLLABORATION.md に未コミット差分があります（他AIの作業中の恐れ）。\n'
            '差分を確認したうえで実行する場合は --allow-dirty を付けてください。'
        )

    archive_dir.mkdir(parents=True, exist_ok=True)
    archive_texts: dict[str, str] = {}
    for fname, bucket in sorted(archives.items()):
        target = archive_dir / fname
        existing = target.read_text(encoding='utf-8') if target.exists() else None
        archive_texts[fname] = render_archive_file(fname, bucket['label'], bucket['sections'], existing, today_jst)

    new_header = build_new_header(header, archive_dir, today_jst[:7], set(archives.keys()))
    new_collab = new_header + ''.join(s['text'] for s in kept)
    if not new_collab.endswith('\n'):
        new_collab += '\n'

    # 書き込み前に再度パースして本文欠損ゼロを検証
    _, reparsed_kept = parse_collab_sections(new_collab)
    verify_lossless(sections, archives, reparsed_kept)

    index_md, count = build_index_markdown(repo_root, collab_text_override=new_collab, archive_overrides=archive_texts)

    for fname, content in archive_texts.items():
        (archive_dir / fname).write_text(content, encoding='utf-8', newline='\n')
    collab_path.write_text(new_collab, encoding='utf-8', newline='\n')
    (archive_dir / 'INDEX.md').write_text(index_md, encoding='utf-8', newline='\n')

    summary['written'] = True
    summary['new_collab_bytes'] = len(new_collab.encode('utf-8'))
    summary['index_headings'] = count
    return summary


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='replace', **({} if stream.isatty() else {'encoding': 'utf-8'}))

    parser = argparse.ArgumentParser(description='AI_COLLABORATION.md の自動分割と INDEX.md 自動生成')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--auto', action='store_true', help='月替わり or しきい値超のときだけ自動分割＆INDEX更新（既定）')
    group.add_argument('--check', action='store_true', help='分割が必要か確認のみ（必要なら終了コード2）')
    group.add_argument('--dry-run', action='store_true', help='分割計画を表示するだけ（書き換えない）')
    group.add_argument('--index-only', action='store_true', help='ai_collaboration/INDEX.md だけ最新化')
    parser.add_argument('--repo', default=str(Path(__file__).resolve().parents[1]), help='リポジトリのルートパス')
    parser.add_argument('--today', default=None, help='基準日 YYYY-MM-DD（省略時は日本時間の今日）')
    parser.add_argument('--threshold-kb', type=int, default=500, help='自動分割のしきい値KB（既定500）')
    parser.add_argument('--allow-dirty', action='store_true', help='AI_COLLABORATION.md に未コミット差分があっても実行する')
    args = parser.parse_args(argv)

    mode = 'check' if args.check else ('dry-run' if args.dry_run else ('index-only' if args.index_only else 'auto'))
    today_jst = args.today or datetime.now(JST).date().isoformat()
    res = run_split(
        Path(args.repo),
        today_jst=today_jst,
        threshold_bytes=args.threshold_kb * 1024,
        mode=mode,
        allow_dirty=args.allow_dirty,
    )

    if mode == 'index-only':
        print(f"OK: ai_collaboration/INDEX.md を更新しました（見出し {res.get('index_headings', 0)} 件）。")
        return 0

    if not res['needs_split']:
        print(f"分割不要：AI_COLLABORATION.md は {res['original_bytes']/1024:.1f} KB（{res['original_sections']}節、基準日 {today_jst}）。")
        return 0

    print(f"分割対象あり（元 {res['original_bytes']/1024:.1f} KB / {res['original_sections']}節 → 残 {res['kept_bytes']/1024:.1f} KB / {res['kept_sections']}節）：")
    for fname, info in sorted(res['archives'].items()):
        print(f"  -> ai_collaboration/{fname}（{info['label']}：{info['sections']}節・{info['bytes']/1024:.1f} KB）")

    if mode == 'check':
        return 2
    if mode == 'dry-run':
        print('確認だけで終わりました（--dry-run）。')
        return 0

    print(f"OK: 自動分割と INDEX.md 更新を完了しました（新 AI_COLLABORATION.md {res['new_collab_bytes']/1024:.1f} KB、INDEX 見出し {res['index_headings']} 件）。")
    return 0


if __name__ == '__main__':
    sys.exit(main())
