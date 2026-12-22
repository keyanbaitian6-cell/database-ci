"""利用者が表示した台データオンライン（P-STATION）資料の控え。追加通信・ページ移動・DB更新は行わない。

data/daidata-samples.enabled がある間だけ daidata_browser から呼ばれる開発用の処理。
資料は Git 対象外の data/daidata-samples に JSON として保存する（HTMLを実行しない）。
Cookie・ストレージ・通信ヘッダーは読まない。入力欄の値は控えから取り除く。
"""
from __future__ import annotations

from datetime import datetime
from html.parser import HTMLParser
import json
from pathlib import Path
import time
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

HALL_ID = '101200'
ORIGIN = 'https://daidata.goraggio.com'
MAX_BYTES = 12 * 1024 * 1024
MAX_SAMPLES = 20
MAX_TOTAL_BYTES = 80 * 1024 * 1024
ENABLED_SECONDS = 30 * 60
CLOCK_SLACK = 2.0      # 作った直後の印は、時計の刻みの違いでわずかに未来に見えることがある（2026-12-22、WindowsのCI）
EXCLUDED_PATHS = frozenset({
    f'/{HALL_ID}/accept',
    f'/{HALL_ID}/agreement',
    f'/{HALL_ID}/inquiry',
    f'/{HALL_ID}/information',
})


class _SensitiveInput(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = False

    def handle_starttag(self, tag, attrs):
        if tag == 'input' and dict(attrs).get('type', '').lower() == 'password':
            self.found = True


def source_url(raw: str) -> str:
    """P-STATION（101200）の台データオンラインURLを確認し、表記揺れを正規化する。"""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError('台データオンラインのURLがありません。')
    parts = urlsplit(raw)
    if parts.scheme != 'https' or parts.netloc != 'daidata.goraggio.com':
        raise ValueError('台データオンラインのURLではありません。')
    path = parts.path.rstrip('/') or '/'
    if path != f'/{HALL_ID}' and not path.startswith(f'/{HALL_ID}/'):
        raise ValueError('P-STATION（101200）のページではありません。')
    if path in EXCLUDED_PATHS:
        raise ValueError('データ以外の案内・規約ページは控えません。')
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit((parts.scheme, parts.netloc, path, query, ''))


def same_page(first, second) -> bool:
    """URLを文字列のまま比べず、正規化済みの出典URLで同一ページ判定を行う。"""
    try:
        return source_url(first) == source_url(second)
    except (TypeError, ValueError):
        return False


SNAPSHOT_JS = r'''(() => {
  const text = (document.body ? document.body.innerText : '').normalize('NFKC');
  if (!/P[\s－-]*STATION/i.test(text) || !/スロット館/.test(text) ||
      document.querySelector('input[type=password]')) return null;
  const start = location.href;
  const clone = document.documentElement.cloneNode(true);
  clone.querySelectorAll('script,noscript,iframe').forEach(el => el.remove());
  clone.querySelectorAll('input').forEach(el => {
    el.removeAttribute('value');
    el.removeAttribute('checked');
  });
  clone.querySelectorAll('textarea').forEach(el => { el.textContent = ''; });
  clone.querySelectorAll('[id^=database-]').forEach(el => el.remove());
  const images = Array.from(document.images)
    .filter(img => {
      const src = img.currentSrc || img.src || '';
      const sameOrigin = src.startsWith('https://daidata.goraggio.com/') || src.startsWith('data:');
      return sameOrigin && img.naturalWidth >= 100 && img.naturalHeight >= 80;
    })
    .slice(0, 100).map(img => {
      const result = {
        src: img.currentSrc || img.src,
        width: img.naturalWidth,
        height: img.naturalHeight,
        alt: img.alt || '',
      };
      if (!img.complete) { result.error = '読み込み未完了'; return result; }
      try {
        const canvas = document.createElement('canvas');
        canvas.width = img.naturalWidth; canvas.height = img.naturalHeight;
        canvas.getContext('2d').drawImage(img, 0, 0);
        result.png = canvas.toDataURL('image/png');
      } catch (_) { result.error = 'この画像は表示済みの画素を読み出せません'; }
      return result;
    });
  const canvases = Array.from(document.querySelectorAll('canvas')).slice(0, 100).map(canvas => {
    const meta = {id: canvas.id || '', className: canvas.className || '', width: canvas.width, height: canvas.height};
    try { return {...meta, png: canvas.toDataURL('image/png')}; }
    catch (_) { return {...meta, error: 'このcanvasは画素を読み出せません'}; }
  });
  return {url: start, title: document.title || '', html: clone.outerHTML, images, canvases};
})()'''


def enabled(data_dir) -> bool:
    flag = Path(data_dir) / 'daidata-samples.enabled'
    try:
        return flag.is_file() and -CLOCK_SLACK <= time.time() - flag.stat().st_mtime <= ENABLED_SECONDS
    except OSError:
        return False


def save_sample(data_dir, payload) -> Path | None:
    """表示済みのP-STATION資料だけをローカル保存。認証・規約ページや別サイトを拒否する。"""
    if not isinstance(payload, dict):
        return None
    try:
        normalized_url = source_url(payload.get('url'))
    except (TypeError, ValueError):
        return None
    html = payload.get('html')
    normalized = unicodedata.normalize('NFKC', html) if isinstance(html, str) else ''
    if (not isinstance(html, str)
            or 'スロット館' not in normalized or 'STATION' not in normalized.upper()):
        return None
    sensitive = _SensitiveInput()
    sensitive.feed(html)
    if sensitive.found:
        return None
    clean_payload = {**payload, 'normalized_url': normalized_url}
    body = json.dumps(clean_payload, ensure_ascii=False, allow_nan=False).encode('utf-8')
    if len(body) > MAX_BYTES:
        raise ValueError('資料が大きすぎるため保存を止めました。')
    folder = Path(data_dir) / 'daidata-samples'
    folder.mkdir(parents=True, exist_ok=True)
    existing = list(folder.glob('page-*.json'))
    if len(existing) >= MAX_SAMPLES or sum(p.stat().st_size for p in existing) + len(body) > MAX_TOTAL_BYTES:
        return None
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    path = folder / f'page-{stamp}-{uuid4().hex[:8]}.json'
    with path.open('xb') as stream:
        stream.write(body)
    return path


def collect(window, data_dir, log) -> Path | None:
    if not enabled(data_dir):
        return None
    try:
        before = window.get_current_url()
        try:
            source_url(before)
        except (TypeError, ValueError):
            return None
        payload = window.evaluate_js(SNAPSHOT_JS)
        if not isinstance(payload, dict):
            log.write('sample_skipped', reason='no_target_data')
            return None
        if not same_page(payload.get('url'), before) or not same_page(window.get_current_url(), before):
            log.write('sample_skipped', reason='page_changed')
            return None
        path = save_sample(data_dir, payload)
        if path:
            log.write('sample_saved', file=path.name,
                      images=len(payload.get('images', [])),
                      canvases=len(payload.get('canvases', [])))
            return path
        log.write('sample_skipped', reason='validation_or_limit')
        return None
    except Exception:  # noqa: BLE001 - 読み取り失敗で表示を壊さない。例外本文にURL等を出さない
        log.write('sample_failed')
        return None
