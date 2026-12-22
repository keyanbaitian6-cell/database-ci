"""サイトセブンで「データのない台」だった台を、日・機種ごとに残す（2026-12-07 利用者「PC・閲覧ページ・共有カレンダー」）。

2026-12-06 の P-STATION は、36機種198台のうち22機種前後・69台がサイトに数値の無い台だった（入れ替え直後の機種など）。
取り込みは止まらずに飛ばす（`site777_session`）ので、DB には入らない。台数が少ない日が「取り込み漏れ」なのか
「サイトにデータが無い」のかを画面で分かるように、確定した日の分だけをここへ覚え、PC の保存データの画面と、
閲覧ページ・共有カレンダー（Google の閲覧用スクリプトの ?file=pscube-absent）へ数だけを出す。

- 覚える先：データフォルダの `site777-absent.json`（{日: {機種コード: {machine, racks}}}）。
  サイトセブンの取り込みの途中の控え（site777-staging）とは別にする（あちらは古い日を消すため）。
- 書き出し：`pscube-absent-days.json`（日ごとの機種数・台数だけ。台番号・機種名は出さない）。
- 採点・翌日候補・日次学習・前向き検証の数え方は変えない（印を出すだけ）。
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from file_io import atomic_writer

FILE_NAME = 'site777-absent.json'
EXPORT_NAME = 'pscube-absent-days.json'
EXPORT_FORMAT = 'pscube-absent-days'
STORE = 'pscube:c740601:20'
# 書き出すのは新しい方からこの日数まで（閲覧ページ・共有カレンダーの表示期間より長めに）。
EXPORT_DAYS = 400
_DAY = re.compile(r'\d{4}-\d{2}-\d{2}')


def _path(data_dir) -> Path:
    return Path(data_dir) / FILE_NAME


def read(data_dir) -> dict:
    """{日: {機種コード: {'machine': 機種名かNone, 'racks': [台番号]}}}。読めなければ空。"""
    try:
        raw = json.loads(_path(data_dir).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    days = {}
    if not isinstance(raw, dict):
        return {}
    for day, models in raw.items():
        if not isinstance(day, str) or not _DAY.fullmatch(day) or not isinstance(models, dict):
            continue
        kept = {}
        for model, entry in models.items():
            try:
                racks = sorted({int(r) for r in entry['racks']})
            except (TypeError, ValueError, KeyError):
                continue
            if racks:
                machine = entry.get('machine')
                kept[str(model)] = {'machine': machine if isinstance(machine, str) and machine else None, 'racks': racks}
        if kept:
            days[day] = kept
    return days


def _write(data_dir, days):
    with atomic_writer(_path(data_dir)) as out:
        json.dump(days, out, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def remember(data_dir, day, model, machine, racks) -> bool:
    """確定した日の1機種分を覚える（呼ぶ側が排他の鍵を持つ）。データのない台が無くなっていれば、その機種を外す。
    変わったら True。"""
    days = read(data_dir)
    models = days.get(day, {})
    wanted = sorted({int(r) for r in racks})
    current = models.get(str(model))
    if not wanted:
        if current is None:
            return False
        del models[str(model)]
    else:
        entry = {'machine': machine if isinstance(machine, str) and machine else None, 'racks': wanted}
        if current is not None and current['racks'] == wanted and (current['machine'] or None) == entry['machine']:
            return False
        models[str(model)] = entry
    if models:
        days[day] = models
    else:
        days.pop(day, None)
    _write(data_dir, days)
    return True


def summary(data_dir) -> dict:
    """{日: {'machines': 機種数, 'racks': 台数}}。"""
    result = {}
    for day, models in read(data_dir).items():
        # サイトセブンと台データオンライン（鍵が dd: で始まる）の両方が同じ台を覚えていても、1台・1機種と数える。
        seen, machines = set(), 0
        for _, entry in sorted(models.items()):
            fresh = set(entry['racks']) - seen
            machines += bool(fresh)
            seen |= fresh
        result[day] = {'machines': machines, 'racks': len(seen)}
    return result


def note_text(entry) -> str:
    """画面に出す1行。entry は summary() の1日分。"""
    return f'サイトにデータが無い台：{entry["machines"]}機種・{entry["racks"]}台（取り込んでいません）'


def export_document(data_dir) -> dict:
    """閲覧ページ・共有カレンダー用（日ごとの数だけ）。"""
    days = sorted(summary(data_dir).items(), reverse=True)[:EXPORT_DAYS]
    return {'format': EXPORT_FORMAT, 'version': 1, 'store': STORE,
            'days': [{'day': day, 'machines': e['machines'], 'racks': e['racks']} for day, e in sorted(days)]}


def write_export(data_dir) -> Path:
    path = Path(data_dir) / EXPORT_NAME
    with atomic_writer(path) as out:
        json.dump(export_document(data_dir), out, ensure_ascii=False, separators=(',', ':'))
    return path


def seed_from_log(data_dir, log_path=None, *, confirmed_at=(23, 30)) -> int:
    """この仕組みより前の取り込み（2026-12-07 朝の 12/6 分）を、サイトセブンの記録（racks_without_data）から覚える。
    その日の23:30（確定）より後に読んだ行だけ。既に覚えている機種は変えない。覚えた機種の数を返す。"""
    log_path = Path(log_path) if log_path else Path(data_dir) / 'logs' / 'site777-browser.log'
    try:
        lines = log_path.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return 0
    found = {}
    for line in lines:
        if '"racks_without_data"' not in line or '{' not in line:
            continue
        try:
            item = json.loads(line[line.index('{'):])
            day, at = item['day'], datetime.fromisoformat(item['at'])
            racks = [int(r) for r in item['racks']]
        except (ValueError, KeyError, TypeError):
            continue
        if not _DAY.fullmatch(str(day)) or not racks:
            continue
        settled = datetime.combine(date.fromisoformat(day), datetime.min.time()) + timedelta(
            hours=confirmed_at[0], minutes=confirmed_at[1])
        if at.replace(tzinfo=None) < settled:
            continue
        found[(day, str(item.get('model')))] = (item.get('machine'), racks)
    days = read(data_dir)
    added = 0
    for (day, model), (machine, racks) in sorted(found.items()):
        if model in days.get(day, {}):
            continue
        days.setdefault(day, {})[model] = {'machine': machine if isinstance(machine, str) and machine else None,
                                           'racks': sorted(set(racks))}
        added += 1
    if added:
        _write(data_dir, days)
    return added
