"""長町南の週イベント履歴。編集はSQLiteへ保存し、共有出力はまとめて更新する。"""
from datetime import date, datetime, timedelta, timezone
import json
import sqlite3
import unicodedata
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

import recommendations as rec

from event_history_data import (ASSET, KINDS, STORE, FOUR_RACKS, HALF_ROWS, load_base, empty_edits, materialize,
    clean_edits, edit_key, saved_name, machine_candidates, variety_week_lineup, capture_shortfall, not_captured, stamp,
    SHORTFALL_DAYS, machine_day_nets, auto_faces, SAIWAI_STORE, VARIETY_KEY,
    saiwaichou_base, store_edits, store_kinds, net_face, week_net_face, machine_day_signs, bounded_face, machine_day_totals, auto_grades,
    gap_end, gap_range, grade_gap, GAP_NET, item_day_net)

HISTORY_FILE = ASSET
EVENT_TYPES = KINDS
WEEKDAYS = '月火水木金土日'


def load_event_history(path=HISTORY_FILE):
    return load_base(path)['weeks']


def save_entries(db, location, base, group, entries):
    """編集をPCの記録へ保存する（窓の保存と、取り込み後の週表の自動作成で共通）。戻り値は (不一致の数, 形式違いの数)。"""
    current = clean_edits(store_edits(db.history_edits_raw(), location), base)[0]
    incoming = empty_edits()
    for entry in entries:
        entry['device'] = 'pc'
        now = datetime.now().astimezone()
        for old in current.get(group, []):
            if (old.get('week') == entry.get('week') if group == 'recommendations' else rec.result_key(old) == rec.result_key(entry) if group == 'recommendation_results' else edit_key(group, old) == edit_key(group, entry)):
                now = max(now, stamp(old['updated_at']) + timedelta(milliseconds=1))
        entry['updated_at'] = now.isoformat()
        incoming.setdefault(group, []).append(entry)
    payload = dict(empty_edits(), **{VARIETY_KEY: incoming}) if location == SAIWAI_STORE else incoming
    _changed, conflicts, rejected, _skipped_weeks = db.merge_history_edits(payload)
    return conflicts, rejected


# 取り込み後に、幸町のバラエティの週表を自動で作る（2026-12-01 利用者「このバラエティの週表は取り込んだら自動で作られるように
# してもらってもいい？いちいち手動でやるのめんどくさい」）。幸町だけ（幸町の週表はバラエティの1種類。長町南は1週に1種類で、
# 4台構成・半列を選ぶ週があるので自動では作らない）。見るのは、保存済みのいちばん新しい日の週とその前の週。
# 作り方は「バラエティの週表を作成」と同じ（variety_week_lineup）。手動のときに確認を出す場合（分類日の取り込み不足・
# 台数の疑い）は自動では作らず、理由を返す（利用者が確認して手動で作る）。消した週（removed）は作り直さない。
AUTO_VARIETY_WEEKS = 2


def jst_today():
    return datetime.now(timezone(timedelta(hours=9))).date().isoformat()


def auto_create_variety_weeks(db, location=SAIWAI_STORE, *, today=None):
    """戻り値は (作った週 [(週開始日, 分類日, 機種数)], 作らなかった週 [(週開始日, 理由)])。記録が足りない週は
    次の取り込みで見直すので、どちらにも入れない。
    today（既定は日本時間の今日）以降の日は使わない（2026-12-02 レビュー指摘2：月曜の夜、取り込みの途中〔前週比8割台〕で
    定期確認が動くと、その途中の月曜を分類日にして週表を作り、残りを取り込んでも作り直さなかった）。"""
    if location != SAIWAI_STORE:
        raise ValueError('週表の自動作成は幸町だけです。')
    if today is None:
        today = jst_today()
    base = saiwaichou_base()
    raw = store_edits(db.history_edits_raw(), location)
    current = clean_edits(raw, base)[0]
    existing = {w['week'] for w in current['weeks']} | {w['from'] for w in materialize(base, raw)[0]}
    records = [dict(store=s, day=d, machine=m, rack=r) for s, d, m, r in db.db.execute(
        'SELECT store,day,machine,rack FROM days WHERE store=? AND day<?', (location, today))]
    if not records:
        return [], []
    latest = date.fromisoformat(max(r['day'] for r in records))
    monday = latest - timedelta(days=latest.weekday())
    created, held, entries = [], [], []
    for back in reversed(range(AUTO_VARIETY_WEEKS)):
        start = (monday - timedelta(weeks=back)).isoformat()
        if start in existing:
            continue
        try:
            lineup, machines, doubtful = variety_week_lineup(records, start, location)
        except ValueError:
            continue
        shortfall = capture_shortfall(records, lineup, location)
        if shortfall:
            held.append((start, f'分類日（{lineup}）の保存台数が{shortfall[0]}台で、前後{SHORTFALL_DAYS}日で最も多い日'
                                f'（{shortfall[1]}台）の8割に届きません'))
            continue
        doubtful = not_captured(records, start, lineup, doubtful, location)
        if doubtful:
            held.append((start, '周辺の日に3台以上ある機種があります（' + '、'.join(doubtful) + '）'))
            continue
        entries.append(dict(store=location, type='バラエティ', week=start, lineup_day=lineup, machines=machines,
                            removed=False))
        created.append((start, lineup, len(machines)))
    if entries:
        save_entries(db, location, base, 'weeks', entries)
    return created, held


