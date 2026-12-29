from datetime import date, datetime
from pathlib import Path
import base64
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import tkinter.font as tkfont
import error_log
import forward_validation
import daily_learning_ui
import store_pattern_ui
import input_versions
import pscube_import
from event_calendar import PscubeEvents, open_event_calendar
from event_history import open_event_history as show_event_history, auto_create_variety_weeks, auto_insert_faces
from file_io import schedule_export_temp_cleanup, start_export_temp_cleanup, start_snapshot_folder_cleanup
from machine_list import build_machine_list_tab
from variety_rainbow import build_variety_tab
from output_worker import OutputWorker, refresh_outputs
from backup_status_ui import BackupStatusPanel

from core import (CONFIRMED_SETTING_OPTIONS, DATE_EVENT_OPTIONS, STORE_NAMES, Store, delete_options, delete_records, export_backup, snapshot_store, import_backup, normalize_machine_name,
                  latest_backup_file, list_snapshots, load_settings, new_backup_files, report, resolve_sync_dir, restore_backup, save_settings, write_sync_mark,
                  summary_report, undo_last_save, pull_shared_events, pull_shared_rainbow, pull_shared_history, db_changed_at, enable_wal)

def runtime_root():
    """Keep user data beside the project when running a packaged Windows app."""
    if getattr(sys, 'frozen', False):
        executable_dir = Path(sys.executable).resolve().parent
        for candidate in (executable_dir.parent, executable_dir.parent.parent, executable_dir):
            if (candidate / 'data').exists() or (candidate / 'app.py').exists():
                return candidate
        return executable_dir
    return Path(__file__).parent


ROOT = runtime_root()
DATA_DIR = ROOT / 'data'


def meruhen_browser_command(window_id):
    """メルヘンの取り込み窓1つの起動コマンド（個別の取り込みと一括取り込みで共通。一括は店・日・向きを後ろに足す）。"""
    if getattr(sys, 'frozen', False):
        executable_dir = Path(sys.executable).resolve().parent
        browser_candidates = (
            executable_dir / 'database-browser.exe',
            executable_dir.parent / 'database-browser' / 'database-browser.exe',
        )
        browser = next((candidate for candidate in browser_candidates if candidate.exists()), None)
        if browser is None:
            raise OSError('database-browser.exe が見つかりません。database/bin の配布フォルダ一式をそろえてください。')
        return [str(browser), str(ROOT / 'data' / 'database.sqlite3'), str(ROOT / 'reports'), window_id]
    return [sys.executable, str(ROOT / 'browser_import.py'),
            str(ROOT / 'data' / 'database.sqlite3'), str(ROOT / 'reports'), window_id]


def source_version(root=None):
    """起動したソースの版（git のコミットの先頭7文字）。分からなければ「不明」。git コマンドは使わない（2026-11-23）。"""
    git = Path(root or ROOT).parent / '.git'
    try:
        if git.is_file():
            pointer = git.read_text(encoding='utf-8').strip()
            if pointer.startswith('gitdir:'):
                raw = pointer[7:].strip()
                git = Path(raw) if Path(raw).is_absolute() else (git.parent / raw).resolve()
        head = (git / 'HEAD').read_text(encoding='utf-8').strip()
        if not head.startswith('ref: '):
            return head[:7] or '不明'
        ref = head[5:].strip()
        if not ref:
            return '不明'
        if (git / ref).is_file():
            return (git / ref).read_text(encoding='utf-8').strip()[:7] or '不明'
        common = git
        if (git / 'commondir').is_file():
            rel = (git / 'commondir').read_text(encoding='utf-8').strip()
            common = Path(rel) if Path(rel).is_absolute() else (git / rel).resolve()
            if (common / ref).is_file():
                return (common / ref).read_text(encoding='utf-8').strip()[:7] or '不明'
        for line in (common / 'packed-refs').read_text(encoding='utf-8').splitlines():
            if line.startswith('#') or line.startswith('^'):
                continue
            if line.endswith(' ' + ref):
                return line[:7] or '不明'
    except OSError:
        pass
    return '不明'


def version_update_notice(started, current):
    """起動時の版と今の作業フォルダの版が違うときだけ、PCアプリに出す案内文を返す（同じ・不明は None）。"""
    if not started or not current or started == '不明' or current == '不明' or started == current:
        return None
    return (f'PCアプリのコードが新しくなりました（起動時 {started} → 今 {current}）。'
            '取り込みが終わったら起動し直すと新しい版になります。')


MACHINE_DEFAULT = ''
ALL_DAYS_LABEL = 'すべての日付'
ALL_STORES_LABEL = 'すべての店舗'
# P’s CUBE（専用の記録）を、メルヘンの2店舗と並べて選べるようにする（利用者の指示、2026-10-02）。
# 店舗の表示名は「P-STATION」（2026-11-23 利用者指定。内部キー・保存先は pscube のまま）。
PSCUBE_KEY = 'pscube'
PSCUBE_LABEL = 'P-STATION'
# 同期フォルダの知らせ（画面上の帯）を出し直す間隔。
SYNC_BANNER_INTERVAL_MS = 30000
# 作業フォルダの git 版が進んでいないか確かめる間隔（DATABASE_REVIEW_20261203.md の5、2026-12-05）。
VERSION_CHECK_FIRST_MS = 10_000
VERSION_CHECK_INTERVAL_MS = 60_000
PSCUBE_VIEWER_URL = 'https://keyanbaitian6-cell.github.io/database-viewer/pscube/'
# 起動中に同期フォルダのAndroidのP’s CUBEを確かめる間隔（poll_pscube_from_sync）。最初は起動の15秒後。
PSCUBE_SYNC_FIRST_MS = 15_000
PSCUBE_SYNC_POLL_MS = 120_000
# Kept only for the Chrome-extension filename format they still describe;
# no PC-side UI decodes these anymore (see AI_COLLABORATION.md).
GRAPH_DOWNLOAD_RE = re.compile(
    r'database-graph-rack-(\d+)-(\d{4}-\d{2}-\d{2})(?:~s(nagamachiminami|saiwaichou|vegasnakakecho))?(?:~m([A-Za-z0-9_-]+)~)?-.+\.png')
LIST_DOWNLOAD_RE = re.compile(
    r'database-list-(\d{4}-\d{2}-\d{2})(?:~s(nagamachiminami|saiwaichou|vegasnakakecho))?(?:~m([A-Za-z0-9_-]+)~)?-.+\.png')


# HTML変換アプリ（html_converter）の補完用JSONの保存先。保存から3時間は「バックアップを読み込む」がここを開く
# （2026-11-06。それ以外のときは今までどおり Windows が覚えている場所）。
CONVERTER_JSON_DIR = Path(__file__).resolve().parent.parent / 'html_converter' / 'data' / 'backup_json'
CONVERTER_RECENT_SECONDS = 3 * 3600


def recent_converter_folder(folder=None, now=None):
    folder = Path(folder or CONVERTER_JSON_DIR)
    now = datetime.now().timestamp() if now is None else now
    try:
        recent = any(now - f.stat().st_mtime <= CONVERTER_RECENT_SECONDS for f in folder.glob('*.json'))
    except OSError:
        return {}
    return {'initialdir': str(folder)} if recent else {}


def anaslo_converter_command():
    """アナスロのHTML変換アプリ（html_converter/）を別の窓で開くコマンドと作業フォルダ（2026-11-06 利用者
    「databaseにアナスロ取り込みのやつって組み込める？」→ 案1「PC版にボタン」）。画面・操作は変換アプリのまま。
    P-STATION は保存先の初期値が同期フォルダで、起動中のPC版が数分おきに自動で読み込む（pscube_import.ANDROID_SYNC_NAME）。"""
    if getattr(sys, 'frozen', False):
        raise OSError('配布版（EXE）からは開けません。html_converter/start.cmd から開いてください。')
    app_path = Path(__file__).resolve().parent.parent / 'html_converter' / 'app.py'
    if not app_path.is_file():
        raise OSError('html_converter/app.py が見つかりません。')
    return [sys.executable, str(app_path)], app_path.parent


def site777_browser_command(window_id=None):
    """サイトセブン（スマホ会員）をAndroidとして開くブラウザ（site777_browser.py）を別の窓で開くコマンド
    （2026-11-07 利用者「PC版でandroidユーザーとしてブラウザを開いてログインをしたい」）。"""
    if getattr(sys, 'frozen', False):
        raise OSError('配布版（EXE）からは開けません。database/start.cmd から開いてください。')
    here = Path(__file__).resolve().parent
    command = [sys.executable, str(here / 'site777_browser.py'), str(here / 'data')]
    if window_id:
        command.append(str(window_id))
    return command, here


def daidata_browser_command(window_id=None):
    """台データオンライン（P-STATION 101200）をAndroidスマホとして開くブラウザ（daidata_browser.py）を別の窓で開くコマンド。"""
    if getattr(sys, 'frozen', False):
        raise OSError('配布版（EXE）からは開けません。database/start.cmd から開いてください。')
    here = Path(__file__).resolve().parent
    command = [sys.executable, str(here / 'daidata_browser.py'), str(here / 'data')]
    if window_id:
        command.append(str(window_id))
    return command, here


def decode_machine_token(token):
    if not token:
        return None
    try:
        padding = '=' * (-len(token) % 4)
        name = base64.urlsafe_b64decode(token + padding).decode('utf-8').strip()
    except (ValueError, UnicodeDecodeError):
        return None
    return name or None


class BackupConflictsDialog(tk.Toplevel):
    """List records whose numbers differ from what is already saved.

    Nothing here is applied automatically -- the import already wrote the
    safe (new/graph-only) records. Each conflict needs an explicit decision
    from the user before this dialog will overwrite anything.
    """

    def __init__(self, parent, conflicts):
        super().__init__(parent)
        self.title('バックアップの不一致を確認')
        self.geometry('860x620')
        self.transient(parent)
        self.grab_set()
        self.selected = []
        ttk.Label(self, text='数値または設定情報が一致しない記録があります。日付ごとにまとめて表示しています。'
                              '取り込んだ内容を使う場合だけチェックしてください。',
                  font=('Yu Gothic UI', 13, 'bold'), wraplength=820).pack(anchor='w', padx=16, pady=(14, 8))

        wrapper = ttk.Frame(self)
        wrapper.pack(fill='both', expand=True, padx=16)
        canvas = tk.Canvas(wrapper, highlightthickness=0)
        bar = ttk.Scrollbar(wrapper, orient='vertical', command=canvas.yview)
        grid = ttk.Frame(canvas)
        window = canvas.create_window((0, 0), window=grid, anchor='nw')
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side='left', fill='both', expand=True)
        bar.pack(side='right', fill='y')
        grid.bind('<Configure>', lambda _e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))

        fields = (('games', '総回転数'), ('bb', 'BB'), ('rb', 'RB'), ('max_hold', '最大持玉'),
                  ('confirmed_setting', '設定情報'))
        groups = {}
        order = []
        for local, incoming in conflicts:
            key = (local['store'], local['day'])
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append((local, incoming))
        order.sort(key=lambda key: key[1], reverse=True)

        self.checks = []
        for row_index, key in enumerate(order):
            store_key, day = key
            items = sorted(groups[key], key=lambda pair: (pair[0]['machine'], int(pair[0]['rack'])))
            card = ttk.LabelFrame(
                grid, padding=8,
                text=f'{STORE_NAMES.get(store_key, store_key)}｜{day}｜{len(items)}台が不一致')
            card.grid(row=row_index, column=0, sticky='ew', pady=4)
            grid.columnconfigure(0, weight=1)

            group_vars = []
            all_var = tk.BooleanVar(value=False)
            ttk.Checkbutton(
                card, text='この日をまとめて上書きする', variable=all_var,
                command=lambda vars_=group_vars, all_var=all_var: [v.set(all_var.get()) for v in vars_],
            ).pack(anchor='w', pady=(0, 4))

            for local, incoming in items:
                diff = ', '.join(f'{label} {local.get(field)}→{incoming.get(field)}'
                                  for field, label in fields
                                  if local.get(field) != incoming.get(field))
                var = tk.BooleanVar(value=False)
                group_vars.append(var)
                ttk.Checkbutton(
                    card, text=f'{local["machine"]}｜{local["rack"]}番台：{diff}', variable=var,
                ).pack(anchor='w')
                self.checks.append((var, incoming))

        buttons = ttk.Frame(self)
        buttons.pack(fill='x', padx=16, pady=12)
        ttk.Button(buttons, text='閉じる（何も上書きしない）', command=self.destroy).pack(side='right')
        ttk.Button(buttons, text='チェックした内容で上書きして保存', command=self.accept).pack(side='right', padx=8)

    def accept(self):
        self.selected = [incoming for var, incoming in self.checks if var.get()]
        self.destroy()


# PC本体の見た目（2026-10-04、利用者が渡した Flip7 Design System を参考に。結果のHTML＝core.FLIP7_CSS と同じ配色）。
# ティール・コーラル・ゴールド・クリーム、ティールの淡い背景。並び・文言・働きは変えない。
F7 = dict(page='#EFF8F7', card='#FFFFFF', ink='#1E3B3A', mute='#5D7472', line='#CFE9E6',
          teal='#2BA8A2', teal_l='#3CC4BD', teal_d='#1E8C86', teal_bg='#E8F6F5', tab='#D6EEEC',
          gold='#FFD23F', gold_l='#FFE47A', gold_d='#E6B800', coral='#EF6C4A', coral_l='#FF8A6A',
          coral_d='#D45233', cream='#FFF8E7', sky='#5DADE2')


def _mix(a, b, t):
    a, b = int(a[1:], 16), int(b[1:], 16)
    return '#' + ''.join(f'{round(((a >> s) & 255) * (1 - t) + ((b >> s) & 255) * t):02x}' for s in (16, 8, 0))