# 取り込み後に、長町南の週表の空欄へ顔文字を自動で入れる（2026-12-01 利用者「この日の差枚で顔文字は今後自動で入るようにして」）。
# 基準は窓の「この日の差枚で顔文字を入れる」と同じ（net_face：+3000以上😍・1000〜2999😀・0〜999😌・マイナス🥶）。
# 窓のボタンより慎重にする：①手で一度でも触ったマス（空欄に戻したマスを含む）には入れない ②その日の台数が週表と違う機種
# （取り込みの途中・入れ替え）は入れない（差枚の分からない台がある機種も入れない）。対象は AUTO_FACES_FROM 以降で、
# 保存済みのいちばん新しい日から AUTO_FACES_DAYS 日の日（過去の週を後から埋めない）。
# 日本時間の今日の分は入れない（営業中の途中の差枚で入れると、空欄でなくなり後から直らない。2026-12-02、定期確認からも
# 呼ぶようにしたため）。
AUTO_FACES_FROM = '2026-11-30'
AUTO_FACES_DAYS = 7


def auto_insert_faces(db, location=STORE, *, since=AUTO_FACES_FROM, today=None):
    """戻り値は {日: 入れた数}。today（既定は日本時間の今日）より前の日だけ。"""
    if location != STORE:
        raise ValueError('顔文字の自動挿入は長町南だけです。')
    if today is None:
        today = jst_today()
    latest = db.db.execute('SELECT MAX(day) FROM days WHERE store=? AND day<?', (location, today)).fetchone()[0]
    if latest is None:
        return {}
    first = max(since, (date.fromisoformat(latest) - timedelta(days=AUTO_FACES_DAYS - 1)).isoformat())
    if first > latest:
        return {}
    base = load_base()
    raw = store_edits(db.history_edits_raw(), location)
    touched = {(c['type'], c['week'], c['machine'], c['day']) for c in clean_edits(raw, base)[0]['cells']}
    names = {}
    for d, m in db.db.execute('SELECT day, machine FROM days WHERE store=? AND day BETWEEN ? AND ?', (location, first, latest)):
        names.setdefault(d, set()).add(m)
    totals = machine_day_totals(db, first, latest, location)
    signs = machine_day_signs(db, first, latest, location)
    entries, filled = [], {}
    for w in materialize(base, raw)[0]:
        if w['type'] not in KINDS or w['to'] < first or w['from'] > latest:
            continue
        start = date.fromisoformat(w['from'])
        for item in w['machines']:
            for i, current in enumerate(item['results']):
                d = (start + timedelta(days=i)).isoformat()
                if (current != '' or not first <= d <= latest or d in base.get('user_blank_days', ())
                        or (w['type'], w['from'], item['name'], d) in touched):
                    continue
                total = item_day_net(item, d, totals, names)
                face = week_net_face(w['type'], total, item['count']) if total is not None else None
                if face is None:
                    # 差枚の分からない台があっても、勝ち負けだけで決まれば入れる（2026-12-08、bounded_face）。
                    name = saved_name(item, names.get(d, set()))
                    found = signs.get((d, name)) if name else None
                    face = bounded_face(w['type'], found) if found and found['count'] == item['count'] else None
                if face is None or face not in base['symbols']:
                    continue
                entries.append(dict(store=location, type=w['type'], week=w['from'], machine=item['name'], day=d, value=face))
                filled[d] = filled.get(d, 0) + 1
    if entries:
        save_entries(db, location, base, 'cells', entries)
    return filled