class GradientButton(tk.Canvas):
    """利用者指定のボタンデザイン（CSSの .btn-grad）をTkで再現したもの。

    背景は #16A085 → #F4D03F（51%）→ #16A085 の横グラデーションを幅200%で敷き、
    マウスを乗せると0.5秒かけて右端（background-position: right center）へ流す。
    角丸10・文字は白・余白は上下15／左右45。影（0 0 20px #eee）は淡い背景では
    ほぼ見えないため省いた。キーボードでもフォーカスして Enter／Space で押せる。
    """
    STOPS = ((0.0, '#1E8C86'), (0.51, '#FFD23F'), (1.0, '#1E8C86'))   # 2026-10-04：Flip7のティールとゴールド

    def __init__(self, parent, text, command, font=('Yu Gothic UI', 12, 'bold'), padx=45, pady=15,
                 radius=None, background=F7['page']):
        measure = tkfont.Font(root=parent, font=font)
        width = measure.measure(text) + 2 * padx
        height = measure.metrics('linespace') + 2 * pady
        radius = height // 2 if radius is None else radius   # 丸い両端（ピル形）
        super().__init__(parent, width=width, height=height, highlightthickness=0, bd=0, background=background,
                         cursor='hand2', takefocus=1)
        self.command, self.width, self._offset, self._job = command, width, 0.0, None
        span = 2 * width
        row = []
        for x in range(span):
            at = x / (span - 1)
            for (s0, c0), (s1, c1) in zip(self.STOPS, self.STOPS[1:]):
                if at <= s1:
                    row.append(_mix(c0, c1, (at - s0) / (s1 - s0)))
                    break
        self._image = tk.PhotoImage(master=self, width=span, height=height)
        self._image.put(' '.join(['{' + ' '.join(row) + '}'] * height))
        self._picture = self.create_image(0, 0, image=self._image, anchor='nw')
        # 角丸：四隅の円の外側だけを背景色で塗りつぶす。
        steps = 16
        for cx, cy, sx, sy in ((radius, radius, -1, -1), (width - radius, radius, 1, -1),
                               (radius, height - radius, -1, 1), (width - radius, height - radius, 1, 1)):
            arc = [(cx + sx * radius * math.cos(math.pi / 2 * i / steps),
                    cy + sy * radius * math.sin(math.pi / 2 * i / steps)) for i in range(steps + 1)]
            corner = (cx + sx * radius, cy + sy * radius)
            self.create_polygon(*[v for point in (*arc, corner) for v in point], fill=background, outline=background)
        self.create_text(width / 2, height / 2, text=text, fill='#ffffff', font=font)
        self._focus = self.create_rectangle(3, 3, width - 4, height - 4, outline='', dash=(2, 2))
        self.bind('<Enter>', lambda _e: self._slide(-width))
        self.bind('<Leave>', lambda _e: self._slide(0))
        self.bind('<ButtonRelease-1>', self._release)
        self.bind('<FocusIn>', lambda _e: self.itemconfigure(self._focus, outline='#ffffff'))
        self.bind('<FocusOut>', lambda _e: self.itemconfigure(self._focus, outline=''))
        for key in ('<Return>', '<KeyRelease-space>'):
            self.bind(key, lambda _e: self.command())

    def _release(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.command()

    def _slide(self, target, duration=500, frame=16):
        if self._job:
            self.after_cancel(self._job)
        start, count = self._offset, max(1, duration // frame)

        def step(i=1):
            self._offset = start + (target - start) * (i / count)
            self.coords(self._picture, round(self._offset), 0)
            self._job = self.after(frame, step, i + 1) if i < count else None
        step()


class FlipTitle(tk.Canvas):
    """画面の題字：扇形に広げた5枚のカードと、クリーム地・濃い枠の少し傾いたリボン（Flip7のロゴ風）。"""

    def __init__(self, parent, text):
        font = tkfont.Font(root=parent, family='Yu Gothic UI', size=20, weight='bold')
        text_w, text_h = font.measure(text), font.metrics('linespace')
        fan_w, pad = 74, 22
        width, height = fan_w + text_w + 2 * pad + 30, max(64, text_h + 26)
        super().__init__(parent, width=width, height=height, highlightthickness=0, bd=0, background=F7['page'])
        ink = F7['ink']
        # 扇形のカード（-24°〜24°）。最後の1枚に「7」。
        pivot_x, pivot_y, card_w, card_h = 34, height - 8, 22, 34
        colors = (F7['coral'], F7['sky'], F7['teal'], F7['gold'], F7['cream'])
        for angle, color in zip((-24, -12, 0, 12, 24), colors):
            rad = math.radians(angle)
            corners = []
            for dx, dy in ((-card_w / 2, -card_h - 10), (card_w / 2, -card_h - 10), (card_w / 2, -10), (-card_w / 2, -10)):
                corners += [pivot_x + dx * math.cos(rad) - dy * math.sin(rad), pivot_y + dx * math.sin(rad) + dy * math.cos(rad)]
            self.create_polygon(*corners, fill=color, outline=ink, width=2)
        rad = math.radians(24)
        cx, cy = pivot_x - (-10 - card_h / 2) * math.sin(rad), pivot_y + (-10 - card_h / 2) * math.cos(rad)
        self.create_text(cx, cy, text='7', fill=F7['gold_d'], angle=-24, font=('Yu Gothic UI', 13, 'bold'))
        # リボン：影（ティール）→ クリーム地・濃い枠の平行四辺形。全体を少し（2°）傾ける。
        x0, x1, y0, y1, skew = fan_w, width - 6, 8, height - 10, 6
        center_x, center_y = (x0 + x1) / 2, (y0 + y1) / 2
        tilt = math.radians(-2)

        def rotated(points, shift=0):
            out = []
            for x, y in zip(points[::2], points[1::2]):
                x, y = x - center_x, y - center_y
                out += [center_x + x * math.cos(tilt) - y * math.sin(tilt) + shift,
                        center_y + x * math.sin(tilt) + y * math.cos(tilt) + shift]
            return out
        body = [x0 + skew, y0, x1, y0, x1 - skew, y1, x0, y1]
        self.create_polygon(*rotated(body, 4), fill=F7['teal_d'], outline=F7['teal_d'])
        self.create_polygon(*rotated(body), fill=F7['cream'], outline=ink, width=3)
        self.create_text(center_x, center_y, text=text, fill=F7['teal_d'], angle=2, font=font)


def apply_style(root):
    """One look for the whole window (2026-10-04: Flip7 colours — teal, coral, gold and cream on a
    light teal page; gold for the primary action, coral for deleting; same layout and wording)."""
    page, hairline, ink, mute = F7['page'], F7['line'], F7['ink'], F7['mute']
    style = ttk.Style(root)
    style.theme_use('clam')
    root.configure(background=page)
    base = ('Yu Gothic UI', 10)
    style.configure('.', background=page, foreground=ink, font=base, bordercolor=hairline,
                    lightcolor=page, darkcolor=page, focuscolor=page)
    style.configure('TFrame', background=page)
    style.configure('TLabel', background=page, foreground=ink)
    style.configure('Title.TLabel', font=('Yu Gothic UI', 24, 'bold'), foreground=F7['teal_d'])
    style.configure('H2.TLabel', font=('Yu Gothic UI', 15, 'bold'), foreground=F7['teal_d'])
    style.configure('H3.TLabel', font=('Yu Gothic UI', 10, 'bold'), foreground=F7['teal_d'])
    style.configure('Sub.TLabel', foreground=mute)
    style.configure('TNotebook', background=page, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure('TNotebook.Tab', background=F7['tab'], foreground=F7['teal_d'], padding=(18, 9), borderwidth=0,
                    font=('Yu Gothic UI', 10, 'bold'))
    style.map('TNotebook.Tab', background=[('selected', F7['teal']), ('active', F7['teal_bg'])],
              foreground=[('selected', '#ffffff')])
    style.configure('TLabelframe', background=page, bordercolor=F7['teal_l'], relief='solid')
    style.configure('TLabelframe.Label', background=page, foreground=F7['teal_d'], font=('Yu Gothic UI', 10, 'bold'))
    for name in ('TCheckbutton', 'TRadiobutton'):
        style.configure(name, background=page, indicatorbackground=F7['cream'], indicatorforeground=F7['teal_d'],
                        upperbordercolor=F7['teal_l'], lowerbordercolor=F7['teal_l'])
        style.map(name, background=[('active', page)], indicatorbackground=[('selected', F7['gold'])])
    style.configure('TButton', background=F7['tab'], foreground=F7['teal_d'], padding=(14, 7), borderwidth=0, relief='flat',
                    font=('Yu Gothic UI', 10, 'bold'))
    style.map('TButton', background=[('pressed', F7['teal_l']), ('active', F7['teal_bg'])],
              foreground=[('disabled', mute)])
    style.configure('Accent.TButton', background=F7['gold'], foreground=ink, font=('Yu Gothic UI', 12, 'bold'),
                    padding=(18, 8))
    style.map('Accent.TButton', background=[('pressed', F7['gold_d']), ('active', F7['gold_l'])],
              foreground=[('disabled', mute)])
    # 消す・戻せない操作はコーラル（結果のHTMLの注意の色と同じ）。
    style.configure('Danger.TButton', background=F7['coral'], foreground='#ffffff', font=('Yu Gothic UI', 10, 'bold'),
                    padding=(14, 7), borderwidth=0, relief='flat')
    style.map('Danger.TButton', background=[('pressed', F7['coral_d']), ('active', F7['coral_l'])])
    style.configure('Link.TButton', background=page, foreground=F7['teal_d'], padding=(4, 2))
    style.map('Link.TButton', background=[('active', page)], foreground=[('active', ink)])
    style.configure('TSeparator', background=F7['teal_l'])
    style.configure('TCombobox', fieldbackground=F7['cream'], background=F7['cream'], padding=4,
                    arrowcolor=F7['teal_d'], bordercolor=F7['teal_l'])
    style.map('TCombobox', fieldbackground=[('readonly', F7['cream'])], background=[('readonly', F7['cream'])],
              # 読み取り専用の欄は、選ばれている文字（フォーカス時の選択）が白地に白で見えなくなることがあった
              # （2026-10-02、起動直後の店舗名）。文字は常に濃い色、選択の背景は白で表示する。
              foreground=[('disabled', mute), ('readonly', ink)],
              selectforeground=[('readonly', ink)], selectbackground=[('readonly', F7['cream'])])
    style.configure('TEntry', fieldbackground=F7['cream'], bordercolor=F7['teal_l'])
    style.configure('Vertical.TScrollbar', background=F7['tab'], troughcolor=page, arrowcolor=F7['teal_d'],
                    bordercolor=page)


def scroll_page(notebook):
    """縦にスクロールできるタブ（外枠, 中身の枠）。中身が窓に収まるときはスクロールしない。"""
    page = ttk.Frame(notebook)
    canvas = tk.Canvas(page, highlightthickness=0, borderwidth=0,
                       background=ttk.Style().lookup('TFrame', 'background') or None)
    bar = ttk.Scrollbar(page, orient='vertical', command=canvas.yview)
    inner = ttk.Frame(canvas, padding=22)
    window = canvas.create_window((0, 0), window=inner, anchor='nw')
    canvas.configure(yscrollcommand=bar.set)
    canvas.pack(side='left', fill='both', expand=True)
    bar.pack(side='right', fill='y')
    inner.bind('<Configure>', lambda _e: canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))

    def scroll(event):
        if canvas.yview() != (0.0, 1.0):
            canvas.yview_scroll(-1 if event.delta > 0 else 1, 'units')
    # ホイールはこのタブの上にあるときだけ受け取る（記録欄など他の部分のスクロールを奪わない）。
    page.bind('<Enter>', lambda _e: canvas.bind_all('<MouseWheel>', scroll))
    page.bind('<Leave>', lambda _e: canvas.unbind_all('<MouseWheel>'))
    return page, inner


def tell_already_running():
    """2つ目のPCアプリを開こうとしたときの知らせ（2026-12-07 洗い出し#3）。"""
    root = tk.Tk()
    root.withdraw()
    try:
        messagebox.showinfo('database', 'PCアプリはすでに起動しています。\n'
                            'タスクバーにある開いているPCアプリを使ってください。この画面は開きません。', parent=root)
    finally:
        root.destroy()


def main():
    # 2つ目のPCアプリは開かない（2026-12-07 洗い出し#3）。12/7 に7:15と16:32のPCアプリが同時に動いていた。
    # 鍵が取れないのに起動を続けると、定期確認・日次学習の依頼・書き出し・取り込み窓の後処理が2つから重ねて出る。
    import process_lock
    try:
        first = process_lock.hold_app(DATA_DIR)
    except OSError as error:
        error_log.record(DATA_DIR, 'app.presence_lock', error)
        first = True  # 鍵のファイルを開けないときは、今までどおり起動する
    if not first:
        tell_already_running()
        return
    try:
        _main_window()
    finally:
        process_lock.release_app(DATA_DIR)  # 画面を作る途中で失敗したときも鍵を残さない（閉じたときは下でも手放す）


def _main_window():
    import process_lock
    # Collect old Tk interpreters on their owner thread before starting workers
    # (also relevant when an embedded caller opens and closes this UI repeatedly).
    import gc
    gc.collect()
    meruhen_backup_on_close = (DATA_DIR / 'database.sqlite3').is_file()
    root = tk.Tk()
    root.title('database')
    root.geometry('920x780')
    root.minsize(780, 620)
    apply_style(root)
    frame = ttk.Frame(root, padding=(28, 20, 28, 14))
    frame.pack(fill='both', expand=True)
    FlipTitle(frame, 'database').pack(anchor='w', pady=(0, 12))
    # 記録欄は先に下端へ確保しておく（後から詰め込むと、タブに押されて見えなくなるため）
    log_frame = ttk.Frame(frame)
    log_frame.pack(side='bottom', fill='x', pady=(10, 0))
    # 同期フォルダの知らせ（2026-11-03 利用者「ドライブレター変わってるのに気づかず取り込み終えてしまった」）。
    # 書き出せていない間は赤、別のドライブ文字へ切り替えたときは黄色。中身は下の refresh_sync_banner。
    sync_banner = tk.Frame(frame, padx=12, pady=8)
    sync_banner_text = tk.StringVar()
    tk.Label(sync_banner, textvariable=sync_banner_text, justify='left', anchor='w', wraplength=640,
             font=('Yu Gothic UI', 10, 'bold')).pack(side='left', fill='x', expand=True)
    sync_banner_button = ttk.Button(sync_banner)
    sync_banner_button.pack(side='right')
    # 日次学習の様子（2026-11-23 利用者「普通に取り込んだあと学習し候補を出してるかどうかを肉眼的にわかるようにしたい」）。
    # 1分ごとの確認（daily_tick）が書き換える。右端のボタンからいつでも手動で即時実行できる（2026-11-25）。
    daily_bar = tk.Frame(frame, background='#EEF2F5')
    daily_bar.pack(fill='x', pady=(0, 10))
    daily_status = tk.Label(daily_bar, text='日次学習：起動のすぐ後に確かめます。', anchor='w', justify='left',
                            wraplength=700, padx=12, pady=6, font=('Yu Gothic UI', 10), background='#EEF2F5')
    daily_status.pack(side='left', fill='x', expand=True)
    daily_run_button = ttk.Button(daily_bar, text='今すぐ日次学習')
    daily_run_button.pack(side='right', padx=(6, 8), pady=4)
    # 作業フォルダの main が進んだときの知らせ（2026-12-05、DATABASE_REVIEW_20261203.md の5）。
    # sync_banner より後ろに作る（既存試験が frame 内で最初の tk.Frame＋tk.Label を sync_banner として探すため）。
    version_banner = tk.Frame(frame, background='#FFF4DC', padx=12, pady=8)
    version_banner_text = tk.StringVar()
    tk.Label(version_banner, textvariable=version_banner_text, justify='left', anchor='w', wraplength=760,
             font=('Yu Gothic UI', 10, 'bold'), background='#FFF4DC', foreground='#1c1917').pack(
        side='left', fill='x', expand=True)
    notebook = ttk.Notebook(frame)
    notebook.pack(fill='both', expand=True)
    # 取り込みタブも縦にスクロールできるようにする（2026-11-28 利用者「機能加えたら見切れてる」。
    # 一括取り込みのボタンと窓ごとの状態の行が増え、下の段・説明が窓の外に隠れた）。
    home_page, tab_home = scroll_page(notebook)
    tab_results = ttk.Frame(notebook, padding=22)
    # 同期タブは縦にスクロールできるようにする。共有用ファイルの状況パネルが増え、窓の高さが足りないと
    # 下の「バックアップを読み込む」が窓の外に隠れて押せなかった（2026-10-25 利用者報告）。
    sync_page, tab_sync = scroll_page(notebook)
    # バラエティの🌈（確定が出た台の印、RAINBOW.md「バラエティのタブ」、2026-10-11）。
    tab_variety = ttk.Frame(notebook, padding=22)
    # 機種一覧（machine_list.py、2026-11-01 利用者「今バラエティを表示しているような作りで見たい」）。
    # 「結果を見る」（ブラウザで開くHTML）は「ブラウザでHTML開くことはないから端っこにおいておいて」で右端へ。
    tab_machines = ttk.Frame(notebook, padding=22)
    notebook.add(home_page, text='  取り込み  ')
    notebook.add(tab_machines, text='  機種一覧  ')
    notebook.add(tab_variety, text='  バラエティ🌈  ')
    notebook.add(sync_page, text='  バックアップ・同期  ')
    notebook.add(tab_results, text='  結果を見る  ')

    # 🌈：押したときは記録への保存だけ（速い）。閲覧・共有ページ用のファイルとバックアップの作り直し（5秒ほど）は、
    # まとめて1回（2026-10-12 利用者「一個押すたびに保存処理をしているようで数秒かかってしまう。…まとめてつけてから
    # 保存処理してほしい」）：バラエティ🌈の「閲覧・共有ページに反映」ボタン、バラエティ🌈のタブを離れるとき、
    # カレンダーを閉じるとき、PC版を閉じるとき。「過去の記録」の作り直し（10秒ほど）は🌈のときはしない。
    # 閉じる途中は「過去の記録」（PC内のページ、開くときに作り直す）を作らず、バックアップだけ待つ（2026-10-17）。
    output_worker = OutputWorker(lambda **options: refresh_outputs(
        DATA_DIR / 'database.sqlite3', DATA_DIR, ROOT / 'reports', cancelled=lambda: output_worker.closing, **options))
    output_poll = [None]
    closing = [False]

    def poll_outputs():
        output_poll[0] = None
        for result in output_worker.poll():
            if result.error:
                tell(f'記録はPCに保存済みですが、レポート・バックアップの更新に失敗しました：{result.error}\n')
            else:
                timings = '、'.join(f'{name} {seconds:.2f}秒' for name, seconds in result.value['timings'].items())
                tell(f'出力更新が完了しました（{timings}）。\n')
                for notice in result.value.get('notices', []):
                    tell(notice + '\n')
            for callback in result.callbacks:
                try:
                    callback(result)
                except Exception as error:
                    tell(f'出力後の画面更新に失敗しました：{error}\n')
        if closing[0] and output_worker.finished:
            root.destroy()
        elif output_worker.thread is not None and output_worker.thread.is_alive():
            output_poll[0] = root.after(50, poll_outputs)

    def schedule_outputs(*, reason, history=False, backup=False, pscube=False, done=None, full=False,
                         skip_unchanged=False):
        nonlocal meruhen_backup_on_close
        output_worker.request(history=history, backup=backup, pscube=pscube, done=done, full=full, reason=reason,
                              skip_unchanged=skip_unchanged)
        meruhen_backup_on_close |= backup
        if output_poll[0] is None:
            output_poll[0] = root.after(50, poll_outputs)

    rainbow_pending = [0]
    pending_text = tk.StringVar(value='反映済み')

    def show_pending():
        pending_text.set(f'閲覧・共有ページに反映（{rainbow_pending[0]}件）' if rainbow_pending[0] else '反映済み')

    def mark_rainbow():
        rainbow_pending[0] += 1
        show_pending()

    rainbow_inflight = [False]

    def flush_rainbow():
        if not rainbow_pending[0] or rainbow_inflight[0]:
            return
        count = rainbow_pending[0]
        rainbow_inflight[0] = True
        pending_text.set('反映中…')
        def complete(result):
            rainbow_inflight[0] = False
            if result.error:
                pending_text.set('反映に失敗（印はPCに保存済み）')
                return
            if result.value.get('notices'):
                pending_text.set('PC内に保存済み（同期フォルダ未設定）')
                return
            rainbow_pending[0] = max(0, rainbow_pending[0] - count)
            tell(f'🌈の付け外し{count}件を保存し、閲覧・共有ページ用のファイルと直近7日分のバックアップを更新しました。\n')
            if result.value['pending_marks']:
                tell('未取り込み日の印はPCとバックアップに保存しています。Webへの反映は数値の取り込み後です。\n')
            show_pending()
        schedule_outputs(reason='🌈', backup=True, done=complete)
    refresh_variety = None
    refresh_machine_list = None
    # タブを開いたときに読み直す（取り込みで新しい日・入れ替えが入っていれば一覧が変わる）。離れるときは🌈をまとめて反映。
    current_tab = [None]

    def open_variety(_event=None):
        nonlocal refresh_variety, refresh_machine_list
        selected = notebook.select()
        rainbow_tabs = (str(tab_variety), str(tab_machines))
        if current_tab[0] in rainbow_tabs and selected != current_tab[0]:
            flush_rainbow()
        current_tab[0] = selected
        if selected == str(tab_variety):
            pull_shared_rainbow_now()   # iPhoneで付けた🌈も入れてから読み直す
            if refresh_variety is None:
                refresh_variety = build_variety_tab(tab_variety, DATA_DIR / 'database.sqlite3', mark_rainbow,
                                                    on_flush=flush_rainbow, pending=pending_text, defer_load=True)
            refresh_variety()
        if selected == str(tab_machines):
            pull_shared_rainbow_now()
            if refresh_machine_list is None:
                refresh_machine_list = build_machine_list_tab(
                    tab_machines, DATA_DIR / 'database.sqlite3', mark_rainbow, on_flush=flush_rainbow,
                    pending=pending_text, defer_load=True, pscube=(DATA_DIR / 'pscube.sqlite3', PSCUBE_LABEL))
            refresh_machine_list()
    notebook.bind('<<NotebookTabChanged>>', open_variety, add='+')

    ttk.Label(tab_results, text='見たい台を選ぶ', style='H2.TLabel').pack(anchor='w')
    ttk.Label(tab_results, text='保存済みの店舗・日付・機種だけ選べます。', style='Sub.TLabel').pack(anchor='w', pady=(0, 10))
    ttk.Button(tab_results, text='長町南のイベント履歴', style='Link.TButton',
               command=lambda: open_event_history_page()).pack(anchor='w', pady=(0, 8))
    ttk.Button(tab_results, text='幸町のバラエティ履歴', style='Link.TButton',
               command=lambda: open_event_history_page('saiwaichou')).pack(anchor='w', pady=(0, 8))
    startup_notes = []
    identity = ttk.Frame(tab_results)
    identity.pack(fill='x')
    ttk.Label(identity, text='店舗').grid(row=0, column=0, sticky='w')
    settings = load_settings(DATA_DIR)
    store_name = tk.StringVar(value=PSCUBE_LABEL if settings.get('last_store') == PSCUBE_KEY else
                              STORE_NAMES.get(settings.get('last_store'), STORE_NAMES['nagamachiminami']))
    store_combo = ttk.Combobox(identity, textvariable=store_name, values=[*STORE_NAMES.values(), PSCUBE_LABEL],
                                state='readonly', width=28)
    store_combo.grid(row=1, column=0, sticky='w', padx=(0, 16))
    ttk.Label(identity, text='日付').grid(row=0, column=1, sticky='w')
    day = tk.StringVar(value=settings.get('last_day', ''))
    day_combo = ttk.Combobox(identity, textvariable=day, state='readonly', width=16)
    day_combo.grid(row=1, column=1, sticky='w', padx=(0, 16))
    ttk.Label(identity, text='イベント').grid(row=0, column=2, sticky='w')
    event_name = tk.StringVar(value='イベントなし')
    current_event_name = tk.StringVar(value='')
    event_box = ttk.Frame(identity)
    event_box.grid(row=1, column=2, sticky='w', padx=(0, 16))
    event_combo = ttk.Combobox(event_box, textvariable=event_name,
                               values=['イベントなし', *DATE_EVENT_OPTIONS, '自由記載…'],
                               state='readonly', width=20)
    event_combo.pack(side='left')
    # 先の日にも入れられるカレンダー（メルヘン2店舗、EVENT_CALENDAR.md）。
    ttk.Button(event_box, text='カレンダー', style='Link.TButton',
               command=lambda: open_events_calendar()).pack(side='left', padx=(4, 0))
    ttk.Label(identity, text='機種名').grid(row=0, column=3, sticky='w')
    machine = tk.StringVar(value=settings.get('last_machine', MACHINE_DEFAULT))
    machine_combo = ttk.Combobox(identity, textvariable=machine, state='readonly', width=34)
    machine_combo.grid(row=1, column=3, sticky='ew')
    identity.columnconfigure(3, weight=1)


    def current_location():
        if store_name.get() == PSCUBE_LABEL:
            return PSCUBE_KEY
        return next((key for key, label in STORE_NAMES.items() if label == store_name.get()), None)

    def pscube_store():
        return pscube_import.PscubeStore(DATA_DIR / 'pscube.sqlite3')

    def pscube_only(title):
        """P’s CUBEを選んでいるときは、メルヘン専用の操作を止める（P’s CUBEの記録は変えない）。"""
        if current_location() == PSCUBE_KEY:
            messagebox.showinfo(title, 'P-STATIONの記録は、この操作の対象外です。', parent=root)
            return True
        return False

    def open_pscube_viewer():
        import webbrowser
        webbrowser.open(PSCUBE_VIEWER_URL)
        logbox.insert('end', 'P-STATIONの閲覧ページを開きました（採点・翌日候補）。Googleドライブの自動読み込みが未設定なら、'
                             'ページの「Googleドライブの自動読み込みを設定」にApps ScriptのURLを入れてください。\n')
        logbox.see('end')

    def open_local_pscube(target, selected_machine=None):
        from pscube_report import build_report
        try:
            output = build_report(DATA_DIR / 'pscube.sqlite3', ROOT / 'reports', target, selected_machine)
            os.startfile(output)
        except (ValueError, OSError) as exc:
            messagebox.showinfo('P-STATIONの保存データを開けません', str(exc), parent=root)

    def external_pscube_selected():
        from pscube_report import has_external_day
        return has_external_day(DATA_DIR / 'pscube.sqlite3', day.get().strip())

    def refresh_days(*_args):
        location = current_location()
        if location == PSCUBE_KEY:
            store = pscube_store()
            try:
                days = store.days()
            finally:
                store.close()
            day_combo['values'] = days
            if day.get() not in days:
                day.set(days[0] if days else '')
            refresh_event()
            return
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            days = db.days_for(location) if location else []
        finally:
            db.close()
        day_combo['values'] = days
        if day.get() not in days:
            day.set(days[0] if days else '')
        refresh_event()

    def tell(text):
        # 起動直後はまだ記録欄が無いので、できてから出す。
        try:
            logbox.insert('end', text)
            logbox.see('end')
        except NameError:
            startup_notes.append(text)

    def pull_shared_events_now():
        """閲覧ページで入れたイベント（共有カレンダー、同期フォルダの共有ファイル）を取り込む。"""
        folder = resolve_sync_dir(DATA_DIR)
        if not folder:
            return
        location = current_location()
        # 選んでいる店に関係なく、メルヘンと P’s CUBE（P-STATION）の両方を取り込む（2026-12-17）。
        # 11/22 に P’s CUBE の取り込みをやめてから P’s CUBE の画面を開かなくなり、P-STATION の共有イベント
        # （11/30 以降）が pscube.sqlite3 に入っていなかった（前向き検証 D3・D4 などが PC の DB のイベントを読む）。
        changed = 0
        for name, pull, path, own in (
                ('メルヘン', pull_meruhen_events, ROOT / 'data' / 'database.sqlite3', location != PSCUBE_KEY),
                ('P-STATION', pull_pscube_events, DATA_DIR / 'pscube.sqlite3', location == PSCUBE_KEY)):
            if not own and not path.exists():
                continue  # 選んでいない店の DB がまだ無いときは作らない（取り込むのは今ある DB だけ）
            try:
                changed += pull(folder)
            except Exception as exc:  # 取り込めなくても画面は動かす（次の切り替えでまた試す）
                tell(f'共有カレンダーのイベント（{name}）を取り込めませんでした：{exc}\n')
        if changed:
            tell(f'共有カレンダーのイベントを{changed}件取り込みました。\n')
        if location != PSCUBE_KEY:
            pull_shared_rainbow_now()

    def pull_meruhen_events(folder):
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            return pull_shared_events(db, folder)
        finally:
            db.close()

    def pull_pscube_events(folder):
        store = pscube_store()
        try:
            return store.pull_shared_events(folder)
        finally:
            store.close()

    def pull_shared_rainbow_now():
        """iPhoneの閲覧ページで付け外しした🌈（同期フォルダの共有ファイル、RAINBOW.md）を取り込む。
        変わったら閲覧用ファイル・バックアップ・結果を作り直す（共有ページにも届くように）。"""
        folder = resolve_sync_dir(DATA_DIR)
        if not folder:
            return 0
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            changed = pull_shared_rainbow(db, folder)
            if changed:
                schedule_outputs(reason='共有の🌈を取り込み', backup=True, history=True)
        except Exception as exc:  # noqa: BLE001 - 取り込めなくても画面は動かす（次にまた試す）
            tell(f'iPhoneで付けた🌈を取り込めませんでした：{exc}\n')
            return 0
        finally:
            db.close()
        if changed:
            tell(f'iPhoneで付け外しした🌈を{changed}台取り込みました。\n')
        return changed

    def refresh_event(*_args):
        location, selected_day = current_location(), day.get()
        event_combo.configure(state='readonly')
        pull_shared_events_now()
        if location == PSCUBE_KEY:
            # P’s CUBEは自由記入だけ。一度付けた名前は選択肢に増えていく（2026-10-06）。
            store = pscube_store()
            try:
                current = store.date_event_for(selected_day) if selected_day else None
                names = store.date_event_names()
            finally:
                store.close()
            event_combo['values'] = ['イベントなし', *names, '自由記載…']
            event_name.set(current or 'イベントなし')
            current_event_name.set(current or '')
            return
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            events = db.date_events(location=location, day=selected_day)
        finally:
            db.close()
        current = events[0]['name'] if events else 'イベントなし'
        choices = ['イベントなし', *DATE_EVENT_OPTIONS, '自由記載…']
        if current not in choices:
            choices.append(current)
        event_combo['values'] = choices
        event_name.set(current)
        current_event_name.set('' if current == 'イベントなし' else current)

    def on_event_change(_event=None):
        location, selected_day = current_location(), day.get()
        if not location or not selected_day:
            return
        selected = event_name.get()
        if selected == '自由記載…':
            selected = simpledialog.askstring('イベント名', 'イベント名を入力してください（60文字以内）',
                                              initialvalue=current_event_name.get(), parent=root)
            if selected is None:
                refresh_event()
                return
            selected = selected.strip()
            if not selected or len(selected) > 60:
                messagebox.showwarning('イベント名', 'イベント名は1〜60文字で入力してください。', parent=root)
                refresh_event()
                return
        if location == PSCUBE_KEY:
            store = pscube_store()
            try:
                store.set_date_event(selected_day, None if selected == 'イベントなし' else selected)
                # 閲覧ページ（Googleドライブ経由）とバックアップにも反映する。
                schedule_outputs(reason='イベント名を変更', pscube=True)
            except ValueError as error:
                messagebox.showwarning('イベント名', str(error), parent=root)
            finally:
                store.close()
            refresh_event()
            return
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            db.set_date_event(location, selected_day, None if selected == 'イベントなし' else selected)
            schedule_outputs(reason='イベント名を変更', backup=True, history=True)
        finally:
            db.close()
        refresh_event()

    def open_events_calendar():
        def changed(db):
            schedule_outputs(reason='イベントカレンダーを編集', backup=True, history=True)
            root.after(0, refresh_event)

        def pscube_changed(store):
            # 閲覧ページ（Googleドライブ経由）とバックアップにも反映する（イベント欄と同じ）。
            schedule_outputs(reason='イベントカレンダーを編集', pscube=True)
            root.after(0, refresh_event)

        pull_shared_events_now()
        location = current_location()
        if location == PSCUBE_KEY:
            open_event_calendar(root, DATA_DIR / 'pscube.sqlite3',
                                events=PscubeEvents(DATA_DIR / 'pscube.sqlite3', pscube_changed, PSCUBE_LABEL),
                                on_open_record=open_from_calendar)
            return
        open_event_calendar(root, ROOT / 'data' / 'database.sqlite3',
                            location=location if location in STORE_NAMES else None, on_changed=changed,
                            on_open_record=open_from_calendar, on_rainbow=mark_rainbow, on_closed=flush_rainbow)

    def open_from_calendar(location, target_day, row):
        """カレンダーの日のまとめ（TOP10）の台から：結果を見るでその日・その機種を選び、結果を開く。"""
        store_name.set(PSCUBE_LABEL if location == PSCUBE_KEY else STORE_NAMES[location])
        refresh_days()
        if target_day in day_combo.cget('values'):
            day.set(target_day)
        refresh_event()
        refresh_machines()
        if row['machine'] in machine_combo.cget('values'):
            machine.set(row['machine'])
        remember_selection()
        notebook.select(tab_results)
        tell(f'カレンダーから {target_day}・{row["machine"]}（{row["rack"]}番台）を選びました。\n')
        open_result()

    def refresh_machines(*_args):
        location = current_location()
        target = day.get()
        if location == PSCUBE_KEY:
            store = pscube_store()
            try:
                machines = store.machines_for(target) if target else []
            finally:
                store.close()
            machine_combo['values'] = machines
            if machine.get() not in machines:
                machine.set(machines[0] if machines else '')
            return
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            machines = db.machines_for(location, target) if location and target else []
        finally:
            db.close()
        machine_combo['values'] = machines
        if machine.get() not in machines:
            machine.set(machines[0] if machines else '')

    def remember_selection(_event=None):
        save_settings(DATA_DIR, last_store=current_location(), last_day=day.get(),
                      last_machine=machine.get())

    def on_store_change(_event=None):
        refresh_days()
        refresh_machines()
        remember_selection()

    def on_day_change(_event=None):
        refresh_event()
        refresh_machines()
        remember_selection()

    store_combo.bind('<<ComboboxSelected>>', on_store_change)
    day_combo.bind('<<ComboboxSelected>>', on_day_change)
    event_combo.bind('<<ComboboxSelected>>', on_event_change)
    machine_combo.bind('<<ComboboxSelected>>', remember_selection)
    refresh_days()
    refresh_machines()

    ttk.Label(tab_home, text='ブラウザで取り込む', style='H2.TLabel').pack(anchor='w')
    ttk.Label(tab_home, text='ふだんの取り込みは、ここから始めます。', style='Sub.TLabel').pack(anchor='w', pady=(0, 10))
    # 取り込みのボタンは2列×2段（2026-11-07 利用者「縦に取り込みが四つならんで見切れちゃう項目あった」）。
    # 上の段はふだんの取り込み（メルヘン・P’s CUBE）、下の段は補う取り込み（サイトセブン・アナスロ）。
    imports = ttk.Frame(tab_home)
    imports.pack(anchor='w', fill='x')
    GradientButton(imports, text='メルヘンワールドを取り込む',
                   command=lambda: open_browser_import()).grid(row=0, column=0, sticky='w')
    ttk.Button(imports, text='P’s CUBE（スロット）を取り込む',
               command=lambda: open_pscube_import()).grid(row=0, column=1, sticky='ew', ipadx=22, ipady=9, padx=(14, 0))
    ttk.Button(imports, text='サイトセブンを開く（スマホ会員）',
               command=lambda: open_site777_browser()).grid(row=1, column=0, sticky='ew', ipadx=22, ipady=9, pady=(9, 0))
    ttk.Button(imports, text='アナスロから補う（P-STATION・幸町）',
               command=lambda: open_anaslo_converter()).grid(row=1, column=1, sticky='ew', ipadx=22, ipady=9,
                                                             padx=(14, 0), pady=(9, 0))
    # 台データオンライン（P-STATION 101200）をスマホとして開く取り込み（2026-12-22）。
    ttk.Button(imports, text='台データオンラインを開く（P-STATION・スマホ）',
               command=lambda: open_daidata_browser()).grid(row=2, column=0, columnspan=2, sticky='ew',
                                                            ipadx=22, ipady=9, pady=(9, 0))
    # メルヘン2店舗の一括取り込み（2026-11-28）。上の「メルヘンワールドを取り込む」は1窓ずつの操作用に残す。
    bulk_button = ttk.Button(imports, text='メルヘン2店舗を一括取り込み（長町南・幸町 × 上・下・10機種目からの6窓）',
                             command=lambda: open_meruhen_bulk())
    bulk_button.grid(row=3, column=0, columnspan=2, sticky='ew', ipadx=22, ipady=9, pady=(6, 0))
    # ベガスベガス名掛丁店の一括取り込み（2026-12-10 利用者「別ボタンで3窓」）。
    vegas_bulk_button = ttk.Button(imports, text='ベガス名掛丁を一括取り込み（上・下・10機種目からの3窓）',
                                   command=lambda: open_vegas_bulk())
    vegas_bulk_button.grid(row=4, column=0, columnspan=2, sticky='ew', ipadx=22, ipady=9, pady=(6, 0))
    bulk_rows = ttk.Frame(tab_home)
    bulk_rows.pack(anchor='w', fill='x', pady=(6, 0))
    # 幸町・名掛丁のSAOの抜け（sao_watch.py、2026-12-26）。抜けがある間だけ文が入る。
    sao_missing_var = tk.StringVar()
    sao_missing_label = ttk.Label(tab_home, textvariable=sao_missing_var, style='Sub.TLabel', foreground='#b42318')
    # よく使うボタン（まとめ・記録・取り消し・パチンコ）を取り込みのすぐ下に。窓が小さいときに見切れても困らない
    # 説明の文は一番下（2026-11-07、最小の窓の大きさでまとめ・パチンコの段が隠れていた）。
    ttk.Separator(tab_home).pack(fill='x', pady=(12, 10))
    quick = ttk.Frame(tab_home)
    quick.pack(anchor='w')
    ttk.Button(quick, text='この日のまとめ', command=lambda: open_summary()).pack(side='left')
    ttk.Button(quick, text='過去の記録を見る', command=lambda: open_history()).pack(side='left', padx=8)
    ttk.Button(quick, text='直前の保存を取り消す', command=lambda: undo_last()).pack(side='left')
    # パチンコの記録のボタンも同じ段に（2026-11-07、ホームの高さを詰めるため）。下の段は取り込む末尾だけ。
    ttk.Button(quick, text='パチンコの記録', command=lambda: open_pachinko()).pack(side='left', padx=(8, 0))
    # 4円パチンコ（PC版だけ、PACHINKO.md）：記録のページと、取り込む末尾（2026-10-12 利用者「取り込む末尾を毎月
    # 変えたいから取り込む末尾選択ボタンが欲しい」。月に合わせる＝10月→0、11月→1）。
    pachi = ttk.Frame(tab_home)
    pachi.pack(anchor='w', pady=(8, 0))
    ttk.Label(pachi, text='パチンコで取り込む末尾（スロットには関係なし）', style='Sub.TLabel').pack(side='left', padx=(0, 6))
    tail_choices = {'month': '月に合わせる（10月→0・11月→1）', **{str(d): f'末尾{d}' for d in range(10)}}
    tail_saved = str(load_settings(DATA_DIR).get('pachinko_tail', 'month'))
    tail_var = tk.StringVar(value=tail_choices.get(tail_saved, tail_choices['month']))
    tail_box = ttk.Combobox(pachi, textvariable=tail_var, values=list(tail_choices.values()), state='readonly', width=30)
    tail_box.pack(side='left')

    def choose_tail(_event=None):
        key = next(k for k, v in tail_choices.items() if v == tail_var.get())
        try:
            save_settings(DATA_DIR, pachinko_tail=key)
        except OSError as exc:
            messagebox.showerror('取り込む末尾を保存できません', str(exc), parent=root)
    tail_box.bind('<<ComboboxSelected>>', choose_tail)
    ttk.Label(tab_home, style='Sub.TLabel', justify='left', text=(
        'メルヘンワールドの取り込み\n'
        '① 機種一覧・機種別の表・個別台グラフで「この画面を取り込む」\n'
        '② 表は表、グラフはグラフとして保存され、次の必要な台へ移動\n'
        '③ 機種が終わると、機種一覧へ自動で移動')).pack(anchor='w', pady=(16, 0))

    sync_box = ttk.LabelFrame(tab_sync, text='同期フォルダ（Google Driveなど）', padding=14)
    sync_box.pack(fill='x', pady=(0, 14))
    sync_dir = tk.StringVar(value=settings.get('sync_dir') or '未設定')
    ttk.Label(sync_box, style='Sub.TLabel', wraplength=680, text=(
        '保存済みの記録から、共有用ファイルとバックアップをこのフォルダへ書き出します。'
        'メルヘンの取り込み画面で保存した分は、その画面を閉じたあとに自動で書き出します。'
        'Googleドライブへのアップロードは、Drive側の同期状況も確認してください。')).pack(anchor='w', pady=(0, 8))
    ttk.Label(sync_box, textvariable=sync_dir).pack(anchor='w')

    def reexport_shared():
        if closing[0]:
            return
        folder = resolve_sync_dir(DATA_DIR)
        if not folder or not Path(folder).is_dir():
            shared_status.refresh()
            messagebox.showinfo('書き出し先を確認してください',
                                '「同期フォルダを指定」で保存先を選んでください。'
                                'ドライブが見つからないときは、接続の復旧後にもう一度更新できます。', parent=root)
            return
        meruhen = (DATA_DIR / 'database.sqlite3').is_file()
        pscube = (DATA_DIR / 'pscube.sqlite3').is_file()
        if not meruhen and not pscube:
            messagebox.showinfo('保存済みの記録がありません', 'PC内に書き出せる記録ファイルがありません。', parent=root)
            return
        shared_status.set_busy(True)
        tell('共有用ファイルの更新を受け付けました。書き出し完了までお待ちください。\n')
        def completed(result):
            shared_status.set_busy(False)
            if not closing[0]:
                # 取り込み中の店は計算し直さない（2026-12-05 レビュー①。途中のデータで候補を作らない）。
                try:
                    from daily_learning_runtime import skip_as_sources
                    capturing = skip_as_sources(open_sources())  # イベント別候補は原本の単位で待つ（レビュー#3）
                except Exception:  # noqa: BLE001 - 判定できなければ両方を取り込み中として前回分を残す
                    capturing = ('meruhen', 'pscube')

                def _export_event_candidates():
                    try:
                        import event_candidates
                        event_candidates.run(DATA_DIR, sync=True, skip_sources=capturing)
                    except Exception as error:  # noqa: BLE001 - 共有更新の完了を止めない
                        error_log.note(DATA_DIR, 'event-candidates', f'{type(error).__name__}: {error}')
                threading.Thread(target=_export_event_candidates, name='event-candidates', daemon=True).start()
        try:
            schedule_outputs(reason='手動で共有用ファイルを更新', backup=meruhen, pscube=pscube, done=completed, full=True)
        except Exception:
            shared_status.set_busy(False)
            raise

    shared_status = BackupStatusPanel(sync_box, DATA_DIR,
                                     lambda: resolve_sync_dir(DATA_DIR), reexport_shared)
    shared_status.pack(fill='x', pady=(6, 0))

    banner_state = {'warned': set(), 'retried': set()}

    def refresh_sync_banner():
        """同期フォルダの知らせを出し直す（30秒おき）。書き出せていない間は赤い帯と、1回だけ知らせの窓。
        ドライブが戻った・別のドライブ文字で見つかったら（core.resolve_sync_dir）、止まっていた書き出しを1回やり直す。"""
        if closing[0]:
            return
        try:
            from backup_status import read_status
            failed = [s for s in (read_status(DATA_DIR, name) for name in ('meruhen', 'pscube'))
                      if s.get('state') == 'unavailable' and s.get('folder')]
            folder = resolve_sync_dir(DATA_DIR) if failed else None
            moved = load_settings(DATA_DIR).get('sync_moved')
            if moved:
                sync_dir.set(moved.get('new') or sync_dir.get())
            if failed and folder and Path(folder).is_dir():
                key = tuple(s.get('at') for s in failed)
                if key not in banner_state['retried']:
                    banner_state['retried'].add(key)
                    tell(f'同期フォルダ（{folder}）が見つかったので、止まっていた共有用ファイルの書き出しをやり直します。\n')
                    reexport_shared()
            if failed:
                when = max(str(s.get('at', ''))[:16].replace('T', ' ') for s in failed)
                sync_banner.configure(background='#FDE2E1')
                sync_banner_text.set(f'Googleドライブの同期フォルダ（{failed[0]["folder"]}）が見つからず、{when} の書き出しが'
                                     'ドライブへ届いていません。取り込んだ記録はPCに残っています。ドライブの接続を確かめて'
                                     '「共有用ファイルを更新」を押してください（ドライブが戻れば自動でもやり直します）。')
                sync_banner_button.configure(text='共有用ファイルを更新', command=reexport_shared)
                key = tuple(s.get('at') for s in failed)
                if key not in banner_state['warned']:
                    banner_state['warned'].add(key)
                    root.after(100, lambda: messagebox.showwarning(
                        '同期フォルダが見つかりません', sync_banner_text.get(), parent=root))
            elif moved:
                sync_banner.configure(background='#FFF4DC')
                sync_banner_text.set(f'同期フォルダが {moved.get("old")} に無かったので、目印の一致する {moved.get("new")} に'
                                     '切り替えて書き出しています（Googleドライブのドライブ文字が変わったため）。')

                def dismiss():
                    save_settings(DATA_DIR, sync_moved=None)
                    refresh_sync_banner()
                sync_banner_button.configure(text='わかった', command=dismiss)
            if failed or moved:
                for child in sync_banner.winfo_children():
                    if isinstance(child, tk.Label):
                        child.configure(background=sync_banner.cget('background'))
                if not sync_banner.winfo_ismapped():
                    sync_banner.pack(fill='x', pady=(0, 10), before=notebook)
            else:
                sync_banner.pack_forget()
        except Exception as error:   # 知らせの不具合で本体を止めない
            error_log.record(DATA_DIR, 'sync_banner', error)

    def sync_banner_loop():
        refresh_sync_banner()
        if not closing[0]:
            root.after(SYNC_BANNER_INTERVAL_MS, sync_banner_loop)
    root.after(3000, sync_banner_loop)
    sync_buttons = ttk.Frame(sync_box)
    sync_buttons.pack(fill='x', pady=(8, 0))

    backup_box = ttk.LabelFrame(tab_sync, text='範囲を指定して書き出す・読み込む', padding=14)
    backup_box.pack(fill='x', pady=(0, 14))
    ttk.Label(backup_box, style='Sub.TLabel', wraplength=680, text=(
        '店舗・日付を選ぶと、その範囲の全機種だけを書き出します（「すべて」なら全体）。'
        '読み込み時、数値が食い違う記録は自動で上書きせず、確認してから反映します。')).pack(anchor='w', pady=(0, 8))
    backup_buttons = ttk.Frame(backup_box)
    backup_buttons.pack(fill='x')
    backup_store = tk.StringVar(value=ALL_STORES_LABEL)
    backup_store_combo = ttk.Combobox(
        backup_buttons, textvariable=backup_store, state='readonly', width=16,
        values=[ALL_STORES_LABEL, *STORE_NAMES.values(), PSCUBE_LABEL])
    backup_day = tk.StringVar(value=ALL_DAYS_LABEL)
    backup_day_combo = ttk.Combobox(backup_buttons, textvariable=backup_day, state='readonly', width=16)

    def current_backup_location():
        chosen = backup_store.get()
        if chosen == PSCUBE_LABEL:
            return PSCUBE_KEY
        return next((key for key, label in STORE_NAMES.items() if label == chosen), None)

    def refresh_backup_days():
        location = current_backup_location()
        if location == PSCUBE_KEY:
            # P’s CUBEは全期間をまとめて書き出す（復元に使える形）。
            backup_day_combo['values'] = [ALL_DAYS_LABEL]
            backup_day.set(ALL_DAYS_LABEL)
            return
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            days = db.days_for(location)
        finally:
            db.close()
        backup_day_combo['values'] = [ALL_DAYS_LABEL, *days]
        if backup_day.get() not in backup_day_combo['values']:
            backup_day.set(ALL_DAYS_LABEL)

    backup_store_combo.bind('<<ComboboxSelected>>', lambda _e=None: refresh_backup_days())
    backup_day_combo.configure(postcommand=refresh_backup_days)
    refresh_backup_days()

    results_box = ttk.Frame(tab_results)
    results_box.pack(fill='x', pady=(18, 0))
    results_buttons = ttk.Frame(results_box)
    results_buttons.pack(fill='x')

    ttk.Label(log_frame, text='記録', style='H3.TLabel').pack(anchor='w')
    logbox = tk.Text(log_frame, wrap='word', height=6, font=('Yu Gothic UI', 10), relief='flat',
                     highlightthickness=2, highlightbackground=F7['line'], highlightcolor=F7['teal_l'],
                     background=F7['cream'], foreground=F7['ink'], padx=10, pady=8)
    logbox.pack(fill='x', pady=(4, 0))
    for note in startup_notes:
        logbox.insert('end', note)

    capture_tracker = forward_validation.CaptureWindowTracker()
    forward_gate = forward_validation.ForwardWindowGate()

    # 取り込み中の通信用の番号（ポート）の見張り（2026-12-06 利用者「AとBを入れて」、port_watch.py）。
    # 取り込み窓が開いている間と閉じてから5分、30秒ごとに手元の一覧を数えて data/logs/ports.log へ。サイトには触れない。
    import port_watch
    ports = port_watch.PortWatch(DATA_DIR)

    def port_tick():
        try:
            ports.tick(capture_tracker.has_open())
        except Exception as error:  # noqa: BLE001 - 見張りの失敗で画面を止めない
            error_log.record(DATA_DIR, 'ports.tick', error)
        # 番号が足りない記録が出たあとの1分は5秒ごと（2026-12-07 洗い出し#5、port_watch.next_delay_ms）
        root.after(ports.next_delay_ms(), port_tick)

    root.after(port_watch.INTERVAL_SECONDS * 1000, port_tick)

    def capture_open(source=None):
        """取り込み窓が開いているか（起動時確認は実プロセスの生存、終了判定は未処理窓の有無）。"""
        return capture_tracker.has_open(source) or (source in (None, 'meruhen') and bulk_capture_pending())

    def meruhen_held():
        """メルヘンの原本に、これから書き込み得る窓の店（2026-12-11 利用者の決定〔レビュー#3 案A〕）。

        書き込み先の店が分かる窓（一括の窓）だけなら、その店の集まりを返す（名掛丁の窓が23:30を過ぎて開いていても、
        長町南・幸町の予測は先に保存する）。単独の窓・起動予約・台帳が読めない・店の分からない窓があるときは
        {'meruhen'}（今までどおりメルヘンの原本の店を全部待つ）。"""
        if bulk_starting or capture_tracker.has_open('meruhen', include_bulk=False):
            return {'meruhen'}
        # 一括の窓は台帳で数える（親の画面に後処理待ちで残った窓では待たない。前からの決まり）
        try:
            live = bulk_launcher.registry.active_capture_stores()
        except (OSError, sqlite3.Error) as error:
            error_log.record(DATA_DIR, 'meruhen.bulk.pending', error)
            return {'meruhen'}
        from daily_learning_runtime import SOURCES
        if live is None or any(SOURCES.get(store) != 'meruhen' for store in live):
            return {'meruhen'}
        return set(live)

    def open_sources(*, exclude=None):
        """日次学習では、今後も保存し得る原本（または店）だけを待つ。メルヘンは、店の分かる窓ならその店だけ（meruhen_held）。
        表もグラフも残り0と確かめた店は、窓が開いていても待たない（2026-12-24 利用者の決定、capture_wait）。"""
        sources = []
        if exclude != 'meruhen':
            held = meruhen_held()
            if held:
                import capture_wait
                try:
                    held = capture_wait.still_held(DATA_DIR, held)
                except Exception as error:  # noqa: BLE001 - 確かめられなければ、今までどおり待つ
                    error_log.record(DATA_DIR, 'capture_wait.held', error)
            sources.extend(sorted(held))
        if exclude != 'pscube' and capture_open('pscube'):
            sources.append('pscube')
        return tuple(sources)

    def watch_capture_window(process, label, take_message, after_auto=None, take_stop=None, after_close=None,
                             poll_notice=None, bulk_window=None):
        """自動取り込みが全部終わると取り込み窓は自分で閉じる（2026-10-30、サイトへの接続を止めるため）。
        窓が開いている間に poll_notice が文を返せばログ欄へ出す（最小化中の待機知らせ等、2026-11-23）。
        窓のプロセスが終わったら、その結果をログ欄に出す。自動で閉じたとき（結果の文がある）は after_auto も呼ぶ。"""
        entry = capture_tracker.add(process, label, bulk=bulk_window is not None,
                                    source='meruhen' if bulk_window is not None else None,
                                    store=getattr(bulk_window, 'store', None))
        source = entry['source']

        def check():
            try:
                running = bulk_window.alive() if bulk_window is not None else process.poll() is None
            except OSError as error:
                error_log.record(DATA_DIR, 'capture.poll', error)
                root.after(2000, check)
                return
            if running:
                if poll_notice is not None:
                    try:
                        notice = poll_notice()
                    except Exception as error:  # noqa: BLE001 - 待機知らせの読取失敗で監視を止めない
                        error_log.record(DATA_DIR, 'capture.poll_notice', error)
                        notice = None
                    if notice:
                        logbox.insert('end', f'{label}：{notice}\n')
                        logbox.see('end')
                root.after(2000, check)
                return
            bulk_remaining = False
            if bulk_window is not None:
                if bulk_starting:
                    # 後続の窓がまだ台帳にない間に、先に閉じた窓を最終窓として処理しない。
                    root.after(2000, check)
                    return
                try:
                    finished = bulk_launcher.registry.finish(bulk_window.window_id)
                except (OSError, sqlite3.Error) as error:
                    error_log.record(DATA_DIR, 'meruhen.bulk.finish', error)
                    finished = None
                if finished is None:
                    root.after(2000, check)
                    return
                claimed, bulk_remaining = finished
                bulk_window.closed = True
                if not claimed:
                    capture_tracker.remove(entry)
                    return  # 別の親画面が終了後の処理を引き受けた
            # 2窓が同時に閉じたとき、まだ check() が走っていない別窓まで外して早合点しないよう、
            # 自分のエントリだけをここで取り除く（2026-11-23）。
            capture_tracker.remove(entry)
            if poll_notice is not None:
                try:
                    poll_notice()  # 閉じたあとに残った未読の待機知らせはログ欄へ出さず掃除する
                except Exception:  # noqa: BLE001 - the notice is only a convenience
                    pass
            try:
                message = take_message()
            except Exception:  # noqa: BLE001 - the notice is only a convenience
                message = None
            stop = None
            if not message and take_stop is not None:
                # 途中で止まって閉じたとき、最後に止まった時刻と理由を出す（2026-11-08、サイトセブン）。
                try:
                    stop = take_stop()
                except Exception:  # noqa: BLE001 - the notice is only a convenience
                    stop = None
            logbox.insert('end', f'{label}：{message}。取り込み画面を閉じ、サイトへの接続を止めました。\n' if message
                          else f'{label}の取り込み画面を閉じました。最後の停止：{stop}\n' if stop
                          else f'{label}の取り込み画面を閉じました。\n')
            logbox.see('end')
            if source == 'pscube' and not forward_validation.finished(label, message):
                forward_gate.cancel(remaining=capture_tracker.has_open('pscube'))
            if message and after_auto is not None:
                try:
                    after_auto(message)
                except Exception as error:  # noqa: BLE001 - 後処理の例外で日次学習の起動を止めない
                    error_log.record(DATA_DIR, 'capture.after_auto', error)
            if after_close is not None:
                after_close()
            # この原本DBの取り込み窓がすべて閉じ終えたら、別店舗の窓が開いていても終わった側の日次学習をすぐ動かす
            # （2026-11-23：サイトセブン2窓とメルヘンを並行した際、メルヘン終了までP-STATION側が待たされていた）。
            # 手で閉じたときも同様に動かし、途中のデータは ready が「取り込み待ち」にする。
            still_open = capture_tracker.has_open(source, include_bulk=source != 'meruhen')
            if source == 'meruhen':
                still_open = still_open or bulk_remaining or bulk_capture_pending()
            if not still_open:
                try:
                    if source == 'meruhen':
                        auto_variety_weeks()
                        remember_history_check(weeks=True)
                        if bulk_window is not None:
                            epoch, completed, _, _ = bulk_launcher.registry.backup_state()
                            if epoch != completed:
                                schedule_outputs(reason='一括取り込みの終わり', backup=True, full=True)
                    if source == 'pscube':
                        deferred = forward_gate.flush()
                        if deferred is not None:
                            save_forward_after(*deferred)
                except Exception as error:  # noqa: BLE001 - 終了後の出力に失敗しても日次学習を起動する
                    error_log.record(DATA_DIR, 'capture.after_close', error)
                start_daily(skip_sources=open_sources(exclude=source))
            # 23:30〜23:59 に残した翌朝の印は、0:00〜8:59 に窓が閉じた直後にも確かめる（2026-11-24。0:01 にメルヘン窓を
            # 閉じてすぐPCアプリを閉じると、5分おきの定期確認が来る前で取りこぼした）。時刻・印・実行中は start_pending が見る。
            if not capture_tracker.has_open('pscube'):
                check_pending_forward()

        root.after(2000, check)

    reported_variety_holds = set()
    auto_history_stamp = [None]

    def history_check_key(stamp, weeks):
        """定期確認が覚える印。本体DBの更新時刻だけでなく、日本時間の日付と週表を作ったかも含める（2026-12-02 レビュー指摘1：
        23:30〜23:59 に長町南の取り込みが終わると、その日は「今日」なので顔文字を入れず、更新時刻だけを覚えたため、
        0時を過ぎてもDBが書かれるまで動き直さず、その日の顔文字が入らなかった）。"""
        from event_history import jst_today
        return (stamp, jst_today(), weeks)

    def remember_history_check(weeks):
        try:
            auto_history_stamp[0] = history_check_key(db_changed_at(DATA_DIR / 'database.sqlite3'), weeks)
        except OSError:
            pass

    def auto_history_check():
        """取り込み窓を閉じたときの後処理（auto_variety_weeks）が動かなかったときの保険。1分ごとの定期確認から呼ぶ
        （起動直後の1回目を含む）。本体DBが前回から変わり、2分書かれていなければ動かす。
        2026-12-02：人間認証待ちで止まった長町南の窓が「開いている」扱いで残り、データはそろったのに後処理が動かず、
        12/1の顔文字が入らなかった（利用者「直す」）。週表の自動作成も顔文字の自動入力も、済んだものは変えない。
        メルヘンの取り込み窓が開いている間は、幸町の週表は作らない（取り込みの途中で作ると、残りを取り込んでも直らない。
        レビュー指摘2）。窓が閉じたときの後処理で作る。顔文字は機種ごとに台数がそろった分だけなので、開いていても入れる。"""
        from daily_learning_runtime import QUIET_SECONDS
        path = DATA_DIR / 'database.sqlite3'
        try:
            stamp = db_changed_at(path)  # WAL では保存がまず -wal に入る（2026-12-04）
        except OSError:
            return
        weeks = not capture_open('meruhen')
        if history_check_key(stamp, weeks) == auto_history_stamp[0] or time.time() - stamp < QUIET_SECONDS:
            return
        auto_variety_weeks(weeks=weeks)
        remember_history_check(weeks)  # 自分で書いた分では動き直さない

    def auto_variety_weeks(weeks=True):
        """メルヘンの取り込み窓がすべて閉じたら、幸町のバラエティの週表を自動で作る（2026-12-01 利用者「取り込んだら自動で
        作られるように」、event_history.auto_create_variety_weeks）。作ったらログ欄に出し、共有用ファイルを書き出し、
        開いている幸町の週表の窓を読み直す。確認が要る週は作らず、理由を1回だけ出す。失敗しても取り込みの後処理は止めない。"""
        created, held, faces = [], [], {}
        try:
            db = Store(DATA_DIR / 'database.sqlite3')
            try:
                if weeks:
                    created, held = auto_create_variety_weeks(db)
            finally:
                db.close()
        except Exception as error:  # noqa: BLE001 - 週表の自動作成の失敗で日次学習の起動を止めない
            error_log.record(DATA_DIR, 'variety_week.auto', error)
        # 長町南の週表の空欄へ、その日の差枚で顔文字を自動で入れる（2026-12-01 利用者「今後自動で入るようにして」）。
        try:
            db = Store(DATA_DIR / 'database.sqlite3')
            try:
                faces = auto_insert_faces(db)
            finally:
                db.close()
        except Exception as error:  # noqa: BLE001 - 顔文字の自動挿入の失敗で日次学習の起動を止めない
            error_log.record(DATA_DIR, 'event_faces.auto', error)
        if faces:
            tell('長町南の週表に顔文字を自動で入れました：' + '、'.join(f'{d[5:].replace("-", "/")} {n}件' for d, n in sorted(faces.items()))
                 + '（空欄だけ。手で入れたマスは変えていません）' + chr(10))
        for start, lineup, count in created:
            tell(f'幸町のバラエティの週表（{start}の週、分類日{lineup}・{count}機種）を自動で作りました。\n')
        for start, reason in held:
            # 同じ週でも理由が変われば出し直す（レビュー指摘2：「8割未満」のあと「3台以上」に変わっても黙っていた）
            if (start, reason) not in reported_variety_holds:
                reported_variety_holds.add((start, reason))
                tell(f'幸町のバラエティの週表（{start}の週）は自動で作りませんでした：{reason}。'
                     '確かめてから「幸町のバラエティ履歴」の「バラエティの週表を作成」で作ってください。\n')
        if created or faces:
            schedule_outputs(reason='顔文字・週表を自動更新', backup=True)
            changed = ({'saiwaichou'} if created else set()) | ({'nagamachiminami'} if faces else set())
            for child in root.winfo_children():
                if getattr(child, 'history_store', None) in changed and hasattr(child, 'reload_history'):
                    try:
                        child.reload_history()
                    except Exception as error:  # noqa: BLE001 - 窓を開き直せば出る
                        error_log.record(DATA_DIR, 'variety_week.reload', error)

    def poll_forward_results(results):
        def poll():
            if not results:
                root.after(2000, poll)
                return
            logbox.insert('end', f'{results[0]}。\n')
            logbox.see('end')

        root.after(2000, poll)

    def check_pending_forward():
        """23:30〜23:59に取り込み窓が自分で閉じて完了した印があれば、0〜9時に前向き検証を1回だけ裏で保存する。
        5分おきの定期確認のほか、0〜9時に取り込み窓が閉じた後・PCアプリの起動時・閉じるときにも呼ぶ（2026-11-24）。
        裏で始めたら True。"""
        results = []
        try:
            why = forward_validation.start_pending(DATA_DIR, results.append)
        except Exception as error:  # noqa: BLE001 - 研究用の記録の失敗で画面を止めない
            error_log.record(DATA_DIR, 'forward.auto', error)
            return False
        if why is None:
            logbox.insert('end', '前向き検証（P-STATION）の保存を裏で始めました。\n')
            logbox.see('end')
            poll_forward_results(results)
            return True
        return False

    def save_forward_after(label, message):
        """取り込みが最後まで終わって窓が自分で閉じたら、P-STATIONの前向き検証（研究用の記録）を裏で保存する
        （2026-11-09 利用者「取り込み完了して取得ブラウザが閉じられたときのみ自動実行」、forward_validation.py）。
        ほかのP-STATION取り込み窓（サイトセブン・P’s CUBE）が開いている間は動かさず、最後の窓が閉じたときに判定する
        （別店舗のメルヘン窓の終了は待たない）。
        日本時間0〜9時だけ（23:30〜23:59に完了したときは印を残し、0時以降の定期確認で1回保存する）。
        結果はログ欄に1行出す。失敗しても取り込みには影響しない。"""
        if capture_open('pscube'):
            if forward_validation.finished(label, message):
                forward_gate.defer(label, message)
                logbox.insert('end', '前向き検証（P-STATION）：ほかのP-STATION取り込み窓が開いているため、最後の窓が閉じたあとに判定します。\n')
                logbox.see('end')
            return
        # 同じバッチの窓が×閉じ・途中停止で終わっていても、対象営業日を含む完了の知らせがあればそれで判定する
        # （2026-11-24、サイトセブン2窓の合流で片方を×で閉じたとき。ForwardWindowGate）。
        aborted = forward_gate.is_aborted()
        label, message = forward_gate.take(label, message)
        if aborted and not message:
            logbox.insert('end', '前向き検証（P-STATION）：同時に開いていた別の取り込み窓が途中で閉じ、対象日の取り込み完了の知らせが無かったため、自動保存は行いませんでした。必要なら0時を過ぎてから毎朝実行.cmdを押してください。\n')
            logbox.see('end')
            return
        results = []
        try:
            why = forward_validation.start(label, message, DATA_DIR, results.append)
        except Exception as error:  # noqa: BLE001 - 研究用の記録の失敗で画面を止めない
            error_log.record(DATA_DIR, 'forward.auto', error)
            return
        if why:
            if forward_validation.finished(label, message) and not why.startswith('前向き検証のファイル'):
                if why.startswith('0時〜9時の間に自動で保存します'):
                    logbox.insert('end', f'前向き検証（P-STATION）：{why}。\n')
                else:
                    logbox.insert('end', f'前向き検証（P-STATION）：{why}。必要なら0時を過ぎてから毎朝実行.cmdを押してください。\n')
                logbox.see('end')
            return
        logbox.insert('end', '前向き検証（P-STATION）の保存を裏で始めました。\n')
        logbox.see('end')
        poll_forward_results(results)

    def after_pscube(message, since):
        save_forward_after('P’s CUBE', message)
        check_after_pscube(message, since)

    def check_after_pscube(message, since):
        """P’s CUBEの自動取り込みが終わって窓が自分で閉じたら、結果を確かめてログ欄と記録に残す。
        2026-11-22 利用者「自動スリープは取り消そう」：11/6に入れた「5分後にPCをスリープ」はやめた。窓が閉じると
        日次学習・前向き検証が裏で動き始めるので、その途中で眠ると前向き検証の9:00の締切を逃すため（日次学習の8:00締切は
        2026-11-25に撤廃）。"""
        try:
            problems = pscube_import.capture_problems(DATA_DIR, message, since)
        except Exception as error:  # noqa: BLE001 - 確認に失敗しても結果の行は出す
            problems = [f'確認できませんでした：{error}']
        result = '問題なし' if not problems else '気になる点 ' + ' / '.join(problems)
        error_log.note(DATA_DIR, 'pscube.after_check', result)
        logbox.insert('end', f'P’s CUBE 取り込み後の確認：{result}\n')
        logbox.see('end')

    def open_browser_import():
        # 窓ごとの知らせのファイルに分ける窓ID（2026-11-24、メルヘンも2窓運用が当たり前になったため。サイトセブンと同じ形）
        import uuid
        window_id = uuid.uuid4().hex[:12]
        try:
            command = meruhen_browser_command(window_id)
            if current_location() == 'vegasnakakecho':
                command = [*command, '--store', 'vegasnakakecho']
            since = datetime.now().astimezone().isoformat(timespec='seconds')
            process = subprocess.Popen(
                command,
                cwd=str(ROOT))
            logbox.insert(
                'end',
                'ブラウザ取り込みを別ウィンドウで開始しました。'
                '保存後は「過去の記録を見る」で確認できます。\n')
            logbox.see('end')
        except OSError as exc:
            messagebox.showerror('起動できません', f'ブラウザ取り込みを開始できません：{exc}', parent=root)
            return

        def meruhen_message():
            import browser_import
            return browser_import.take_finished_message(DATA_DIR, window_id)

        def meruhen_forward_note():
            # メルヘンの前向き検証（店舗別の候補比較）の記録の様子を1行出す。自動で閉じても×で閉じても出す（2026-11-16 利用者
            # 「ちょっときになるからメルヘンも出すようにして」）。研究用の確認なので、失敗しても取り込みの画面は止めない。
            try:
                note = forward_validation.meruhen_note(DATA_DIR, since)
            except Exception as error:  # noqa: BLE001 - the notice is only a convenience
                error_log.record(DATA_DIR, 'forward.meruhen_note', error)
                return
            if note:
                logbox.insert('end', note + '\n')
                logbox.see('end')

        watch_capture_window(process, 'メルヘン', meruhen_message, after_close=meruhen_forward_note)

    # メルヘン2店舗・ベガス名掛丁の一括取り込み（2026-11-28 利用者、2026-12-10 ベガス3窓を追加）。
    # 窓（1店舗3窓）の起動・二重起動の防止は meruhen_bulk.BulkLauncher、
    # 窓の中の段取り（機種一覧→上から／下から取り込む、人間認証での待機と再開）は browser_import.BulkStart。
    # 窓ごとの終了監視は個別の取り込みと共通。バックアップは全保存の終了後に最後の子が一度だけ行う。
    import meruhen_bulk
    from browser_import import BULK_ORDER, VEGAS_BULK_ORDER
    bulk_launcher = meruhen_bulk.BulkLauncher(
        DATA_DIR, lambda window_id: meruhen_browser_command(window_id),
        lambda command: subprocess.Popen(command, cwd=str(ROOT)))
    bulk_shown = {}
    bulk_labels = []  # 表示順に保持し、状態が変わった行だけを書き換える
    bulk_timer = [None]  # 状態表示の更新の予約（1つだけ）
    bulk_auth_hold = meruhen_bulk.AuthHold()  # 残った窓がすべて人間認証待ちのまま5分たったか（2026-12-03 指摘1）
    bulk_starting = False
    bulk_launch_timer = [None]
    bulk_slots = [None]

    def bulk_capture_pending():
        if bulk_starting:
            return True
        try:
            return bulk_launcher.registry.has_pending()
        except (OSError, sqlite3.Error) as error:
            error_log.record(DATA_DIR, 'meruhen.bulk.pending', error)
            return True  # 台帳を読めない間は終了済みとみなさない

    def watch_bulk_window(window):
        def take():
            import browser_import
            window.finished = browser_import.take_finished_message(DATA_DIR, window.window_id)
            return window.finished
        title = window.label if window.store == 'vegasnakakecho' else f'メルヘン（{window.label}）'
        watch_capture_window(window.process, title, take, bulk_window=window)

    def open_meruhen_bulk():
        nonlocal bulk_starting
        if bulk_starting or daily_closing[0]:
            return
        bulk_starting = True
        bulk_button.state(['disabled'])
        bulk_slots[0] = bulk_launcher.launch_slots()
        slots = enumerate(bulk_slots[0], 1)

        def open_next():
            nonlocal bulk_starting
            bulk_launch_timer[0] = None
            scheduled = False
            try:
                if daily_closing[0]:
                    tell('本体を閉じるため、一括取り込みの残りの起動を中止しました。\n')
                    return
                for number, (window, label, error) in slots:
                    if window is not None:
                        watch_bulk_window(window)
                        tell(f'メルヘン（{label}）の取り込み窓を開きました（{window.day}）。\n')
                        refresh_bulk_rows()
                    elif error is not None:
                        tell(f'{label}の窓を開けませんでした：{error}\n')
                        refresh_bulk_rows()
                        continue  # 起動できなかった枠の後には待ち時間を足さない
                    else:
                        tell(f'同じ店・日・向きの窓が起動済みのため省略しました：{label}\n')
                        continue
                    if number < len(BULK_ORDER):
                        bulk_launch_timer[0] = root.after(meruhen_bulk.LAUNCH_INTERVAL_MS, open_next)
                        scheduled = True
                        return
            except meruhen_bulk.LeftoverWindows as exc:
                # 前の晩の窓が残ったまま次の晩に押すと、残りの5窓が前の晩の日で開いていた（2026-12-03 指摘2）。
                tell(f'{exc}\n')
            except (OSError, sqlite3.Error) as exc:
                tell(f'一括取り込みの起動を続けられませんでした：{exc}\n')
            finally:
                if not scheduled:
                    if bulk_slots[0] is not None:
                        bulk_slots[0].close()
                        bulk_slots[0] = None
                    bulk_starting = False
                    if not daily_closing[0]:
                        bulk_button.state(['!disabled'])

        open_next()

    def open_vegas_bulk():
        nonlocal bulk_starting
        if bulk_starting or daily_closing[0]:
            return
        bulk_starting = True
        bulk_button.state(['disabled'])
        vegas_bulk_button.state(['disabled'])
        bulk_slots[0] = bulk_launcher.launch_slots(VEGAS_BULK_ORDER)
        slots = enumerate(bulk_slots[0], 1)

        def open_next():
            nonlocal bulk_starting
            bulk_launch_timer[0] = None
            scheduled = False
            try:
                if daily_closing[0]:
                    tell('本体を閉じるため、一括取り込みの残りの起動を中止しました。\n')
                    return
                for number, (window, label, error) in slots:
                    if window is not None:
                        watch_bulk_window(window)
                        tell(f'{label}の取り込み窓を開きました（{window.day}）。\n')
                        refresh_bulk_rows()
                    elif error is not None:
                        tell(f'{label}の窓を開けませんでした：{error}\n')
                        refresh_bulk_rows()
                        continue  # 起動できなかった枠の後には待ち時間を足さない
                    else:
                        tell(f'同じ店・日・向きの窓が起動済みのため省略しました：{label}\n')
                        continue
                    if number < len(VEGAS_BULK_ORDER):
                        bulk_launch_timer[0] = root.after(meruhen_bulk.LAUNCH_INTERVAL_MS, open_next)
                        scheduled = True
                        return
            except meruhen_bulk.LeftoverWindows as exc:
                tell(f'{exc}\n')
            except (OSError, sqlite3.Error) as exc:
                tell(f'一括取り込みの起動を続けられませんでした：{exc}\n')
            finally:
                if not scheduled:
                    if bulk_slots[0] is not None:
                        bulk_slots[0].close()
                        bulk_slots[0] = None
                    bulk_starting = False
                    if not daily_closing[0]:
                        bulk_button.state(['!disabled'])
                        vegas_bulk_button.state(['!disabled'])

        open_next()

    def refresh_bulk_rows():
        if bulk_timer[0] is not None:
            root.after_cancel(bulk_timer[0])
            bulk_timer[0] = None
        active = False
        try:
            for window in bulk_launcher.recover():
                watch_bulk_window(window)
        except (OSError, sqlite3.Error) as error:
            error_log.record(DATA_DIR, 'meruhen.bulk.recover', error)
            active = True
        rows = list(bulk_launcher.rows())
        while len(bulk_labels) > len(rows):
            bulk_labels.pop().destroy()
        waiting = []  # 開いている窓の (窓ID, 名前, 状態)
        halted = False
        for index, window in enumerate(rows):
            active = active or not window.closed
            try:
                state, line = window.text(DATA_DIR)
            except OSError as error:
                error_log.record(DATA_DIR, 'meruhen.bulk.status', error)
                state, line = 'preparing', f'{window.label}　窓の状態を確認できません'
            if sum(other.label == window.label for other in rows) > 1:
                line = f'{line}［{window.day}］'
            color = {'auth': '#b54708', 'stopped': '#b42318', 'done': '#087d59'}.get(state)
            if index == len(bulk_labels):
                label = ttk.Label(bulk_rows, style='Sub.TLabel')
                label.pack(anchor='w')
                bulk_labels.append(label)
            label = bulk_labels[index]
            if label.cget('text') != line:
                label.configure(text=line, foreground=color or '')
            previous = bulk_shown.get(window.window_id)
            if previous != state and state in ('auth', 'done', 'stopped'):
                logbox.insert('end', line + '\n')
                logbox.see('end')
                if state == 'stopped' and meruhen_bulk.bi.UNEXPECTED_EXIT in line:
                    # 窓が自分で閉じた印を書かずに消えた（2026-12-06）。詳しい流れは data/logs/meruhen-browser.log。
                    error_log.note(DATA_DIR, 'meruhen.bulk.exit', f'{line}（窓 {window.window_id}）')
            bulk_shown[window.window_id] = state
            if not window.closed:
                try:
                    entered = window.auth_entered(DATA_DIR) if state in ('auth', 'stopped') else None
                except OSError:
                    entered = None
                # 自動の再開をやめて止まった窓も、人を待っているので同じに扱う（2026-12-27。朝まで書き出しを待たせない）。
                halted = halted or (state == 'stopped' and entered is not None)
                waiting.append((window.window_id, window.label, state if entered is None else 'auth', entered))
        # 残った窓がすべて人間認証待ちのまま5分たったら、1回だけ知らせて、保存済みの分を先に書き出す（2026-12-03 指摘1。
        # 11/29〜12/2 の4晩とも、認証待ちの窓が1つ残っただけで Google への書き出し・週表・日次学習がすべて待っていた）。
        # 一括の台帳の epoch・completed は変えないので、残った窓があとで閉じたときも、その窓の分は今までどおり書き出す。
        # 週表は、残った窓がまだ保存し得るので、今までどおり窓が閉じるまで待つ。日次学習は、残り0と確かめた店だけ待たない（2026-12-24）。
        # 前回の書き出しのあとに保存が無ければ（全窓が初めから認証待ち など）、同じ中身を書き直さない。
        stuck = bulk_auth_hold.check(waiting)
        if stuck and not daily_closing[0]:
            names, how = '、'.join(stuck), '人間認証待ちか停止の' if halted else '人間認証待ちの'
            if meruhen_bulk.has_unexported_saves(DATA_DIR, DATA_DIR / 'database.sqlite3'):
                logbox.insert('end', f'{names}が{how}まま5分たちました。保存済みの分を先にバックアップ・'
                              'Googleへ書き出します。週表と、取り込みの残っている店の日次学習は、この窓が閉じるまで待ちます。窓で確認を済ませるか、'
                              '窓を閉じてください。\n')
                schedule_outputs(reason='人間認証待ち', backup=True)
            else:
                logbox.insert('end', f'{names}が{how}まま5分たちました。前回の書き出しのあとに保存した分は'
                              '無いため、書き出しはしません。週表と、取り込みの残っている店の日次学習は、この窓が閉じるまで待ちます。窓で確認を'
                              '済ませるか、窓を閉じてください。\n')
            logbox.see('end')
        if active:
            bulk_timer[0] = root.after(1000, refresh_bulk_rows)

    def open_sao_window(store):
        import uuid
        import meruhen_sao
        window_id = uuid.uuid4().hex[:12]
        process = subprocess.Popen([*meruhen_browser_command(window_id), '--store', store, '--sao'], cwd=str(ROOT))

        def take():
            import browser_import
            return browser_import.take_finished_message(DATA_DIR, window_id)
        watch_capture_window(process, f'{meruhen_sao.FOLLOW_STORES[store]}のSAO', take)

    import sao_watch
    sao_watcher = sao_watch.Watch(DATA_DIR, open_sao_window)

    def open_reread_window(store, day):
        import uuid
        window_id = uuid.uuid4().hex[:12]
        process = subprocess.Popen([*meruhen_browser_command(window_id), '--store', store, '--day', day,
                                    '--direction', 'top', '--reread'], cwd=str(ROOT))

        def take():
            import browser_import
            return browser_import.take_finished_message(DATA_DIR, window_id)
        watch_capture_window(process, f'{table_reread.STORES[store]}の表の読み直し', take)

    import table_reread
    reread_watcher = table_reread.Watch(DATA_DIR, open_reread_window)

    def sao_tick():
        if daily_closing[0]:
            return
        try:
            notes, left = sao_watcher.tick(capture_open('meruhen'))
            for note in notes:
                logbox.insert('end', note + '\n')
                logbox.see('end')
            if sao_missing_var.get() != left:
                sao_missing_var.set(left)
                if left:
                    sao_missing_label.pack(anchor='w', after=bulk_rows)
                else:
                    sao_missing_label.pack_forget()
        except Exception as error:  # noqa: BLE001 - 見張りの失敗で画面を止めない
            error_log.record(DATA_DIR, 'sao.watch', error)
        # グラフの無い店の表は、3時を過ぎてから1回読み直す（table_reread.py）。上でSAOの窓を開いたら、閉じるまで待つ。
        try:
            for note in reread_watcher.tick(capture_open('meruhen')):
                logbox.insert('end', note + '\n')
                logbox.see('end')
        except Exception as error:  # noqa: BLE001 - 見張りの失敗で画面を止めない
            error_log.record(DATA_DIR, 'table_reread.watch', error)
        root.after(60_000, sao_tick)

    anaslo_process = [None]

    def open_anaslo_converter():
        running = anaslo_process[0]
        if running is not None and running.poll() is None:
            messagebox.showinfo('開いています', 'アナスロの取り込みの画面は開いています。タスクバーから選んでください。', parent=root)
            return
        try:
            command, folder = anaslo_converter_command()
            anaslo_process[0] = subprocess.Popen(command, cwd=str(folder))
        except OSError as exc:
            messagebox.showerror('起動できません', f'アナスロの取り込みを開けません：{exc}', parent=root)
            return
        logbox.insert('end', 'アナスロの取り込み画面を開きました。P-STATIONは同期フォルダに保存すると、'
                      'この画面が数分以内に自動で読み込みます（幸町は保存後に「バックアップを読み込む」）。\n')
        logbox.see('end')

    site777_process = []

    def open_site777_browser():
        # 何つ目の窓でも確かめずに開く（2026-12-03 利用者「いちいち二つ目の許可いらないや」「三つ目からもいらない」。
        # レビュー指摘11-2）。1つの窓は3〜5秒に1ページなので、窓の数だけサイトへのアクセスが増える。
        # 済んだ機種は機種一覧に戻ったときに飛ばす。
        site777_process[:] = [p for p in site777_process if p.poll() is None]
        import uuid
        window_id = uuid.uuid4().hex[:12]
        try:
            command, folder = site777_browser_command(window_id)
            process = subprocess.Popen(command, cwd=str(folder))
        except OSError as exc:
            messagebox.showerror('起動できません', f'サイトセブンを開けません：{exc}', parent=root)
            return
        site777_process.append(process)
        # 自動取り込みが最後まで終わると窓は自分で閉じる（2026-11-07）。閉じたら結果をログ欄に出す（P’s CUBEと同じ）。
        import site777_browser
        # バックアップ・閲覧用ファイルは窓を閉じたあとに1回だけ書く（2026-11-21）。失敗したときだけログ欄に出す。
        def site777_backup_note():
            try:
                note = site777_browser.take_backup_message(DATA_DIR, window_id)
            except Exception as error:  # noqa: BLE001 - バックアップ通知の読取失敗で日次学習の起動を止めない
                error_log.record(DATA_DIR, 'site777.backup_note', error)
                return
            if note:
                logbox.insert('end', f'サイトセブン：{note}。\n')
                logbox.see('end')
                return
            # 窓が複数のときは最後に閉じる窓だけが書く（2026-12-03 指摘3）。書くはずの窓が書かずに終わった（強制終了など）とき、
            # 書き出しの印が残り、取り込み中の窓も無ければ、ここで1回書く。
            try:
                import site777_session
                left = site777_session.backup_left_due(DATA_DIR)
                serial = site777_session.current_save_serial(DATA_DIR) if left else None
            except Exception as error:  # noqa: BLE001 - 確かめられなくても日次学習の起動は止めない
                error_log.record(DATA_DIR, 'site777.backup_left', error)
                return
            if left:
                def written(result):
                    # 窓と同じく、同期先まで書けたときだけ印を消し、ここまでの保存を書き出し済みにする
                    # （失敗・同期フォルダ未設定なら印を残し、次に閉じた窓がまた書く）。
                    if not result.error and not any('未設定' in n for n in result.value.get('notices', [])):
                        site777_session.finish_backup(DATA_DIR, serial)
                logbox.insert('end', 'サイトセブン：まだ書き出していない保存があり、取り込み中の窓も無いため、'
                              'PC本体でバックアップ・閲覧用ファイルを書き出します。\n')
                logbox.see('end')
                schedule_outputs(reason='サイトセブンの窓を閉じたあと', pscube=True, done=written)
        watch_capture_window(process, 'サイトセブン', lambda: site777_browser.take_finished_message(DATA_DIR, window_id),
                             after_auto=lambda message: save_forward_after('サイトセブン', message),
                             take_stop=lambda: site777_browser.take_stop_message(DATA_DIR, window_id),
                             after_close=site777_backup_note,
                             poll_notice=lambda: site777_browser.take_wait_message(DATA_DIR, window_id))
        logbox.insert('end', 'サイトセブンをスマホとして、クレジットカード会員のログイン画面から開きました。'
                      'ログインしたら、P-STATIONの20スロを表示し、取り込みカードの日付（から・まで）を確認して開始してください。\n')
        logbox.see('end')

    daidata_process = []

    def open_daidata_browser():
        daidata_process[:] = [p for p in daidata_process if p.poll() is None]
        import uuid
        window_id = uuid.uuid4().hex[:12]
        try:
            command, folder = daidata_browser_command(window_id)
            process = subprocess.Popen(command, cwd=str(folder))
        except OSError as exc:
            messagebox.showerror('起動できません', f'台データオンラインを開けません：{exc}', parent=root)
            return
        daidata_process.append(process)
        import daidata_browser

        def daidata_backup_note():
            try:
                note = daidata_browser.take_backup_message(DATA_DIR, window_id)
            except Exception as error:  # noqa: BLE001
                error_log.record(DATA_DIR, 'daidata.backup_note', error)
                return
            if note:
                logbox.insert('end', f'台データオンライン：{note}。\n')
                logbox.see('end')
                return
            try:
                import daidata_session
                left = daidata_session.backup_left_due(DATA_DIR)
                serial = daidata_session.current_save_serial(DATA_DIR) if left else None
            except Exception as error:  # noqa: BLE001
                error_log.record(DATA_DIR, 'daidata.backup_left', error)
                return
            if left:
                def written(result):
                    if not result.error and not any('未設定' in n for n in result.value.get('notices', [])):
                        daidata_session.finish_backup(DATA_DIR, serial)
                logbox.insert('end', '台データオンライン：まだ書き出していない保存があり、取り込み中の窓も無いため、'
                              'PC本体でバックアップ・閲覧用ファイルを書き出します。\n')
                logbox.see('end')
                schedule_outputs(reason='台データオンラインの窓を閉じたあと', pscube=True, done=written)

        watch_capture_window(process, '台データオンライン', lambda: daidata_browser.take_finished_message(DATA_DIR, window_id),
                             after_auto=lambda message: save_forward_after('台データオンライン', message),
                             take_stop=lambda: daidata_browser.take_stop_message(DATA_DIR, window_id),
                             after_close=daidata_backup_note,
                             poll_notice=lambda: daidata_browser.take_wait_message(DATA_DIR, window_id))
        logbox.insert('end', '台データオンライン（P-STATION 20スロ）をスマホとして開きました。'
                      '利用規約の確認画面が出たら内容を確認して同意し、取り込みカードの日付（から・まで）を確認して開始してください。\n')
        logbox.see('end')

    def open_pscube_import():
        try:
            if getattr(sys, 'frozen', False):
                executable_dir = Path(sys.executable).resolve().parent
                candidates = (
                    executable_dir / 'database-pscube.exe',
                    executable_dir.parent / 'database-pscube' / 'database-pscube.exe',
                )
                browser = next((candidate for candidate in candidates if candidate.exists()), None)
                if browser is None:
                    raise OSError('database-pscube.exe が見つかりません。配布フォルダ一式をそろえてください。')
                command = [str(browser), str(ROOT / 'data' / 'pscube.sqlite3'),
                           str(ROOT / 'data' / 'pscube-viewer.json')]
            else:
                command = [sys.executable, str(ROOT / 'pscube_import.py')]
            since = datetime.now().astimezone().isoformat(timespec='seconds')
            process = subprocess.Popen(command, cwd=str(ROOT))
            logbox.insert('end', 'P’s CUBE の取り込み画面を開きました。\n')
            logbox.see('end')
        except OSError as exc:
            messagebox.showerror('起動できません', f'P’s CUBEを開始できません：{exc}', parent=root)
            return
        watch_capture_window(process, 'P’s CUBE', lambda: pscube_import.take_finished_message(DATA_DIR),
                             after_auto=lambda message: after_pscube(message, since))

    def values():
        name, target = machine.get().strip(), day.get().strip()
        location = current_location()
        if not location:
            raise ValueError('店舗を選んでください。')
        if not target:
            raise ValueError('この店舗に保存された日付がありません。')
        if not name:
            raise ValueError('この店舗・日付に保存された機種がありません。')
        date.fromisoformat(target)
        return location, name, target

    def make_report(location, name, target):
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            if not db.rows(target, name, location):
                return None
            output, results = report(db, target, name, ROOT / 'reports', location)
            schedule_outputs(reason='機種の結果を表示', history=True)
        finally:
            db.close()
        done = sum(row['score']['total'] is not None for row in results)
        logbox.insert('end', f'結果を更新しました：{len(results)}台中、総合点確定{done}台。\n{output}\n')
        logbox.see('end')
        return output

    def export_pscube_file():
        name = pscube_import.backup_file_name()
        folder = resolve_sync_dir(DATA_DIR)
        if folder and Path(folder).is_dir():
            path = str(Path(folder) / name)
        else:
            path = filedialog.asksaveasfilename(
                title='P’s CUBEのバックアップの保存先を選択（Google Driveのフォルダなど）',
                initialfile=name, defaultextension='.json',
                filetypes=[('JSON', '*.json'), ('すべて', '*.*')])
        if not path:
            return
        store = pscube_store()
        try:
            count = len(store.export_payload('backup')['records'])
            pscube_import.write_backup(store, path)
        finally:
            store.close()
        logbox.insert('end', f'P’s CUBEのバックアップを書き出しました（全期間）：{count}件 → {path}\n')
        logbox.see('end')
        messagebox.showinfo('書き出しました', f'P’s CUBEの{count}件（全期間）を書き出しました。\n{path}', parent=root)

    def export_backup_file():
        if current_backup_location() == PSCUBE_KEY:
            export_pscube_file()
            return
        chosen_day = backup_day.get()
        day = chosen_day if chosen_day and chosen_day != ALL_DAYS_LABEL else None
        location = current_backup_location()
        store_suffix = f'-{location}' if location else ''
        day_suffix = f'-{day}' if day else ''
        default_name = f'database-backup{store_suffix}{day_suffix}-{datetime.now():%Y%m%d-%H%M%S}.json'
        folder = resolve_sync_dir(DATA_DIR)
        if folder and Path(folder).is_dir():
            path = str(Path(folder) / default_name)
        else:
            path = filedialog.asksaveasfilename(
                title='バックアップの保存先を選択（Google Driveのフォルダなど）',
                initialfile=default_name, defaultextension='.json',
                filetypes=[('JSON', '*.json'), ('すべて', '*.*')])
        if not path:
            return
        # 同じ時点の写しから書く。書き出し中に取り込み窓などが台を消しても、台も削除印も無いファイルにしない（2026-11-01）。
        with snapshot_store(ROOT / 'data' / 'database.sqlite3') as db:
            count = export_backup(db, path, location=location, day=day)
        scope_bits = [STORE_NAMES[location] if location else '全店舗', day if day else '全期間']
        target_text = '・'.join(scope_bits)
        logbox.insert('end', f'バックアップを書き出しました（{target_text}）：{count}件 → {path}\n')
        logbox.see('end')
        messagebox.showinfo('書き出しました', f'{target_text}の{count}件のデータを書き出しました。\n{path}', parent=root)

    def import_backup_file(path=None, quiet=False):
        """取り込めたら True。失敗・取り消しは False（自動取り込みは成功したファイルだけを覚える）。"""
        path = path or filedialog.askopenfilename(
            title='取り込むバックアップファイルを選択',
            filetypes=[('JSON', '*.json'), ('すべて', '*.*')], **recent_converter_folder())
        if not path:
            return False
        if pscube_import.is_pscube_backup(path):
            # P’s CUBEのファイルをメルヘンの読み込みに通すと、全台が「対象外」になって何も入らない。
            return import_pscube_file(path, quiet=quiet)
        db = Store(ROOT / 'data' / 'database.sqlite3')
        try:
            plan = import_backup(db, path)
            if plan['conflicts']:
                dialog = BackupConflictsDialog(root, plan['conflicts'])
                root.wait_window(dialog)
                if dialog.selected:
                    db.save(dialog.selected)
            schedule_outputs(reason='バックアップを取り込み', history=True, backup=True)
        except Exception as exc:
            messagebox.showerror('取り込めません', str(exc), parent=root)
            return False
        finally:
            db.close()
        refresh_days()
        refresh_machines()
        applied = (len(plan['new']) + len(plan['graph_only']) + len(plan['link_only']) + len(plan.get('jo_only', []))
                   + len(plan['setting_only']) + plan.get('events_added', 0) + plan.get('rainbow_added', 0) + plan.get('history_added', 0))
        summary = (f'新規{len(plan["new"])}件、グラフ追加{len(plan["graph_only"])}件、リンク補完{len(plan["link_only"])}件、'
                   f'ジャグラーオンラインの差枚{len(plan.get("jo_only", []))}件を取り込みました。'
                   f'🌈・設定情報{len(plan["setting_only"])}件、未取り込み日の🌈{plan.get("rainbow_added", 0)}件。'
                   f'既に同じ内容{len(plan["unchanged"])}件、要確認{len(plan["conflicts"])}件、'
                   f'イベント反映{plan.get("events_added", 0)}件、イベント名不一致{plan.get("event_conflicts", 0)}件（入力時刻の無い同士は既存名を維持）、'
                   f'履歴反映{plan.get("history_added", 0)}件、不一致{plan.get("history_conflicts", 0)}件、'
                   f'週構成の不一致{plan.get("history_week_conflicts", 0)}件（取り込まず、既存を維持）、'
                   f'履歴の除外{plan.get("history_rejected", 0)}件。'
                   f'{plan.get("history_error", "")}'
                   f'対象外{len(plan["skipped"])}件。')
        logbox.insert('end', f'バックアップを読み込みました：{summary}\n')
        logbox.see('end')
        if quiet:
            return True
        if applied:
            messagebox.showinfo('読み込みました', summary, parent=root)
        else:
            messagebox.showinfo('反映なし', summary, parent=root)
        return True

    ttk.Button(backup_buttons, text='バックアップを書き出す', command=export_backup_file).pack(side='left')
    ttk.Label(backup_buttons, text='店舗').pack(side='left', padx=(12, 4))
    backup_store_combo.pack(side='left')
    ttk.Label(backup_buttons, text='日付').pack(side='left', padx=(12, 4))
    backup_day_combo.pack(side='left')
    ttk.Button(backup_buttons, text='バックアップを読み込む', command=import_backup_file).pack(side='left', padx=(16, 0))

    def choose_sync_dir():
        folder = filedialog.askdirectory(title='同期フォルダ（Google Driveの同期フォルダなど）を選択', parent=root)
        if not folder:
            return
        save_settings(DATA_DIR, sync_dir=folder, sync_moved=None)
        write_sync_mark(DATA_DIR, folder)
        sync_dir.set(folder)
        logbox.insert('end', f'同期フォルダを設定しました：{folder}\n')
        logbox.see('end')
        reexport_shared()

    def import_latest_from_sync():
        folder = resolve_sync_dir(DATA_DIR)
        if not folder or not Path(folder).is_dir():
            messagebox.showinfo('同期フォルダ未設定', '先に「同期フォルダを指定」してください。', parent=root)
            return
        latest = latest_backup_file(folder)
        if latest is None:
            messagebox.showinfo('見つかりません', 'このフォルダにバックアップファイルがありません。', parent=root)
            return
        logbox.insert('end', f'最新のバックアップ：{latest.name}\n')
        version = synced_version(latest)
        if import_backup_file(str(latest)) and version:
            save_settings(DATA_DIR, last_synced=version)

    def import_pscube_from_sync():
        """P’s CUBEの最新バックアップ（Android・ブラウザの書き出しなど）を専用の記録へ統合する。"""
        folder = resolve_sync_dir(DATA_DIR)
        if not folder or not Path(folder).is_dir():
            messagebox.showinfo('同期フォルダ未設定', '先に「同期フォルダを指定」してください。', parent=root)
            return
        latest = pscube_import.latest_pscube_backup(folder)
        if latest is None:
            messagebox.showinfo('見つかりません', 'このフォルダにP’s CUBEのバックアップ（pscube-backup-…）がありません。', parent=root)
            return
        import_pscube_file(latest)

    def import_pscube_file(latest, quiet=False, background=False):
        """P’s CUBEのバックアップ1つを専用の記録へ統合する（メルヘンの記録には混ぜない）。
        background：起動中の自動読み込み。ファイル内容の不正を区別して例外を返し、呼び出し側が記録・再試行する。"""
        latest = Path(latest)
        store = pscube_import.PscubeStore(DATA_DIR / 'pscube.sqlite3')
        try:
            source = latest
            if background:
                # 同じ内容を一度だけ読み、DBの読取・保存前の検証だけをファイル固有の失敗にする。
                try:
                    source = json.loads(latest.read_text(encoding='utf-8-sig'))
                    store.import_backup(source, _validate_only=True)
                except (ValueError, TypeError, KeyError) as exc:
                    raise pscube_import.InvalidAndroidSyncFile(str(exc)) from exc
            summary = store.import_backup(source)
            schedule_outputs(reason='バックアップを取り込み', pscube=True)
        except Exception as exc:
            if background:
                raise
            messagebox.showerror('取り込めません', str(exc), parent=root)
            return False
        finally:
            store.close()
        text = (f'P’s CUBE：新規{summary["added"]}件、更新{summary["updated"]}件、同じ内容{summary["unchanged"]}件、'
                f'新しい自分の数値を維持{summary["kept_local"]}件（{latest.name}）。')
        logbox.insert('end', text + '\n')
        logbox.see('end')
        if current_location() == PSCUBE_KEY:
            refresh_days()
            refresh_machines()
        if not quiet:
            messagebox.showinfo('読み込みました', text, parent=root)
        return True

    def synced_version(latest):
        """取り込む前のファイルの名前・更新時刻。取り込み中にDriveが書き換えても、次回は新しい版として読む。"""
        try:
            return dict(name=latest.name, mtime=latest.stat().st_mtime)
        except OSError:
            return None

    def auto_sync_on_start():
        """Pick up a newer backup from the sync folder without any click.

        Only files newer than the last one already read are imported, and
        anything that conflicts still goes through the confirmation dialog.
        """
        current = load_settings(DATA_DIR)
        folder = resolve_sync_dir(DATA_DIR)
        if not current.get('auto_sync_on_start', True) or not folder or not Path(folder).is_dir():
            return
        seen = current.get('last_synced') or {}
        # 前回より新しいものを古い順にすべて読む（店舗ごとに分けた書き出しを取りこぼさない、2026-10-25）。
        for path in new_backup_files(folder, seen=seen):
            version = synced_version(path)
            if version is None or version == dict(name=seen.get('name'), mtime=seen.get('mtime')):
                continue
            logbox.insert('end', f'同期フォルダに新しいバックアップがあります：{path.name}\n')
            # 失敗したファイルは覚えず、後のファイルにも進まない（次の起動でそこからやり直す。
            # Driveの一時的な失敗・DBの使用中など）。
            if not import_backup_file(str(path), quiet=True):
                return
            save_settings(DATA_DIR, last_synced=version)

    pscube_sync_errors = {}

    def poll_pscube_from_sync():
        """起動中、同期フォルダに届いたAndroidのP’s CUBE（当日分・全期間）を数分おきに自動で読み込む（2026-10-26）。

        スマホで取り込んでDriveに上がった記録を、ボタンを押さずにPCへ入れる（翌日候補の比較の記録
        input_versions.py は、PCに入った時刻で残る）。読めたファイルは名前と更新時刻を覚え、同じ版は読み直さない。
        失敗したファイルは覚えず、次の確認でやり直す（同じ失敗は記録欄に1回だけ書く）。
        """
        try:
            current = load_settings(DATA_DIR)
            folder = resolve_sync_dir(DATA_DIR)
            if closing[0] or not folder or not Path(folder).is_dir():
                return
            files = pscube_import.android_sync_files(folder)
            seen = current.get('pscube_android_synced')
            due, initial = pscube_import.android_sync_due(files, seen, datetime.now().timestamp())
            if initial is not None:
                save_settings(DATA_DIR, pscube_android_synced=initial)
                seen = initial
            for name, mtime, path in due:
                try:
                    import_pscube_file(path, quiet=True, background=True)
                except Exception as exc:  # noqa: BLE001 - 次の確認でやり直す
                    invalid = isinstance(exc, pscube_import.InvalidAndroidSyncFile)
                    action = 'このファイルを保留して後のファイルを読みます。次の確認で再試行します' if invalid else '次の確認でやり直します'
                    message = f'P’s CUBEの自動読み込みに失敗しました（{name}、{action}）：{exc}'
                    if pscube_sync_errors.get(name) != message:
                        pscube_sync_errors[name] = message
                        logbox.insert('end', message + '\n')
                        logbox.see('end')
                    if invalid:
                        continue  # 原本と未読状態を保ち、正常な別の日の記録まで止めない。
                    break  # DB使用中・同期フォルダの障害などは後続も試さず待つ。
                pscube_sync_errors.pop(name, None)
                seen = {**seen, name: mtime}
                present = {n for n, _m, _p in files}
                save_settings(DATA_DIR, pscube_android_synced={n: m for n, m in seen.items() if n in present})
        except Exception as exc:  # noqa: BLE001 - 確認そのものの失敗でPC版を止めない
            message = f'P’s CUBEの同期フォルダを確認できませんでした：{exc}'
            if pscube_sync_errors.get('') != message:
                pscube_sync_errors[''] = message
                logbox.insert('end', message + '\n')
                logbox.see('end')
        finally:
            if not closing[0]:
                root.after(PSCUBE_SYNC_POLL_MS, poll_pscube_from_sync)

    auto_sync = tk.BooleanVar(value=settings.get('auto_sync_on_start', True) is not False)
    ttk.Checkbutton(
        sync_box, variable=auto_sync,
        command=lambda: save_settings(DATA_DIR, auto_sync_on_start=auto_sync.get()),
        text='起動時に新しいバックアップを自動で読み込む',
    ).pack(anchor='w', pady=(10, 0))
    def restore_from_snapshot():
        """Pick one of the dated backups (last 7 days) and go back to its state."""
        snapshots = list_snapshots(DATA_DIR)
        if not snapshots:
            messagebox.showinfo('戻せるバックアップがありません',
                                '日ごとのバックアップは、データを保存すると自動で作られます（直近7日分）。', parent=root)
            return
        dialog = tk.Toplevel(root)
        dialog.title('過去のバックアップから戻す')
        dialog.transient(root)
        dialog.grab_set()
        dialog.geometry('520x420')
        ttk.Label(dialog, text='戻したい日を選んでください', style='H2.TLabel').pack(anchor='w', padx=20, pady=(18, 2))
        ttk.Label(dialog, style='Sub.TLabel', wraplength=470, text=(
            'その日の最後の状態に戻します。数値やグラフが食い違う台は、その日の内容で上書きします。'
            'その後に追加した台は消えません。')).pack(anchor='w', padx=20)
        listbox = tk.Listbox(dialog, height=8, activestyle='none', exportselection=False,
                             font=('Yu Gothic UI', 11), relief='flat', highlightthickness=1,
                             highlightbackground=F7['line'], background=F7['cream'], foreground=F7['ink'],
                             selectbackground=F7['teal'], selectforeground='#ffffff')
        for stamp, path in snapshots:
            listbox.insert('end', f'{stamp:%Y-%m-%d}（{"月火水木金土日"[stamp.weekday()]}）　{path.stat().st_size / 1e6:.1f}MB')
        listbox.selection_set(0)
        listbox.pack(fill='x', padx=20, pady=12)
        chosen = {}

        def do_restore():
            selection = listbox.curselection()
            if not selection:
                return
            stamp, path = snapshots[selection[0]]
            if not messagebox.askyesno(
                    '確認', f'{stamp:%Y-%m-%d} の状態に戻します。\n食い違う台は、その日の内容で上書きされます。よろしいですか？',
                    icon='warning', parent=dialog):
                return
            chosen['path'] = path
            chosen['stamp'] = stamp
            dialog.destroy()

        buttons = ttk.Frame(dialog)
        buttons.pack(fill='x', padx=20, pady=(0, 16))
        ttk.Button(buttons, text='この日に戻す', style='Accent.TButton', command=do_restore).pack(side='left')
        ttk.Button(buttons, text='キャンセル', command=dialog.destroy).pack(side='left', padx=8)
        root.wait_window(dialog)
        if not chosen:
            return
        db = Store(DATA_DIR / 'database.sqlite3')
        try:
            result = restore_backup(db, chosen['path'])
            schedule_outputs(reason='日付付きバックアップから復元', history=True, backup=True)
        except Exception as exc:
            messagebox.showerror('戻せません', str(exc), parent=root)
            return
        finally:
            db.close()
        refresh_days()
        refresh_machines()
        text = (f'{chosen["stamp"]:%Y-%m-%d} の状態に戻しました：新規{len(result["new"])}件、'
                f'上書き{len(result["forced"])}件。')
        logbox.insert('end', text + '\n')
        logbox.see('end')
        messagebox.showinfo('戻しました', text, parent=root)

    ttk.Button(sync_buttons, text='同期フォルダを指定', command=choose_sync_dir).pack(side='left')
    ttk.Button(sync_buttons, text='同期フォルダの最新を読み込む', command=import_latest_from_sync).pack(side='left', padx=8)
    ttk.Button(sync_buttons, text='過去のバックアップから戻す', command=lambda: restore_from_snapshot()).pack(side='left')
    ttk.Button(sync_box, text='P’s CUBEの同期フォルダの最新を読み込む', command=lambda: import_pscube_from_sync()).pack(anchor='w', pady=(8, 0))

    def open_summary():
        target = day.get().strip()
        if not target:
            messagebox.showinfo('まとめを開けません', '保存された日付がありません。', parent=root)
            return
        if current_location() == PSCUBE_KEY:
            open_local_pscube(target)
            return
        db = Store(DATA_DIR / 'database.sqlite3')
        try:
            output = summary_report(db, ROOT / 'reports', target)
        except ValueError as exc:
            messagebox.showinfo('まとめを開けません', str(exc), parent=root)
            return
        finally:
            db.close()
        os.startfile(output)

    def open_result():
        if current_location() == PSCUBE_KEY:
            if external_pscube_selected():
                open_local_pscube(day.get().strip(), machine.get().strip() or None)
                return
            open_pscube_viewer()
            return
        try:
            location, name, target = values()
        except ValueError as exc:
            messagebox.showerror('結果を開けません', str(exc), parent=root)
            return
        output = make_report(location, name, target)
        if output is None:
            messagebox.showinfo(
                '記録がありません',
                f'{STORE_NAMES[location]}\n{target}\n{name}\nの保存済み記録がありません。',
                parent=root)
            return
        os.startfile(output)

    def open_event_history_page(location='nagamachiminami'):
        for child in root.winfo_children():
            if hasattr(child, 'flush_history') and getattr(child, 'history_store', 'nagamachiminami') == location:
                child.lift()
                child.focus_set()
                return
        db = Store(DATA_DIR / 'database.sqlite3')
        try:
            changed, _conflicts, rejected, _skipped = pull_shared_history(db, resolve_sync_dir(DATA_DIR))
            if changed:
                schedule_outputs(reason='共有のイベント履歴を取り込み', backup=True)
                tell(f'共有のイベント履歴を{changed}件取り込みました。\n')
            if rejected:
                tell(f'共有のイベント履歴は形式が合わない編集{rejected}件を反映していません。\n')
        except (OSError, ValueError, sqlite3.Error) as error:
            tell(f'共有のイベント履歴を取り込めませんでした（元の記録は保持）：{error}\n')
        finally:
            db.close()
        def open_machine(machine_name, target_day):
            store_name.set(STORE_NAMES[location])
            refresh_days()
            if target_day not in day_combo.cget('values'):
                messagebox.showinfo('記録がありません', f'{target_day}の{STORE_NAMES[location]}の保存済みデータがありません。', parent=root)
                return
            day.set(target_day)
            refresh_machines()
            saved_machine = next((name for name in machine_combo.cget('values')
                                  if normalize_machine_name(name) == normalize_machine_name(machine_name)), None)
            if saved_machine is None:
                messagebox.showinfo('記録がありません',
                                    f'{target_day}\n{machine_name}\nの保存済みデータがありません。', parent=root)
                return
            machine.set(saved_machine)
            remember_selection()
            notebook.select(tab_results)
            open_result()
        show_event_history(root, open_machine, db_path=DATA_DIR / 'database.sqlite3',
                           on_changed=lambda: schedule_outputs(reason='顔文字・週表・イベント履歴を編集',
                                                               backup=True), location=location)

    def open_history():
        if current_location() == PSCUBE_KEY:
            if external_pscube_selected():
                open_local_pscube(day.get().strip())
                return
            open_pscube_viewer()
            return
        def open_completed(result):
            # 開く前に閉じた場合は作っていない（閉じる途中は作らない）。
            if not result.error and result.value.get('history'):
                os.startfile(result.value['history'])
        schedule_outputs(reason='PCの過去の記録を表示', history=True, done=open_completed)

    def open_pachinko():
        from pachinko_report import build_report
        try:
            os.startfile(build_report(ROOT / 'data' / 'database.sqlite3', ROOT / 'reports'))
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror('パチンコの記録を開けません', str(exc), parent=root)

    def delete_record():
        if pscube_only('台記録を削除'):
            return
        try:
            refresh_days()
            refresh_machines()
            location, name, target = values()
            db = Store(ROOT / 'data' / 'database.sqlite3')
            try:
                rows = db.rows(target, name, location)
                if not rows:
                    raise ValueError('この店舗・日付・機種には削除できる記録がありません。')
                racks = sorted(int(row['rack']) for row in rows)
                rack = simpledialog.askinteger(
                    '台記録を削除',
                    f'{STORE_NAMES[location]}\n{target}\n{name}\n\n削除する台番号を入力してください。\n保存済み：{", ".join(map(str, racks))}',
                    parent=root,
                    minvalue=1,
                    maxvalue=9999,
                )
                if rack is None:
                    return
                if rack not in racks:
                    raise ValueError(f'{rack}番台はこの条件では保存されていません。')
                confirmed = messagebox.askyesno(
                    '削除の確認',
                    f'{target}\n{STORE_NAMES[location]}\n{name}\n{rack}番台の記録を削除します。\nこの操作は元に戻せません。',
                    icon='warning',
                    parent=root,
                )
                if not confirmed:
                    return
                db.delete(location, target, name, rack)
                remaining = db.rows(target, name, location)
                schedule_outputs(reason='台の記録を削除', history=True, backup=True)
            finally:
                db.close()
            refresh_days()
            refresh_machines()
            if remaining:
                make_report(location, name, target)
            logbox.insert('end', f'{target}｜{name}｜{rack}番台の記録を削除しました。\n')
            logbox.see('end')
        except Exception as exc:
            messagebox.showerror('記録を削除できません', str(exc), parent=root)

    def delete_group():
        """取り込みミスなどを、機種ごと・日付ごとにまとめて削除する。

        選んでいる店舗・日付・機種を元に、消す範囲を3つから選ぶ。確認のあとで
        消し、消した内容は「直前の保存を取り消す」で1回分だけ元に戻せる。
        """
        if pscube_only('まとめて削除'):
            return
        try:
            refresh_days()
            refresh_machines()
            location = current_location()
            target = day.get().strip()
            name = machine.get().strip()
            if not location:
                raise ValueError('店舗を選んでください。')
            if not target:
                raise ValueError('この店舗に保存された日付がありません。')
            db = Store(DATA_DIR / 'database.sqlite3')
            try:
                counts = dict(
                    machine=len(db.rows(target, name, location)) if name else 0,
                    store=len(db.rows(target, None, location)),
                    all=len(db.rows(target)),
                )
            finally:
                db.close()
            options = delete_options(location, target, name, counts)

            dialog = tk.Toplevel(root)
            dialog.title('まとめて削除')
            dialog.transient(root)
            dialog.grab_set()
            dialog.resizable(False, False)
            ttk.Label(dialog, text='まとめて削除', style='H2.TLabel').pack(anchor='w', padx=20, pady=(18, 4))
            ttk.Label(dialog, text='取り込みミスなどを、機種ごと・日付ごとに消します。\n'
                                   '消す範囲を選んでください（次に確認があります）。',
                      style='Sub.TLabel').pack(anchor='w', padx=20, pady=(0, 10))
            # 初期選択は、台数がある範囲の最初（無効な範囲を選んだまま進めないように）。
            choice = tk.StringVar(value=next((key for key, _, _ in options if counts[key]), ''))
            if not choice.get():
                raise ValueError('この日付に削除できる記録がありません。')
            for key, label, _ in options:
                ttk.Radiobutton(dialog, text=label, variable=choice, value=key,
                                state='normal' if counts[key] else 'disabled').pack(anchor='w', padx=24, pady=2)
            buttons = ttk.Frame(dialog)
            buttons.pack(fill='x', padx=20, pady=(14, 18))
            selected = {}

            def pick():
                selected['key'] = choice.get()
                dialog.destroy()
            ttk.Button(buttons, text='削除へ進む', style='Danger.TButton', command=pick).pack(side='left')
            ttk.Button(buttons, text='キャンセル', style='Accent.TButton', command=dialog.destroy).pack(side='left', padx=8)
            root.wait_window(dialog)
            key = selected.get('key')
            if not key or not counts.get(key):
                return
            _, label, scope = next(option for option in options if option[0] == key)
            confirmed = messagebox.askyesno(
                '削除の確認',
                f'{label.split("：", 1)[1]}\nの記録を削除します。\n\n'
                '誤って消した場合は、すぐ後なら「直前の保存を取り消す」で元に戻せます。\n'
                '本当に削除しますか？',
                icon='warning', default='no', parent=root)
            if not confirmed:
                return
            db = Store(DATA_DIR / 'database.sqlite3')
            try:
                deleted = delete_records(db, DATA_DIR, target, scope['location'], scope['machine'], defer_outputs=True)
                schedule_outputs(reason='台の記録をまとめて削除', history=True, backup=True)
            finally:
                db.close()
            refresh_days()
            refresh_machines()
            logbox.insert('end', f'{label.split("：", 1)[1].rsplit("（", 1)[0]}｜{deleted}台の記録を削除しました。'
                                 '（「直前の保存を取り消す」で元に戻せます）\n')
            logbox.see('end')
        except Exception as exc:
            messagebox.showerror('削除できません', str(exc), parent=root)

    def edit_confirmed_setting():
        """Record a manually verified setting note for one selected rack.

        The note has no path into core.score; it is deliberately metadata only.
        """
        if pscube_only('設定情報を記録'):
            return
        try:
            refresh_days()
            refresh_machines()
            location, name, target = values()
            db = Store(DATA_DIR / 'database.sqlite3')
            try:
                rows = db.rows(target, name, location)
                if not rows:
                    raise ValueError('この店舗・日付・機種には記録がありません。')
                by_rack = {int(row['rack']): row for row in rows}
                rack = simpledialog.askinteger(
                    '設定情報を記録',
                    f'{STORE_NAMES[location]}\n{target}\n{name}\n\n設定情報を記録する台番号を入力してください。\n'
                    f'保存済み：{", ".join(map(str, sorted(by_rack)))}',
                    parent=root, minvalue=1, maxvalue=9999)
                if rack is None:
                    return
                row = by_rack.get(rack)
                if row is None:
                    raise ValueError(f'{rack}番台はこの条件では保存されていません。')

                dialog = tk.Toplevel(root)
                dialog.title('設定情報を記録')
                dialog.transient(root)
                dialog.grab_set()
                dialog.resizable(False, False)
                choice = tk.StringVar(value=row.get('confirmed_setting', ''))
                ttk.Label(dialog, text=f'{name}　{rack}番台', style='H2.TLabel').pack(
                    anchor='w', padx=20, pady=(18, 4))
                ttk.Label(dialog, text='確定・根拠ありの情報だけを手入力で残します。\n採点には影響しません。',
                          style='Sub.TLabel').pack(anchor='w', padx=20, pady=(0, 10))
                for value, label in [('', '未入力（解除）'), *[(v, v) for v in CONFIRMED_SETTING_OPTIONS]]:
                    ttk.Radiobutton(dialog, text=label, variable=choice, value=value).pack(
                        anchor='w', padx=24, pady=2)
                buttons = ttk.Frame(dialog)
                buttons.pack(fill='x', padx=20, pady=(14, 18))
                selected = {}
                def save_choice():
                    selected['value'] = choice.get() or None
                    dialog.destroy()
                ttk.Button(buttons, text='保存', style='Accent.TButton', command=save_choice).pack(side='left')
                ttk.Button(buttons, text='キャンセル', command=dialog.destroy).pack(side='left', padx=8)
                root.wait_window(dialog)
                if 'value' not in selected:
                    return
                db.set_confirmed_setting(location, target, name, rack, selected['value'])
                schedule_outputs(reason='台の設定情報を更新', history=True, backup=True)
            finally:
                db.close()
            make_report(location, name, target)
            setting_text = selected['value'] or '未入力に戻しました'
            logbox.insert('end', f'{target}｜{name}｜{rack}番台｜設定情報：{setting_text}\n')
            logbox.see('end')
        except Exception as exc:
            messagebox.showerror('設定情報を保存できません', str(exc), parent=root)

    ttk.Button(results_buttons, text='この日のまとめ', command=open_summary).pack(side='left')
    ttk.Button(results_buttons, text='選んだ機種の結果を開く', command=open_result).pack(side='left', padx=8)
    ttk.Button(results_buttons, text='過去の記録を見る', command=open_history).pack(side='left')
    ttk.Button(results_buttons, text='台記録を削除', style='Danger.TButton', command=delete_record).pack(side='left', padx=8)
    ttk.Button(results_buttons, text='まとめて削除…', style='Danger.TButton', command=delete_group).pack(side='left')
    ttk.Button(results_buttons, text='設定情報を記録', command=edit_confirmed_setting).pack(side='left', padx=8)

    def undo_last():
        if not messagebox.askyesno('直前の保存を取り消す',
                                   '直前の保存（表または1台のグラフ）またはまとめて削除を、その前の状態に戻します。よろしいですか？', parent=root):
            return
        db = Store(DATA_DIR / 'database.sqlite3')
        try:
            label = undo_last_save(db, DATA_DIR, defer_outputs=True)
            schedule_outputs(reason='直前の保存・削除を取り消し', backup=True, history=True)
        except ValueError as exc:
            messagebox.showinfo('取り消せません', str(exc), parent=root)
            return
        finally:
            db.close()
        refresh_days()
        refresh_machines()
        logbox.insert('end', f'取り消しました：{label}\n')
        logbox.see('end')

    ttk.Button(results_buttons, text='直前の保存を取り消す', command=undo_last).pack(side='left')

    class QuietDailyWorker(daily_learning_ui.DailyLearningWorker):
        def __init__(self, data_dir):
            super().__init__(data_dir)
            self._next_quiet = 0
            self._next_skip = None

        def start(self, *, quiet=0, skip_sources=()):
            skip = frozenset(skip_sources or ())
            deferred = False
            with self.lock:
                if self.running:
                    self._next_quiet = min(self._next_quiet, quiet) if self.again else quiet
                    self._next_skip = (self._next_skip & skip) if (self.again and self._next_skip is not None) else skip
                    self.again = True
                    deferred = True
                else:
                    self.running = True
            if deferred:
                # 後回しにしたことも残す（2026-11-23。11/23の夜は一度も始まらず、止まった場所が分からなかった）。
                from daily_learning_runtime import trace
                trace(self.data_dir, '依頼を受けました（実行中のため、終わったあとにもう一度動かします）')
                return False
            current_quiet = quiet
            current_skip = skip

            def work():
                from daily_learning_runtime import run as run_daily
                nonlocal current_quiet, current_skip
                while True:
                    try:
                        result = run_daily(self.data_dir, quiet=current_quiet, skip_sources=current_skip)
                        self.results.put(result['status'])
                    except Exception as error:
                        import error_log
                        error_log.note(self.data_dir, 'daily-learning', f'{type(error).__name__}: {error}')
                        self.results.put('日次学習で処理失敗。従来候補を利用できます。日次学習画面を確認してください。')
                    # イベント別注目候補（参考・検証中）の独立書き出し。既存の採点・日次学習には影響させない。
                    # 日次学習で待った（取り込み中の）原本の店は計算し直さず、前回の候補を残す（2026-12-05 レビュー①）。
                    try:
                        import event_candidates
                        from daily_learning_runtime import skip_as_sources
                        event_candidates.run(self.data_dir, sync=True, skip_sources=skip_as_sources(current_skip))
                    except Exception as error:  # noqa: BLE001 - イベント別候補の失敗で日次学習を止めない
                        import error_log
                        error_log.note(self.data_dir, 'event-candidates', f'{type(error).__name__}: {error}')
                    with self.lock:
                        if not self.again:
                            self.running = False
                            return
                        self.again = False
                        current_quiet = self._next_quiet
                        current_skip = self._next_skip if self._next_skip is not None else frozenset()
                        self._next_quiet = 0
                        self._next_skip = None
            # 裏の処理を立ち上げられなかったら「実行中」の印を戻す（2026-11-23。app.py に import threading が無く、
            # ここで NameError になったまま running が True で残り、11/23 の夜はその後の依頼がすべて後回しになった）。
            try:
                self.thread = threading.Thread(target=work, name='daily-learning', daemon=True)
                self.thread.start()
            except BaseException:
                with self.lock:
                    self.running = False
                    self.again = False
                raise
            return True

    daily_worker = QuietDailyWorker(DATA_DIR)
    ttk.Button(results_buttons, text='日次学習・採用中の候補',
               command=lambda: daily_learning_ui.show(root, DATA_DIR)).pack(side='left', padx=8)
    # 店の入れ方のふり返り（全台系・末尾・並び。2026-11-18 利用者「PCでも表示させてほしい」。閲覧ページと同じ計算）。
    ttk.Button(results_buttons, text='店の入れ方のふり返り',
               command=lambda: store_pattern_ui.show(root, DATA_DIR)).pack(side='left')
    daily_last = [None]
    sync_retry_running = [False]

    def start_daily(*, skip_sources=()):
        """日次学習を動かし、そのときの原本の印を覚える（5分ごとの確認が同じ原本で動き直さないように）。"""
        from daily_learning import JST
        from daily_learning_runtime import run_due
        skip = tuple(sorted(set(skip_sources or ()) | set(open_sources())))
        try:
            due, mark = run_due(DATA_DIR, datetime.now(JST), None, on_close=True, skip_sources=skip)
            if due:
                if daily_last[0] and daily_last[0][0] == mark[0]:
                    daily_last[0] = (mark[0], {**daily_last[0][1], **mark[1]})
                else:
                    daily_last[0] = mark
        except Exception:  # noqa: BLE001 - 印を覚えられなくても動かす
            pass
        daily_worker.start(skip_sources=skip)
        refresh_daily_status()

    def run_daily_now():
        """利用者が「今すぐ日次学習」ボタンを押したとき、静穏待ちなしで即座に日次学習を開始する（2026-11-25）。"""
        if closing[0]:
            return
        tell('日次学習を手動で開始します。\n')
        start_daily()

    daily_run_button.configure(command=run_daily_now)

    daily_tick_note = [None, None]   # 直前に run.log へ書いた判定・例外（同じ内容は1分ごとに書き直さない）
    daily_tick_at = [None]
    DAILY_STATUS_COLORS = {'ok': '#E6F4EA', 'wait': '#FFF4DC', 'error': '#FDE2E1'}

    def refresh_daily_status(problem=None):
        """本体画面の「日次学習」の1行を出し直す。失敗しても本体は止めない。"""
        from daily_learning import JST
        from daily_learning_runtime import night_status
        try:
            text, level = night_status(DATA_DIR, datetime.now(JST))
        except Exception as error:  # noqa: BLE001 - 表示の不具合で本体を止めない
            text, level = f'日次学習：様子を読めませんでした（{type(error).__name__}）', 'error'
        if daily_worker.running:
            text += '／計算中'
        try:
            # 学習を待たせている窓（2026-12-24。1つだけ開いた窓が朝まで残り、何を待っているのか分からなかった）
            import capture_wait
            waiting = capture_wait.waiting_text(DATA_DIR, capture_tracker.windows(), open_sources(), datetime.now(JST))
        except Exception as error:  # noqa: BLE001 - 知らせの不具合で状態の行を止めない
            error_log.record(DATA_DIR, 'daily.waiting', error)
            waiting = ''
        if waiting:
            text += f'／{waiting}'
        if daily_tick_at[0]:
            text += f'　最後の確認 {daily_tick_at[0]}'
        if problem:
            text += f'　{problem}'
            level = 'error'
        try:
            bg = DAILY_STATUS_COLORS.get(level, '#EEF2F5')
            daily_status.configure(text=text, background=bg)
            if 'daily_bar' in locals() or 'daily_bar' in globals():
                daily_bar.configure(background=bg)
        except tk.TclError:
            pass

    def drain_daily_results():
        from daily_learning_runtime import clear_failed_mark
        got = False
        while not daily_worker.results.empty():
            msg = daily_worker.results.get_nowait()
            daily_last[0] = clear_failed_mark(daily_last[0], msg)
            tell(msg + '\n')
            got = True
        return got

    def daily_results_poll():
        # 日次学習が終わったら、5分を待たずに本体画面の1行へ出す（10秒おき。キューを見るだけ）。
        if closing[0]:
            return
        try:
            if drain_daily_results():
                refresh_daily_status()
        except Exception as error:  # noqa: BLE001 - 知らせの不具合で本体を止めない
            error_log.record(DATA_DIR, 'daily.results', error)
        root.after(10_000, daily_results_poll)

    def daily_tick():
        if closing[0]:
            return
        # 途中で例外が起きても、必ず次の5分を予約し直し、例外は errors.log に残す（2026-11-23。11/23の夜は PC が起きていて
        # 判定も「動かす」になるはずなのに、日次学習が一度も始まらず、どこで止まったかの記録も無かった）。
        problem = None
        try:
            problem = daily_check()
        except Exception as error:  # noqa: BLE001 - 定期確認は止めない
            error_log.record(DATA_DIR, 'daily.tick', error)
            problem = f'定期確認でエラー（{type(error).__name__}。errors.log）'
        finally:
            if not closing[0]:
                root.after(60_000, daily_tick)
        try:
            refresh_daily_status(problem)
        except Exception as error:  # noqa: BLE001
            error_log.record(DATA_DIR, 'daily.status', error)

    def daily_check():
        # 1分ごとに、まだ保存していない店の原本DBが2分書かれていなければ動かす（2026-11-25に8時締切撤廃・
        # 静穏待ち10分→2分・確認間隔5分→1分へ短縮。2026-11-14 利用者「取り込みが終了したら勝手にやってくれる
        # はずなのになぜかうまくいってない」）。
        # 同じ原本で「取り込み待ち」になったら、原本が変わるまで読み直さない（daily_learning_runtime.run_due）。
        from daily_learning import JST
        from daily_learning_runtime import (QUIET_SECONDS, needs_sync_retry, retry_sync_export, run_due, trace)
        now = datetime.now(JST)
        daily_tick_at[0] = now.strftime('%H:%M')
        drain_daily_results()
        reasons, problem = [], None
        skip = open_sources()
        try:
            due, daily_last[0] = run_due(DATA_DIR, now, daily_last[0], reasons=reasons, skip_sources=skip)
        except Exception as error:  # noqa: BLE001 - 確認に失敗しても次の5分で確かめ直す
            due = False
            reason = f'{type(error).__name__}: {error}'
            if reason != daily_tick_note[1]:
                daily_tick_note[1] = reason
                error_log.record(DATA_DIR, 'daily.run_due', error)
            reasons = [f'判定でエラー（{type(error).__name__}）']
            problem = f'判定でエラー（{type(error).__name__}。errors.log）'
        note = f'定期確認：{"動かします" if due else "待ちます"}（{"・".join(reasons) or "理由不明"}）'
        if due or note != daily_tick_note[0]:
            daily_tick_note[0] = note
            trace(DATA_DIR, note)
        if due:
            daily_worker.start(quiet=QUIET_SECONDS, skip_sources=skip)
        elif not daily_worker.running and not sync_retry_running[0] and needs_sync_retry(DATA_DIR):
            sync_retry_running[0] = True

            def _retry_sync():
                try:
                    msg = retry_sync_export(DATA_DIR)
                    if msg:
                        daily_worker.results.put(msg)
                    try:
                        import event_candidates
                        event_candidates.sync_existing(DATA_DIR)
                    except Exception:  # noqa: BLE001 - 同期再試行の失敗で画面を止めない
                        pass
                except Exception:  # noqa: BLE001 - 同期再試行の失敗で画面を止めない
                    pass
                finally:
                    sync_retry_running[0] = False

            threading.Thread(target=_retry_sync, name='daily-sync-retry', daemon=True).start()
        elif not daily_worker.running and not sync_retry_running[0]:
            # イベント別候補だけが同期に失敗したままのときも、日次学習の同期とは別にやり直す（2026-12-05 レビュー⑦）。
            try:
                import event_candidates
                pending = event_candidates.needs_sync(DATA_DIR)
            except Exception:  # noqa: BLE001 - 確認の失敗で定期確認を止めない
                pending = False
            if pending:
                sync_retry_running[0] = True

                def _retry_event_candidates():
                    try:
                        event_candidates.sync_existing(DATA_DIR)
                    except Exception:  # noqa: BLE001 - 同期再試行の失敗で画面を止めない
                        pass
                    finally:
                        sync_retry_running[0] = False

                threading.Thread(target=_retry_event_candidates, name='event-candidates-sync-retry',
                                 daemon=True).start()
        drain_daily_results()
        try:
            auto_history_check()
        except Exception as error:  # noqa: BLE001 - 保険の失敗で定期確認を止めない
            error_log.record(DATA_DIR, 'variety_week.tick', error)
        check_pending_forward()
        return problem

    def daily_on_start():
        if closing[0]:
            return
        try:
            if not capture_open('pscube'):
                check_pending_forward()
            if open_sources():
                root.after(60_000, daily_on_start)
                return
            start_daily()
        except Exception as error:  # noqa: BLE001 - 起動時の確認の失敗は残して、1分ごとの確認に任せる
            error_log.record(DATA_DIR, 'daily.on_start', error)

    def forward_on_start():
        # 翌朝9時前にPCアプリを開いてすぐ閉じても、前夜の印を取りこぼさない（2026-11-24）。
        if closing[0]:
            return
        try:
            if not capture_open('pscube'):
                check_pending_forward()
        except Exception as error:  # noqa: BLE001 - 1分ごとの確認に任せる
            error_log.record(DATA_DIR, 'forward.on_start', error)

    started_version = source_version()

    def note_app_start():
        # PCアプリの起動を run.log に残す（2026-11-23。夜に動いていたのがどの版か・いつ起動したかが分からなかった）。
        from daily_learning_runtime import trace
        trace(DATA_DIR, f'PCアプリを起動しました（版 {started_version}）')
    note_app_start()

    version_notified = [None]

    def refresh_version_banner():
        """起動時の版から作業フォルダの git 版が進んでいたら、帯と記録欄で知らせる（取り込みは止めない）。"""
        if closing[0] or started_version == '不明':
            return
        try:
            current = source_version()
            if current == '不明':
                return
            msg = version_update_notice(started_version, current)
            if msg is None:
                if version_banner.winfo_ismapped():
                    version_banner.pack_forget()
                version_notified[0] = None
                return
            version_banner_text.set(msg)
            if not version_banner.winfo_ismapped():
                version_banner.pack(fill='x', pady=(0, 10), before=notebook)
            if version_notified[0] != current:
                version_notified[0] = current
                tell(msg + '\n')
        except Exception as error:  # noqa: BLE001 - 版確認の不具合で本体を止めない
            error_log.record(DATA_DIR, 'version_banner', error)

    def version_check_loop():
        refresh_version_banner()
        if not closing[0]:
            root.after(VERSION_CHECK_INTERVAL_MS, version_check_loop)

    def switch_to_wal():
        # 本体DBを WAL にする（2026-12-04、案⑤）。保存と書き出し前の写しなどの読み込みが互いを待たなくなる。
        # ほかの窓などが使っている最中なら待たずにあきらめ、次の起動でもう一度試す（今までの方式のままでも動く）。
        try:
            enable_wal(DATA_DIR / 'database.sqlite3')
        except Exception as error:  # noqa: BLE001 - 切り替えられなくても今までどおり動く
            error_log.record(DATA_DIR, 'database.wal', error)
    switch_to_wal()

    # 同期フォルダの場所はここ（表）で調べてから裏の片付けへ渡す。裏で settings.json を開いている間に起動時の同期が
    # 設定を保存すると、Windows では「アクセス拒否」で失敗した（2026-12-03 CI 46998078245）。
    schedule_export_temp_cleanup(
        lambda: start_export_temp_cleanup(DATA_DIR, pscube_import.sync_folder),
        root.after,
        lambda count: tell(f'書き出しの途中で残った一時ファイルを{count}個片付けました。\n'),
        closing=lambda: closing[0],
    )
    schedule_export_temp_cleanup(
        lambda: start_snapshot_folder_cleanup(DATA_DIR),
        root.after,
        lambda count: tell(f'途中で止まった処理が残したDBの写しを{count}個片付けました。\n'),
        closing=lambda: closing[0],
    )
    root.after(0, refresh_bulk_rows)  # 前の親画面に残った取り込み窓を、日次学習の起動時確認より先に引き継ぐ
    root.after(5_000, forward_on_start)
    root.after(5_000, daily_on_start)
    root.after(10_000, daily_tick)
    root.after(10_000, daily_results_poll)
    root.after(60_000, sao_tick)
    if started_version != '不明':
        root.after(VERSION_CHECK_FIRST_MS, version_check_loop)
    root.after(400, auto_sync_on_start)
    root.after(PSCUBE_SYNC_FIRST_MS, poll_pscube_from_sync)
    # 翌日候補の比較用の検証記録は、操作ごとに接続を閉じても起動中は送り続ける（input_versions.hold）。
    # 2026-11-26 に記録をやめた（input_versions.RECORDING が False の間、hold は何もしない）。
    recording_paths = (DATA_DIR / 'database.sqlite3', DATA_DIR / 'pscube.sqlite3')
    for path in recording_paths:
        input_versions.hold(path)
    daily_closing = [False]

    def close_app():
        nonlocal bulk_starting
        if closing[0]:
            return
        if bulk_starting:
            if not messagebox.askyesno('一括取り込みの起動中',
                    'まだ開いていない取り込み窓があります。残りの起動を中止して本体を閉じますか？\n'
                    '開いた窓の取り込みは続きます。', parent=root):
                return
            if bulk_launch_timer[0] is not None:
                root.after_cancel(bulk_launch_timer[0])
                bulk_launch_timer[0] = None
            if bulk_slots[0] is not None:
                bulk_slots[0].close()
                bulk_slots[0] = None
            bulk_starting = False
            tell('一括取り込みの残りの起動を中止しました。開いた窓の取り込みは続きます。\n')
        # 閉じるとき、まだ保存していない店があれば、日次学習を済ませてから閉じる（2026-11-25に8時締切を完全撤廃。
        # 2026-11-14 利用者「2つとも進める」。11/12・11/13の夜は、取り込みのあとPC本体を閉じて予測が保存されなかった）。
        # すでに動いている前向き検証（forward_validation）も途中で切らずに同じ枠で待つ。
        # 0:00〜8:59 に閉じるとき、前夜23:30以降の取り込み完了の印がまだ実行されていなければ、ここで裏の保存を始めて
        # 同じ枠で待つ（2026-11-24。定期確認の5分を待たずに閉じると取りこぼした）。時刻・印は start_pending が見る。
        # 待っている間にもう一度×を押すと、待たずに閉じる。3分たっても終わらなければ閉じる。
        if not daily_closing[0]:
            daily_closing[0] = True
            from daily_learning import JST
            from daily_learning_runtime import run_due
            skip = open_sources()
            try:
                due, mark = run_due(DATA_DIR, datetime.now(JST), daily_last[0], on_close=True, skip_sources=skip)
            except Exception:  # noqa: BLE001 - 確かめられなければ、いつもどおり閉じる
                due = False
            if not capture_open('pscube'):
                check_pending_forward()
            if due or daily_worker.running or forward_validation.is_running():
                if due:
                    daily_last[0] = mark
                    daily_worker.start(skip_sources=skip)
                if forward_validation.is_running() and not (due or daily_worker.running):
                    tell('前向き検証の自動保存が終わってから閉じます（待たずに閉じるときは、もう一度×を押してください）。\n')
                else:
                    tell('日次学習の予測を保存してから閉じます（1分ほど。待たずに閉じるときは、もう一度×を押してください）。\n')
                limit = [time.monotonic() + daily_learning_ui.CLOSE_WAIT_SECONDS]

                def ask_wait():
                    # 3分を過ぎてもまだ保存中なら、黙って切らずに選ばせる（2026-11-20、daily_learning_ui.close_wait）。
                    return messagebox.askyesno(
                        '保存中',
                        '日次学習または前向き検証の保存が、まだ終わっていません（3分を過ぎました）。\n\n'
                        '「はい」：もう3分待ちます（終わればすぐに閉じます）。\n'
                        '「いいえ」：今すぐ閉じます。まだ保存していない店の予測は保存されません'
                        '（当日23:30までにPC版を開き直せば、そのとき保存します）。', parent=root)

                def wait_daily():
                    done, limit[0] = daily_learning_ui.close_wait(daily_worker.running or forward_validation.is_running(), time.monotonic(), limit[0], ask_wait)
                    if not done:
                        root.after(1000, wait_daily)
                        return
                    while not daily_worker.results.empty():
                        tell(daily_worker.results.get_nowait() + '\n')
                    close_app()
                root.after(1000, wait_daily)
                return
        for child in root.winfo_children():
            if hasattr(child, 'flush_history'):
                child.flush_history()
        if rainbow_pending[0]:
            flush_rainbow()
        if meruhen_backup_on_close and (DATA_DIR / 'database.sqlite3').is_file():
            # 前回の書き出しから本体DBが変わっていなければ、書かずに閉じる（2026-12-23 利用者の決定。
            # それまでは変わっていなくても毎回14〜124秒かけて全部書いていた）。
            schedule_outputs(reason='PCアプリを閉じるとき', backup=True, full=True, skip_unchanged=True)
        closing[0] = True
        try:
            from daily_learning_runtime import trace
            trace(DATA_DIR, 'PCアプリを閉じます')
        except Exception:  # noqa: BLE001 - 記録できなくても閉じる
            pass
        # Prevent another edit after the final output snapshot was requested.
        # Timers keep running so completion/error notifications still reach Tk.
        # A bind tag beginning with '.' is interpreted as a window pathname.
        tag = 'DatabaseClosingInput'
        root.bind_class(tag, '<ButtonPress>', lambda event: 'break')
        root.bind_class(tag, '<KeyPress>', lambda event: 'break')
        def block_inputs(widget):
            for child in widget.winfo_children():
                child.bindtags((tag, *child.bindtags()))
                block_inputs(child)
        block_inputs(root)
        output_worker.finish()
        if output_poll[0] is None:
            poll_outputs()
    root.protocol('WM_DELETE_WINDOW', close_app)
    # 起動中ずっと data/pc-app.lock の鍵を持つ（2026-12-05）。手で動かす run_event_learning.cmd は、この鍵で
    # PCアプリの起動中を見分けて計算をPCアプリに任せる（取り込み中の窓を知っているのはPCアプリだけのため）。
    # 鍵は main の最初に取っている（2つ目のPCアプリを開かないため。2026-12-07）。
    try:
        root.mainloop()
    finally:
        process_lock.release_app(DATA_DIR)
        output_worker.finish()
        if output_worker.thread is not None:
            output_worker.thread.join()
        # 送り切れない分は本体に残り、次の起動で続きから送る。
        for path in recording_paths:
            input_versions.release(path)
        # The event loop has ended; release pending Tk callbacks on this thread.
        list(output_worker.poll())
        try:
            for timer in root.tk.call('after', 'info'):
                root.after_cancel(timer)
        except tk.TclError:
            pass


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--smoke-local':
        from runtime_smoke import run
        run(sys.modules[__name__], 'main', sys.argv[2])
    else:
        main()