def open_event_history(parent, on_pick, *, db_path, on_changed=None, path=HISTORY_FILE, location=STORE):
    from core import Store
    if location not in (STORE, SAIWAI_STORE):
        raise ValueError('対応していない店舗です。')
    saiwaichou = location == SAIWAI_STORE
    title = '幸町のバラエティ履歴' if saiwaichou else '長町南のイベント履歴'
    result_name = '優・良' if saiwaichou else '顔文字'
    rule_text = ('+3000枚以上＝😍　1000〜2999枚＝😀　0〜999枚＝😌　マイナス＝🥶'
                 '（半列は1台平均：301枚以上＝😇　101〜300枚＝😍　0〜100枚＝😀　マイナス＝🥶）')
    skipped_text = '差枚の分からない空欄'
    window = tk.Toplevel(parent)
    window.history_store = location
    window.title(title)
    window.geometry('1180x720')
    window.minsize(820, 440)
    frame = ttk.Frame(window, padding=12)
    frame.pack(fill='both', expand=True)
    status = tk.StringVar(value='読み込み中…')
    try:
        base = saiwaichou_base() if saiwaichou else load_base(path)
        db = Store(db_path)
        try:
            edits = [store_edits(db.history_edits_raw(), location)]
            records = [dict(store=s, day=d, machine=m, rack=r) for s,d,m,r in db.db.execute(
                'SELECT store,day,machine,rack FROM days WHERE store=?', (location,))]
        finally:
            db.close()
    except (OSError, ValueError, sqlite3.Error) as error:
        ttk.Label(frame, text=f'履歴ファイルを読めません：{error}', wraplength=760).pack(pady=24)
        return window
    index = {}
    for r in records:
        index.setdefault(r['day'], set()).add(r['machine'])
    dirty = [False]
    name_labels = {}
    ttk.Label(frame, text=title, style='H2.TLabel').pack(anchor='w')
    ttk.Label(frame, text=('優・良は自動で表示し、手入力・修正はPCで行います。→ はその機種・その日のデータを開きます。' if saiwaichou else
                          '記号はプルダウンで編集します。→ はその機種・その日のデータを開きます。記号の意味は未設定です。')).pack(anchor='w')
    controls = ttk.Frame(frame)
    controls.pack(fill='x', pady=8)
    kinds = (*store_kinds(location), rec.TYPE) if not saiwaichou else store_kinds(location)
    kind = tk.StringVar(value=kinds[0])
    kind_combo = ttk.Combobox(controls, textvariable=kind, values=kinds, state='readonly', width=14)
    kind_combo.pack(side='left')
    chosen = tk.StringVar()
    week_combo = ttk.Combobox(controls, textvariable=chosen, state='readonly', width=34)
    week_combo.pack(side='left', padx=8)
    content = ttk.Frame(frame)
    content.pack(fill='both', expand=True)
    # 表の真上（スクロールしない位置）。週表を開いているときだけ出す。
    auto_row = ttk.Frame(frame)
    auto_day = tk.StringVar()
    gap_note = tk.StringVar()
    if saiwaichou:
        # 幸町の優・良は表示のたびに差枚から自動判定する（2026-10-29 利用者指定、4大オススメと同じ）。自動の値は保存しない。
        ttk.Label(auto_row, text='空欄の日は、その日の機種合計差枚から自動表示：2,500枚以上＝優　0〜2,499枚＝良　'
                  'マイナス・差枚不明・台数不足は—。手入力した優・良が優先（「自動」で戻す）').pack(anchor='w')
        ttk.Label(auto_row, textvariable=gap_note, foreground='#b91c1c').pack(anchor='w')
    else:
        # 顔文字の自動挿入（4台構成・半列・バラエティ共通）。
        auto_daily = ttk.Frame(auto_row)
        auto_daily.pack(fill='x')
        ttk.Label(auto_daily, text=f'{result_name}の自動挿入：').pack(side='left')
        auto_combo = ttk.Combobox(auto_daily, textvariable=auto_day, state='readonly', width=10)
        auto_combo.pack(side='left', padx=4)
        ttk.Button(auto_daily, text=f'この日の差枚で{result_name}を入れる', command=lambda: auto_insert()).pack(side='left')
        ttk.Label(auto_daily, text=f'  {rule_text}（空欄だけ）').pack(side='left')
    canvas = tk.Canvas(content, highlightthickness=0)
    vertical = ttk.Scrollbar(content, orient='vertical', command=canvas.yview)
    horizontal = ttk.Scrollbar(content, orient='horizontal', command=canvas.xview)
    canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    canvas.grid(row=0, column=0, sticky='nsew')
    vertical.grid(row=0, column=1, sticky='ns')
    horizontal.grid(row=1, column=0, sticky='ew')
    content.columnconfigure(0, weight=1)
    content.rowconfigure(0, weight=1)
    table = ttk.Frame(canvas)
    canvas.create_window((0,0), window=table, anchor='nw')
    table.bind('<Configure>', lambda _: canvas.configure(scrollregion=canvas.bbox('all')))
    footer = ttk.Frame(frame)
    footer.pack(fill='x', pady=(8,0))
    ttk.Label(footer, textvariable=status).pack(side='left')

    def save_many(group, entries):
        # 別窓からの編集も取り込んだ上で、対象のセルだけを保存する（まとめて1回）。
        db = Store(db_path)
        try:
            conflicts, rejected = save_entries(db, location, base, group, entries)
            edits[0] = store_edits(db.history_edits_raw(), location)
        finally:
            db.close()
        dirty[0] = True
        status.set('PCに保存済み。次の保存か「共有へ反映」で共有用ファイルを更新します' + (f'（不一致{conflicts}件）' if conflicts else ''))
        if rejected:
            messagebox.showwarning('履歴の確認', f'形式が合わない編集{rejected}件を反映しませんでした。', parent=window)

    def save(group, entry):
        save_many(group, [entry])

    totals_cache = {}

    def day_totals(first, last):
        # 窓を開いている間は同じ期間を読み直さない（1週で約0.2〜0.3秒）。
        if (first, last) not in totals_cache:
            db = Store(db_path)
            try:
                totals_cache[(first, last)] = machine_day_totals(db, first, last, location)
            finally:
                db.close()
        return totals_cache[(first, last)]

    def names_for(w):
        return set().union(*(names for d,names in index.items() if w['from'] <= d <= w['to']))

    def link_machine(w, item):
        names = names_for(w)
        dialog = tk.Toplevel(window)
        dialog.title('履歴の機種と保存済みの機種を対応付ける')
        dialog.transient(window)
        ttk.Label(dialog, text=item['name'], padding=12).pack(anchor='w')
        candidates = machine_candidates(item['name'], names)
        loose = lambda n: ''.join(unicodedata.normalize('NFKC', n).replace('/', '').split())
        matches = [n for n in candidates if loose(n) == loose(item['name'])]
        initial = item.get('record_name') if item.get('record_name') in names else saved_name(item, names)
        value = tk.StringVar(value=initial or (matches[0] if len(matches) == 1 else ''))
        ttk.Label(dialog, text='同じ機種であることを確認して選んでください。').pack(padx=12)
        combo = ttk.Combobox(dialog, textvariable=value, values=candidates, state='readonly', width=62)
        combo.pack(padx=12, pady=12)
        def accept():
            if value.get() not in names:
                return
            try:
                save('links', dict(store=location, machine=item['name'], record_name=value.get()))
            except Exception as error:
                messagebox.showerror('保存できません', str(error), parent=dialog)
                return
            dialog.destroy()
            render()
        ttk.Button(dialog, text='この保存名に対応付ける', command=accept).pack(pady=(0,12))

    def changed_symbol(w, item, d, value, previous):
        previous = next((c['value'] for c in clean_edits(edits[0], base)[0]['cells'] if c['type'] == w['type']
                         and c['week'] == w['from'] and c['machine'] == item['name'] and c['day'] == d), previous)
        try:
            save('cells', dict(store=location, type=w['type'], week=w['from'], machine=item['name'], day=d,
                               value='' if value.get() == '自動' else value.get()))
            if saiwaichou:
                render()  # 自動の表示と赤字を手入力に合わせて描き直す。
                return
            # 最新の編集を重ねてから判定し、😍を付け外しした直後にも機種名の色を更新する。
            for week in materialize(base, edits[0])[0]:
                for machine in week['machines']:
                    label = name_labels.get((week['type'], week['from'], machine['name']))
                    if label is not None:
                        label.configure(foreground='#b91c1c' if not saiwaichou and week['type'] == 'バラエティ' and '😍' not in machine['results'] else '')
        except Exception as error:
            value.set(previous or ('自動' if saiwaichou else ''))
            messagebox.showerror('保存できません', str(error), parent=window)

    recommendation_drafts = {}

    def recommendation_table():
        from core import rack_net, implausible_numbers
        plans = rec.plans(edits[0].get('recommendations', []))
        all_plans = {p['week']: p for p in plans}
        all_plans.update(recommendation_drafts)
        labels = {f"{first}〜{rec.days(first)[-1]}": all_plans[first] for first in sorted(all_plans, reverse=True)}
        week_combo.configure(values=list(labels))
        if chosen.get() not in labels: chosen.set(next(iter(labels)))
        p = labels[chosen.get()]
        first, machines = p['week'], p['machines']
        lineup, choices = rec.candidates(records, first)
        result_index=rec.result_index(edits[0].get('recommendation_results',[]))
        names=sorted({r['machine'] for r in records if first<=r['day']<=rec.days(first)[-1] and any(rec.normal(r['machine'])==rec.normal(n) for n in machines)})
        result_records=[]
        if names:
            db=Store(db_path)
            try:
                query="SELECT store,day,machine,rack,json_remove(payload,'$.graph_measurement.preview_image') FROM days WHERE store=? AND day BETWEEN ? AND ? AND machine IN ("+','.join('?' for _ in names)+") AND json_valid(payload)"
                result_records=[dict(json.loads(payload),store=s,day=d,machine=m,rack=r) for s,d,m,r,payload in db.db.execute(query,(STORE,first,rec.days(first)[-1],*names))]
            finally:db.close()
        ttk.Label(table, text=f"選定元：{lineup or '保存データなし'} · 7台以上の機種から異なる4機種を選択", padding=8).grid(row=0, column=0, columnspan=8, sticky='w')
        values = []
        row = 1
        for slot, selected in enumerate(machines):
            available = {n for n, _ in choices}
            resolved = rec.saved_name(selected, available) or selected
            options = [n for n, _ in choices]
            if resolved not in options: options.insert(0, resolved)
            value = tk.StringVar(value=resolved)
            values.append(value)
            combo = ttk.Combobox(table, textvariable=value, values=options, state='readonly', width=50)
            combo.grid(row=row, column=0, columnspan=8, sticky='w', pady=(12, 5))
            combo.recommendation_slot = slot
            row += 1
            ttk.Label(table, text='台番号', padding=6).grid(row=row,column=0)
            for i,d in enumerate(rec.days(first)):
                ttk.Label(table,text=f'{d[5:]} {WEEKDAYS[i]}',padding=6).grid(row=row,column=i+1)
            row += 1
            rack_rows = rec.rows(result_records, first, selected)
            for rack, cells in rack_rows:
                ttk.Label(table,text=f'{rack}番',padding=6).grid(row=row,column=0,sticky='w')
                for i,r in enumerate(cells):
                    net = rack_net(r)[0] if r is not None and not implausible_numbers(r) else None
                    fields=dict(store=STORE,week=first,machine=selected,rack=rack,day=rec.days(first)[i])
                    saved=result_index.get(rec.result_key(fields))
                    choice='自動' if saved is None or saved['value'] is None else saved['value']
                    face=net_face(net) if net is not None else ''
                    cell=ttk.Frame(table,padding=2);cell.grid(row=row,column=i+1,sticky='ew')
                    variable=tk.StringVar(value=choice)
                    face_combo=ttk.Combobox(cell,textvariable=variable,values=['自動','',*rec.FACES],state='readonly',width=6)
                    face_combo.pack()
                    face_combo.recommendation_result=(rack,fields['day'])
                    def save_face(_=None,fields=fields,variable=variable):
                        try:
                            save('recommendation_results',dict(fields,value=None if variable.get()=='自動' else variable.get()))
                            render()
                        except Exception as error:messagebox.showerror('顔文字を保存できません',str(error),parent=window)
                    face_combo.bind('<<ComboboxSelected>>',save_face)
                    if choice=='自動':ttk.Label(cell,text=face or '—').pack()
                    text='—' if net is None else ('約' if r.get('jo_net') is None else '')+(f'{net:+,}' if net else '0')
                    ttk.Button(cell,text=text,width=12,state='normal' if r else 'disabled',command=lambda r=r:on_pick(r['machine'],r['day'])).pack()
                row += 1
            if not rack_rows:
                ttk.Label(table,text='この週の保存データはまだありません。',padding=8).grid(row=row,column=0,columnspan=8,sticky='w')
                row += 1
        def accept():
            try:
                selected = [v.get() for v in values]
                for old, new in zip(machines, selected):
                    if new != old and new not in {n for n, _ in choices}:
                        raise ValueError('7台以上の設置機種から選んでください。')
                entry = rec.plan(dict(store=STORE, week=first, machines=selected, updated_at=datetime.now().astimezone().isoformat(),device='pc'))
                save('recommendations', entry)
                recommendation_drafts.pop(first,None)
                render()
            except Exception as error:
                messagebox.showerror('4機種を保存できません',str(error),parent=window)
        ttk.Button(table,text='4機種を保存',command=accept).grid(row=row,column=0,columnspan=8,sticky='w',pady=10)
        ttk.Label(table,text='台ごとの差枚から自動表示：3,000枚以上😍 · 1,000枚以上😀 · 0枚以上😌 · マイナス🥶 · 不明—',padding=8).grid(row=row+1,column=0,columnspan=8,sticky='w')

    def create_recommendation_week():
        value=simpledialog.askstring('4大オススメの週を追加','週開始日（月曜日、例：2026-11-02）',parent=window)
        if not value:return
        try:
            rec.week(value)
            existing=rec.plans(edits[0].get('recommendations',[]))
            if value not in {p['week'] for p in existing}:
                recommendation_drafts[value]=dict(existing[0],week=value)
            kind.set(rec.TYPE);chosen.set(f"{value}〜{rec.days(value)[-1]}")
            render()
        except Exception as error:messagebox.showerror('週を追加できません',str(error),parent=window)

    def render(*_, reset=False):
        for child in table.winfo_children(): child.destroy()
        name_labels.clear()
        if kind.get() == rec.TYPE:
            auto_row.pack_forget()
            recommendation_table()
            return
        weeks, rejected = materialize(base, edits[0])
        selected = [w for w in weeks if w['type'] == kind.get()]
        labels = {f"{w['from']}〜{w['to']}": w for w in selected}
        week_combo.configure(values=list(labels))
        if reset or chosen.get() not in labels: chosen.set(next(iter(labels), ''))
        w = labels.get(chosen.get())
        if w is not None and not saiwaichou:
            first_day = date.fromisoformat(w['from'])
            options = [f"{(first_day+timedelta(days=i)).isoformat()} {WEEKDAYS[i]}" for i in range(7)]
            auto_combo.configure(values=options)
            if auto_day.get() not in options:
                # 既定は、その週で保存済みの記録がある最後の日（無ければ週の初日）。
                recorded = [o for o in options if o.split()[0] in index]
                auto_day.set(recorded[-1] if recorded else options[0])
            auto_row.pack(fill='x', pady=(0, 6), before=content)
        elif w is not None:
            auto_row.pack(fill='x', pady=(0, 6), before=content)
        else:
            auto_row.pack_forget()
        if w is None:
            ttk.Label(table, text='この種別の週表はまだありません。バラエティは「週表を作成」から追加できます。', padding=18).grid()
            return
        first = date.fromisoformat(w['from'])
        days = [(first+timedelta(days=i)).isoformat() for i in range(7)]
        ttk.Label(table, text='機種名・台数', padding=8).grid(row=0,column=0,sticky='w')
        for i,d in enumerate(days):
            ttk.Label(table, text=f'{d[5:]} {WEEKDAYS[i]}', padding=8).grid(row=0,column=i+1)
        automatic, totals, end = {}, {}, None
        if saiwaichou:
            recorded = sorted(d for d in index if w['from'] <= d <= w['to'])
            end = gap_end(recorded[-1] if recorded else None)
            try:
                totals = day_totals(min(w['from'], gap_range(end)[0]) if end else w['from'], w['to'])
            except (OSError, sqlite3.Error) as error:
                status.set(f'差枚を読めないため自動の優・良と赤字を表示できません：{error}')
            automatic = auto_grades(w, totals, index)
            gap_note.set(f'赤字：{end}までの5日間、機種合計差枚が+{GAP_NET}枚を超えた日なし'
                         '（今日は含めない。記録なし・差枚不明の日も超えていないと数え、手入力の優は超えた日と数える）'
                         if end else 'この週は記録がないため赤字判定はしません。')
        if w.get('lineup_day'):
            status.set(f"分類日：{w['lineup_day']}（作成時の構成で固定）" + ('・次の保存か「共有へ反映」で共有用ファイルを更新' if dirty[0] else ''))
        for row,item in enumerate(w['machines'],1):
            namebox = ttk.Frame(table, padding=(4,4))
            namebox.grid(row=row,column=0,sticky='w')
            red = (grade_gap(weeks, item, end, totals, index) if saiwaichou else
                   w['type'] == 'バラエティ' and '😍' not in item['results'])
            name_label = ttk.Label(namebox, text=f"{item['name']}  {item['count']}台", width=38,
                                   foreground='#b91c1c' if red else '')
            name_label.pack(anchor='w')
            name_labels[(w['type'], w['from'], item['name'])] = name_label
            ttk.Button(namebox, text='保存名の対応を確認', command=lambda w=w,m=item: link_machine(w,m)).pack(anchor='w')
            for i,d in enumerate(days):
                cell=ttk.Frame(table,padding=(4,4)); cell.grid(row=row,column=i+1)
                saved_value=item['results'][i]
                value=tk.StringVar(value=(saved_value or '自動') if saiwaichou else saved_value)
                combo=ttk.Combobox(cell,textvariable=value,values=['自動' if saiwaichou else '',*base['symbols']],state='readonly',width=5 if saiwaichou else 4)
                combo.pack(side='left')
                combo.bind('<<ComboboxSelected>>',lambda _,w=w,m=item,d=d,v=value,p=saved_value: changed_symbol(w,m,d,v,p))
                if saiwaichou and not saved_value:
                    ttk.Label(cell,text=automatic.get((item['name'],d),'—'),width=2).pack(side='left',padx=(2,0))
                name=saved_name(item,index.get(d,set()))
                ttk.Button(cell,text='→' if name else '—',width=3,state='normal' if name else 'disabled',
                    command=lambda n=name,d=d:on_pick(n,d)).pack(side='left')
        if rejected: status.set(f'形式が合わない編集{rejected}件を表示していません。')

    def create_week(week_kind='バラエティ'):
        # 4台構成（設置ちょうど4台の機種）も同じ流れで作る（2026-11-17 利用者「PCで作れるように」）。
        # 半列（設置7〜8台の機種）も同じ流れ（2026-12-08 利用者「今週の長町南の半列のイベントの表…」）。
        four=week_kind==FOUR_RACKS
        half=week_kind==HALF_ROWS
        value=simpledialog.askstring(f'{week_kind}の週表を作成','週開始日（月曜日、例：2026-10-12）',parent=window)
        if not value: return
        try:
            all_weeks,_=materialize(base,edits[0])
            if any(w['from']==value for w in all_weeks): raise ValueError('この週のイベント表は既にあります（1週に1種類）。')
            lineup,machines,doubtful=variety_week_lineup(records,value,location,week_kind)
            notes=[]
            shortfall=capture_shortfall(records,lineup,location)
            if shortfall:
                notes.append(f'分類日（{lineup}）の保存台数は{shortfall[0]}台で、前後{SHORTFALL_DAYS}日で最も多い日（{shortfall[1]}台）の8割に届きません。'
                             + ('この時期は取り込みが少なく、4台の機種が3台以下に見えている可能性があります。' if four else
                                'この時期は取り込みが少なく、7〜8台の機種が6台以下に見えている可能性があります。' if half else
                                'この時期は取り込みが少なく、3台以上の機種が1〜2台に見えている可能性があります。' if saiwaichou else
                                'この時期は取り込みが少なく、4台以上の機種が1〜3台に見えている可能性があります。'))
            if doubtful and four:
                notes.append(f'次の機種は周辺の日に4台ありましたが、分類日（{lineup}）は3台以下で、この週表に入りません（取り込み不足の可能性）。\n' + '\n'.join(doubtful))
            elif doubtful and half:
                notes.append(f'次の機種は周辺の日に7〜8台ありましたが、分類日（{lineup}）は6台以下で、この週表に入りません（取り込み不足か入れ替えの可能性）。\n' + '\n'.join(doubtful))
            elif doubtful:
                notes.append(f'次の機種は周辺の日に{3 if saiwaichou else 4}台以上あり、取り込み不足の可能性があります。\n' + '\n'.join(doubtful))
            if notes and not messagebox.askyesno('機種台数の確認',
                    '\n\n'.join(notes) + '\n\nこの構成で週表を作成しますか？', parent=window):
                return
            save('weeks',dict(store=location,type=week_kind,week=value,lineup_day=lineup,machines=machines,removed=False))
            kind.set(week_kind); chosen.set(f"{value}〜{(date.fromisoformat(value)+timedelta(days=6)).isoformat()}")
            render()
        except Exception as error: messagebox.showerror('週表を作成できません',str(error),parent=window)

    def auto_insert():
        # 長町南の顔文字。選んだ日の合計差枚で判定し、入力済みのセルは変えない。
        weeks, _rejected = materialize(base, edits[0])
        w = next((x for x in weeks if x['type'] == kind.get() and f"{x['from']}〜{x['to']}" == chosen.get()), None)
        target = auto_day.get()
        if w is None or not target:
            messagebox.showinfo('自動挿入', 'イベントの週と日付を選んでから押してください。', parent=window)
            return
        target = target_label = target.split()[0]
        try:
            db = Store(db_path)
            try:
                nets = machine_day_nets(db, target, target, location)
                signs = machine_day_signs(db, target, target, location)
            finally:
                db.close()
            cells, skipped = auto_faces(w, nets, index, base['symbols'], base.get('user_blank_days', ()),
                                        only_day=target, signs=signs)
            if not cells:
                messagebox.showinfo('自動挿入', f'{target_label}に入れられる空欄がありません。' + (f'\n{skipped_text}が{skipped}件あります。' if skipped else ''), parent=window)
                return
            if not messagebox.askyesno('自動挿入', f'{target_label}の空欄{len(cells)}件に{result_name}を入れます（入力済みのセルは変えません）。\n'
                    + rule_text + '\n' + (f'{skipped_text}{skipped}件は空欄のままです。\n' if skipped else '') + '入れますか？', parent=window):
                return
            save_many('cells', [dict(store=location, type=w['type'], week=w['from'], machine=m, day=d, value=v) for m, d, v in cells])
            render()
            status.set(f'{target_label}に{result_name}を{len(cells)}件入れました。' + (f'{skipped_text}{skipped}件は空欄のままです。' if skipped else '') + '次の保存か「共有へ反映」で共有用ファイルを更新します。')
        except Exception as error:
            messagebox.showerror('自動挿入できません', str(error), parent=window)

    def publish():
        if dirty[0] and on_changed:
            on_changed()
            dirty[0]=False
            status.set('共有用ファイルの更新を依頼しました。結果はPCの作業記録に表示します。')
    def close():
        publish(); window.destroy()
    ttk.Button(controls,text='バラエティの週表を作成',command=create_week).pack(side='left')
    if not saiwaichou:
        ttk.Button(controls,text='4台構成の週表を作成',command=lambda:create_week(FOUR_RACKS)).pack(side='left',padx=4)
        ttk.Button(controls,text='半列の週表を作成',command=lambda:create_week(HALF_ROWS)).pack(side='left',padx=4)
        ttk.Button(controls,text='4大オススメの週を追加',command=create_recommendation_week).pack(side='left',padx=4)
    ttk.Button(footer,text='共有へ反映',command=publish).pack(side='right')
    ttk.Button(footer,text='閉じる',command=close).pack(side='right',padx=8)
    kind_combo.bind('<<ComboboxSelected>>',lambda _:render(reset=True))
    week_combo.bind('<<ComboboxSelected>>',render)
    window.protocol('WM_DELETE_WINDOW',close)
    window.flush_history = publish

    def reload_history():
        # 取り込み後に週表を自動で作ったとき（2026-12-01）、開いている窓にも出す。記録・編集を読み直して描き直す。
        db = Store(db_path)
        try:
            edits[0] = store_edits(db.history_edits_raw(), location)
            fresh = [dict(store=s,day=d,machine=m,rack=r) for s,d,m,r in db.db.execute(
                'SELECT store,day,machine,rack FROM days WHERE store=?', (location,))]
        finally:
            db.close()
        records[:] = fresh
        index.clear()
        for r in records:
            index.setdefault(r['day'], set()).add(r['machine'])
        totals_cache.clear()
        render()
    window.reload_history = reload_history
    status.set('編集はPCに保存します。共有への反映はまとめて行います。')
    render()
    return window
