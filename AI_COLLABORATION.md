# database AI共同作業メモ

## この記録の使い方（自動分割・目次運用）

- 今月（2026年12月）の直近記録だけをこのファイルに、日付の古い順で置く。新しい記録は**末尾に足す**（上へ差し込まない）。
- 月が替わったとき、またはこのファイルが **約500KB** を超えたときは、`python tools/split_ai_collaboration.py --auto` で前月分・確定済み前半旬（10日区切り）を `ai_collaboration/` へ本文無改変で移動し、全見出し目次 `ai_collaboration/INDEX.md` を自動更新する。
- 今も効いている決まり・長期の予定は `AGENTS.md` が正で、過去の記録と食い違うときは `AGENTS.md` に従う。
<!-- ARCHIVE_LIST_START -->
- 過去の記録一覧（全見出しの検索用目次：[ai_collaboration/INDEX.md](ai_collaboration/INDEX.md)）：
  - [2026-09](ai_collaboration/2026-09.md)
  - [2026-10-01_15](ai_collaboration/2026-10-01_15.md)
  - [2026-10-16_31](ai_collaboration/2026-10-16_31.md)
  - [2026-11-01_10](ai_collaboration/2026-11-01_10.md)
  - [2026-11-11_20](ai_collaboration/2026-11-11_20.md)
  - [2026-11-21_30](ai_collaboration/2026-11-21_30.md)
  - [2026-12-01_10](ai_collaboration/2026-12-01_10.md)
  - [最初の全体メモ（2026-09）](ai_collaboration/overview-2026-09.md)
<!-- ARCHIVE_LIST_END -->

## いま生きている引き継ぎ（未公開・未送信・確認待ち）

- 月替わりや旬替わりで過去記録を `ai_collaboration/` へ移しても見落とさないよう、直近の未完了事項だけを短く置き、完了したら消す（恒久ルール・長期の期日は `AGENTS.md` が正）。
- **12/23 の点検の直し（Claude、末尾「2026-12-23 午後」「2026-12-23 夕方」）**：依頼文1〜5、利用者が選んだ4件、公開、片付けまで済み。**PCアプリを `database/start.cmd` で開き直すまで、PCの直しは効かない（イベント学習は 12/28 23:30 まで）。** 次の取り込みと、次にPCアプリを閉じたあとに見るもの：`ports.log` の DNS の本数（報告書の指摘12の表と比べる）、`output-runs.jsonl` の `unchanged`。
- **12/23 夜のクラウドの直し11件（Claude、末尾「2026-12-23 夜 Claude（クラウド）」）**：12/24 に main へ取り込み、このPCの全体ゲートは ALL PASSED、CI（`54bf19d`）も成功。PCアプリは 12/24 1:03 に開かれ、PCの直しは効いている。**閲覧ページ（8、`c1091d7`）・共有カレンダー（9、`ea03124`）は 12/24 朝に公開済み。APK（5・8）は未更新（利用者の指示待ち）。** 残りの確認は、同じ節の「PC側の結果」。
- **12/24 夜〜12/25 朝のクラウドの直しと追加（Claude、末尾の「2026-12-24 夜」「2026-12-25 朝」「2026-12-25 カレンダーを上へ」の Claude（クラウド）と、「2026-12-25 昼」の2つの節）**：12/25 に main へ取り込み、CI（`1604e03`）も成功。閲覧ページ（`002924c`、source `972d1fc`）は公開済み。共有カレンダーは 12/25 13:02 に、候補のボタンを上へ戻した版（`aae11f6`、source `649d20b`、版 `22bcc6fc8d19`）を公開した（末尾）。PCアプリは 12/25 12:36 に版 `04c6603` で開いた。**iPhone の実機での確認は済み（12/25 13:31 利用者「実機での確認もおわりね」。共有カレンダーの話の中での報告で、閲覧ページも見たかは聞いていない）。残り：12/26 以降に差枚の無い日が出たら、4画面（PC・閲覧ページ・共有カレンダー・Android）の表示を見る。APKは未更新（利用者の指示待ち）。**
- **12/7 夜の直し（Claude、末尾「2026-12-07 夜 Claude（Opus 5.5）：洗い出しの1〜9の直し」）**：PCアプリを `database/start.cmd` で起動し直すまで効かない。起動し直したあとの朝に、一括取り込みが前の営業日で開くこと・`errors.log` に日付の不一致が出ないことを見る。Google の閲覧用スクリプト2本は貼り替え済み（利用者の報告）。閲覧ページ・共有カレンダーの 12/6 に「データが無い台」の行が出るかは未確認。
- **Googleスクリプトの貼り替え**（12/8）：手順は `GOOGLE_SCRIPTS.md`（どのAIでも同じ手順。Claude in Chrome は Chrome の「dev」プロフィール〔12/17 利用者の指定〕、Apps Script は `/u/1/`）。`AGENTS.md` にも節を足した。
- **担当1（Codex）**：`AGENTS.md` の予定2行（DeepSearch の前向き検証 2027-04-08以降・分割ツールの運用）は利用者の確認待ち。
- **担当8（段階B）**：B0〜B5 は公開済み。12/17 0:44 の iPhone の診断で B0〜B4 一致（B5 の一致の行は未確認）。次は B6 だが、**予定表の B6 の対象（`next_day_backtest.dart`・`focus_validation.dart`）は閲覧ページで使われていない**と 12/17 昼に分かった（末尾「2026-12-17 昼 改善点の洗い出しと小さな直し」）。B6 は 12/17 昼に利用者が6画面の照合に決め直し、同日に答え合わせ・新規予測の照合を公開（`6056f67`。ほか4画面は B0・B1・B4 で確かめ済み）。iPhone での一致は未確認。次は B2〜B6 の画面の切り替えを B7 と一緒に。期限は 2027-01-05ごろ。
- **iPhone で見るもの（利用者）**：共有カレンダーの帯の直し（12/6）、幸町のバラエティ週表の自動作成（12/1、12/7 の週から）。
- 12/5〜12/6 の済んだ項目（担当2〜7、取り込み窓の記録 A・ポートの見張り B、イベント別自動学習の初回）は 12/7 夕方の洗い出しの「前回…の状態」の表で確かめたので、ここから外した。

### 2026-12-11 Claude（Opus 5.5）：名掛丁のレビュー15件（Codex）の再確認・担当分け・利用者の決定

- 経緯：Codex が `0281dd4..dc9d53a` をレビューし15件を指摘。利用者の依頼で Claude が取りまとめ、Claude の確認役3つ（読み取り専用）・Gemini・Codex が担当分を再確認した。15件とも取り下げなし（#3・#7・#10 はコード上の条件で確認、ほかは合成データで再現）。本番の記録DBは predictions・state のキーだけ数え、outcomes・decisions は開いていない。
- Codex は使用上限に達したため、Codex の担当分は Claude が引き継いだ（利用者「codex分はclaudeがお願いします」）。
- **担当と順番**
  - Gemini：#1（iPhone閲覧ページの店の画面のボタンが `?file=daily-learning` だけを読み、名掛丁が出ない）→ #12（v2 の中身を表示側と同じ検査に通す）→ #13（日次学習の対象店が無い共有ページ）→ #11・#14・#15 の閲覧用スクリプト側（`daily_learning_projection.js` を1回で直す）。
  - Claude：#4（残った区分の印で別の区分を覚える）→ #2（書き出しの `LIMIT 93`。12/12 から最古の日が欠け始める）＋#14 の書き出し側の検査 → #7（名掛丁の一括窓が `other`）→ #3（店ごとの待ち）→ #9（名掛丁の判定失敗で既存店の切り戻しが止まる）→ #6（U と C で空の表のキーが違う）→ #5（区分の一覧が空のときの開き直し）→ #8（店のない古いキー）・#10（初回予測と開始日が別取引）・#15 の PC 側。
- **利用者の決定（12/11）**
  - #3：案A。書き込み先の店が分かる窓（一括の窓。台帳の `store`）だけ店ごとに待つ。単独の窓・起動予約・台帳が読めないなど店が分からないときは今までどおり原本の単位で全部待つ。同じ店の保存の子プロセスが残る間は待ち、待ちが解けたら原本の更新時刻が同じでも判定し直す。イベント別候補は原本の単位で待つまま。#7 を先に直す。
  - #5：開き直しは1窓で最大3回（1回でサイトへのアクセスが2ページ増える）。超えたら利用者に区分を押してもらう待ち。
  - #11：案1。出力を分けず、`daily_learning_projection.js` で知らない店の組を止めずに読み飛ばす（古い読み方は3店、v2 は4店の許可リスト）。知らない店の組は、オブジェクトで store が空でない文字列なら中身を見ずに読み飛ばす（Gemini の選択肢A）。組の形が壊れているとき・許可リストの店の組が壊れているときはエラー。
  - #1：部品の試験に加え、ビルドした閲覧ページを実ブラウザで動かし、実際のボタンから v2→今までの順に読むことを確かめる試験も足す。`viewer_main.dart` の `load:` は消さない（消すと Android 用の歯車が出る、`daily_learning_page.dart:354`）。
  - #12：選択肢A。表示側と同じ検査に不合格の v2 は今までの読み方へ戻る。正常な `days:[]` は戻らない。
  - #13：案1。ボタンは残し、押すと「この共有ページには日次学習の対象店舗がありません」と出す。
  - #14：選択肢A。出力は1本のまま。閲覧用スクリプトは許可リストで外したあとに400組を検査。PC の書き出しで 4MiB を超えたら古い日から削って収め、記録に残す（配布済み Android にも 4MiB の上限がある、`daily_learning_transport_io.dart:50`）。
  - #15：選択肢A。古い形式の状況文から、決めた頭の文字（`ベガス名掛丁：`・`vegasnakakecho：`）と、読み飛ばした知らない店の `store：` で始まる節だけを外す。全店共通の文は残す。
- 回帰の条件：既存3店の groups・models・methods・start・adoption:{回}・方式の版・28日切り戻しを変えない。名掛丁の開始日・判定キー・有意水準 0.05/[e(e+1)]/3 を保つ。イベント学習・前向き検証・固定係数・BLIND/BLEND の対象は変えない。23:30 を過ぎた対象日の予測は作らない。
- ファイルの分け方：`database/` の PC 側（`daily_learning_runtime.py`・`app.py`・`browser_import.py` など）と `database/tests/`・`test_vegas_nakakecho.mjs` は Claude だけ。`database_android/lib/`・`share_viewer/`・`daily_learning_projection.js`・閲覧用 `.gs`・`test_daily_learning*.mjs`・`daily_learning_vegas_test.dart` は Gemini だけ。閲覧用スクリプト2本の貼り替えと公開は、Gemini の直しを取り込んだあとに Claude がまとめて行う（貼り替えはそのとき利用者に確認）。

### 2026-12-11 Gemini（Antigravity・クラウド）：名掛丁レビュー指摘の閲覧側修正（#1・#12・#13・#11・#14・#15）

- 依頼：上の「2026-12-11 Claude（Opus 5.5）：名掛丁のレビュー15件（Codex）の再確認・担当分け・利用者の決定」に基づき、Gemini 担当分（#1・#12・#13・#11・#14・#15 の閲覧ページ・共有カレンダー・閲覧用 Google スクリプト側）を実装・検証し、一時ブランチへ引き渡す。
- 基準コミット：`6ec2370`（`imakurudev-eng/database` `main`）。作業・送信ブランチ：`cloud/20261211-vegas-review-viewer`（`main` へ直接 push・PR 作成はしていない）。実装コミット：`f2db2c2`。
- 触っていない範囲：`database/` 配下すべて・`database_android/tool/test_vegas_nakakecho.mjs`（Claude 並行作業領域）、`database_android/pubspec.lock`（検証時のみ一時 `flutter pub get`・`assets/database_seed.json` 仮配置し、コミット前に元へ戻した）。対象サイトへ未接続、`journal.sqlite3` の `outcomes`・`decisions` は開いていない。
- 変更ファイル（10変更＋1新規）と方針：
  - **#1（iPhone 閲覧ページの普段の入口で名掛丁の候補が出ない）**：
    - `database_android/lib/viewer_main.dart`：店の画面の「日次学習・採用中の候補」ボタンは `load:` を渡したまま（消すと `daily_learning_page.dart:354` で Android 用の設定歯車が出る）にし、共通の `pickDailyDocument(() => _fetchShared(url, 'daily-learning-v2'), () => _fetchShared(url, 'daily-learning'))` を通すよう修正。テスト用に省略可能な `initialRemote`・`fetchShared` 引数を追加（本番既定 `null` で無影響）。`daily_learning_transport_web.dart` の `fetchSharedEvents` リテラル2か所は `test_daily_learning.mjs:192-194` の検査互換のため維持。
    - `database_android/test/daily_learning_vegas_test.dart`：`ViewerHome` の実際のボタン押下から、更新済みスクリプトで要求 `['daily-learning-v2']`・名掛丁 `525番` 表示・歯車非表示、古いスクリプトで要求 `['daily-learning-v2', 'daily-learning']`・長町南 `101番` 表示・歯車非表示を確認する Widget 試験2件を追加。
    - `database_android/tool/test_viewer_daily_learning_browser.mjs`（新規）：ビルドした `build/web`（`VIEWER_WEB_ROOT`）を Playwright で開き、`daily_learning_projection.js` の実射影関数を通した応答で、実ボタン押下から v2 優先（名掛丁 `525番`・全角機種名）・旧スクリプト戻り（長町南 `101番`）・歯車非表示を検証。
  - **#12（v2 の返事を表示側と同じ検査に通す・選択肢A）**：
    - `database_android/lib/daily_learning_fallback.dart`・`database_android/lib/daily_learning_page.dart`：Flutter 非依存の `dailyStoreNames` と `parseDailyLearning` を `daily_learning_fallback.dart` へ移して `daily_learning_page.dart` から `export` し循環 import を回避。`pickDailyDocument` が `parseDailyLearning(text)` を通し、不合格（エラー応答・空文字・非 JSON・`version: 2`・`days`/`status`/`updated_at` 欠損・組の不正）は今までの読み方へ戻り、正常な `days: []` は戻らないようにした。
    - `share_viewer/daily_learning.mjs`：Dart の `parseDailyLearning` と同水準の `validateDailyLearning`（`g.store` は空でない文字列まで）を追加し、`loadDailyLearning` と `dailyView` の両方で使用。不合格の v2 は `?file=daily-learning` へ戻り、正常な `days: []` は戻らない。
    - 既存の簡易ダミー（`daily_learning_vegas_test.dart:43`・`test_daily_learning.mjs:217-225`）を正常な fixture へ修正し、Dart・JS 両方に全ケースの回帰試験を追加。
  - **#13（日次学習の対象店が無い共有ページ・案1）**：
    - `share_viewer/daily_learning.mjs`：`openDailyLearning` で `load()` の前に `validStores` を判定し、0 件なら `load()`・`loadExtra()` を呼ばずに「この共有ページには日次学習の対象店舗がありません。」を表示して止める。対象店があるときは `validStores` のみを選択肢にし、`Object.keys(DAILY_STORE_NAMES)` への逃げ道を削除。ボタン（`share_viewer/app.mjs`）は残した。
    - `database_android/tool/test_daily_learning.mjs`（5スロのみ／幸町＋5スロ）と `database_android/tool/test_daily_learning_browser.mjs`（5スロのみの共有ページ実ブラウザ試験）を追加。
  - **#11（案1・選択肢A）・#14（選択肢A）・#15（選択肢A）**：
    - `database_android/tool/daily_learning_projection.js`：
      - #11：組がオブジェクトでない・`store` が空でない文字列でないときはエラー。許可リスト（古い読み方は旧3店、v2 は4店）外の店の組は中身を見ずに読み飛ばし、許可リスト内の組は従来どおり厳密検査。
      - #14：外す前は暴走防止の上限 1,200 組（`DAILY_LEARNING_MAX_RAW_GROUPS`）、許可リストで外したあとに 400 組（`DAILY_LEARNING_MAX_GROUPS`）を検査。4 MiB 上限は維持。
      - #15：`filterDailyStatus` を追加し、古い形式は `ベガス名掛丁：`・`vegasnakakecho：` と読み飛ばした未知店舗の `store：` 節だけを外し（全部外れたら `''`）、v2 は名掛丁の節を残して未知店舗の節だけを外す。同期失敗・全体エラーなど全店共通の文は残す。
    - `node database_android/tool/build_daily_learning.mjs` で閲覧用 `.gs` 2本を再生成し、`build_daily_learning.mjs --check`・`build_event_history_share.mjs --check`・`build_event_candidates.mjs --check` を確認。改行そろえ SHA-256 先頭12文字：`viewer_drive_script.gs`=`0c546c4325a9`、`viewer_drive_script_readonly.gs`=`e31a53c7b017`。
    - `database_android/tool/test_daily_learning.mjs`：`210-213` 行を新仕様へ更新し、#11（4店＋知らない5店目・壊れた組）・#14（旧店1＋名掛丁400／旧店1＋未知店400／1,201組）・#15（節の除外・旧3店分類への適合・空文字）を追加。
- 確認の表（クラウド VM：Flutter 3.50.0、Node 22、Playwright＋`/usr/bin/google-chrome`）：

| 要件 | 結果 | 証拠 |
|---|---|---|
| #1 iPhone 閲覧ページの普段の入口で v2→今までの順・名掛丁表示・歯車非表示 | 済（試験・実ビルドブラウザ） | `flutter test --no-pub test/daily_learning_vegas_test.dart` 5件 OK、`test_daily_learning.mjs`（`daily-learning-v2` 疎通）、`flutter build web` → `stage_viewer.py` → `test_viewer_daily_learning_browser.mjs` 1件 OK |
| #12 表示側と同じ検査に通し、不合格は戻り・`days: []` は戻らない（Dart・JS） | 済（試験） | `daily_learning_vegas_test.dart`・`test_daily_learning.mjs`（エラー応答・空文字・非 JSON・`version: 2`・各項目欠損・組不正・`days: []`） |
| #13 対象店が無い共有ページ（5スロのみ）は `load` を呼ばず案内のみ、対象店ありはその店だけ | 済（試験・実ブラウザ） | `test_daily_learning.mjs`（5スロのみ・幸町＋5スロ）、`test_daily_learning_browser.mjs`（`SHARE_WEB_ROOT` ステージ含む 1件 OK） |
| #11・#14・#15 閲覧用スクリプト射影と `.gs` 2本再生成・整合 | 済（試験） | `build_daily_learning.mjs --check`・`build_event_history_share.mjs --check`・`build_event_candidates.mjs --check` OK、`test_daily_learning.mjs` 13件・`test_viewer_drive_script*.mjs` 26件・`test_event_candidates.mjs` 9件・`test_share_viewer.mjs` 46件＝計 94件 OK |
| 既存3店の表示・共有カレンダー・閲覧ページの回帰なし | 済（試験） | `flutter analyze --no-pub --no-fatal-infos` エラー/警告 0件（SDK 3.50.0 の info のみ）、`flutter test --no-pub -j 4` 972件 OK、`test_vegas_nakakecho.mjs` 5件・`test_share_viewer_browser.mjs` 1件・`test_viewer_built_drive.mjs` 1件・`test_viewer_shared_calendar_browser.mjs` 1件 OK |
| CI 版 Flutter 3.47.1（`--enforce-lockfile`）と全体ゲート | 未確認 | クラウド VM は Flutter 3.50.0。PC 側で `main` マージ後に `check_before_build.sh` を実行 |
| Google スクリプト2本の貼り替え・Web 公開・実機確認 | 未実施・未確認 | クラウド作業のため未実施。PC 側で Claude が取り込み後に利用者の許可を得て実施（APK は指示待ちで未作成） |

- 配布・反映状態：
  - ソース push：`imakurudev-eng/database` の `cloud/20261211-vegas-review-viewer` のみ（`main` 未変更）。
  - Web 公開：`database-viewer`・`database-share` とも未公開。
  - Google スクリプト：`viewer_drive_script.gs`（sha12 `0c546c4325a9`）・`viewer_drive_script_readonly.gs`（sha12 `e31a53c7b017`）とも未貼り替え。
  - Android APK：未更新（利用者の指示待ち）。
- PC 側引き継ぎ手順：
  1. `git fetch origin cloud/20261211-vegas-review-viewer` で取得し、Claude の PC 側修正と合わせて `main` へ取り込む（ファイル重複なし）。
  2. PC 側で `bash database_android/tool/check_before_build.sh`（Flutter 3.47.1 `--enforce-lockfile`・新設 `test_viewer_daily_learning_browser.mjs` 含む全体ゲート）を実行し `ALL PASSED` を確認する。
  3. 利用者の許可を得て閲覧用 Apps Script 2本を貼り替え（新バージョンデプロイ、手順は `GOOGLE_SCRIPTS.md`）、`stage_viewer.py`・`stage_share_viewer.py` で `database-viewer`・`database-share` を公開し、`python tools/push_ci.py` で正本 `main` へ1回で送信して一時ブランチを削除する。

## 2026-12-11 夜 Claude（Opus 5.5）：ベガス名掛丁のレビュー指摘 #2〜#10・#15 の PC 側の直しと、Gemini の閲覧側の取り込み

- 依頼：Codex のレビュー（`0281dd4..dc9d53a`、15件）のうち、Codex が使用上限に達したため Codex 担当分を Claude が受け持つ（利用者「codex分はclaudeがお願いします」）。決定は上の 12/11 の節のとおり（#3 案A、#5 開き直しは3回まで、#11 案1・選択肢A、#12〜#15 選択肢A・案1、利用者「おすすめで進めて」）。基準 `6ec2370`。
- 守った条件：対象サイトにはアクセスしない（コード・合成データ・合成DBだけで確認）。本番 `journal.sqlite3` の `outcomes`・`decisions` は開いていない（#2 の確認は `predictions` のキーだけ）。23:30 を過ぎた対象日の事前予測を後から作る案は採っていない。
- 変更（Claude、`c6d519d`）：
  - **#2・#14 閲覧用の書き出し**（`database/daily_learning_runtime.py`）：`export_keys` で新しい31日分の日付を選び、その日の全店のキーを出す（日の中は先行3店→名掛丁、店なしのキーも含む）。書き出しが 4,000,000 バイトを超える間は古い日から外し、状態の文に「閲覧用の大きさの上限を超えたため、古いn日分を書き出しから省きました」と出す。本番の予測キーだけで確かめ、新しい選び方は90キー・30日（最古 11/12）で、旧 `LIMIT 93` の結果から落ちるキーは無かった。
  - **#3 メルヘン一括の窓は店ごとに待つ（案A）**：`meruhen_bulk_registry.active_capture_stores()`（予約中なら None＝全体待ち）、`app.meruhen_held()`（単独のメルヘン窓・一括の起動中・読めない・知らない店があればメルヘン全体を待つ）。`daily_learning_runtime` は `held_store`・`partly_held`・`skip_as_sources` を足し、一部の店だけ待つときは他の店を保存し、待っている店の成績は書かない。一部待ちは2分の静かさ待ちをせず、待つ店の組が変わったときだけ判定し直す。イベント候補は従来どおりメルヘン全体で待つ。
  - **#4 区分を押した印**（`database/browser_import.py`）：印に押したリンク先（`href`）を持たせ、対象外を押したら消す。名掛丁のどのページでも1回読んだら消し、`rack_info_kt` 以外・リンク先の `kind_code` が違うときは覚えない。
  - **#5 空の機種一覧の開き直し**：取り込み前・取り込み中とも、「公開中の台データ情報はありません」なら区分を忘れて店のトップから開き直す（最大3回、表示「（n/3回目）」）。3回で止めて利用者に区分を押してもらう。
  - **#6** 名掛丁の空の表の覚え（`empty_table_link`）は `kind_code` を `*` にそろえる（他の店の値は変わらない）。
  - **#7** `CaptureWindowTracker.add` が一括の窓の `source`・`store` を持つ。
  - **#8** 先行3店の採用判定は店なしのキーの成績も待つ（`pending_stores`）。
  - **#9** 先行3店の採用・名掛丁の採用・取り消しを別々に動かし、1つが失敗しても残りを動かしてから最初の失敗を出す。
  - **#10** 学習の開始日は、最初の予測と同じトランザクションで保存する（`Journal.freeze(start=...)`。無ければ既存の最古の予測日から補う）。
  - **#15** 原本の名前を「メルヘン（長町南・幸町・ベガス名掛丁）」に。
  - 文書：`DAILY_LEARNING.md`（待ち）・`DAILY_LEARNING_OPERATION.md`（店ごとに待つ）・`daily_learning_ui.py`（名掛丁の開始日の説明）。
- Gemini の閲覧側（`f2db2c2`・`9817f6f`、#1・#11〜#15）を `035759e` で取り込んだ（ぶつかりなし）。閲覧用スクリプトの改行そろえ sha12 は Gemini の報告と一致（`viewer_drive_script.gs`=`0c546c4325a9`、`viewer_drive_script_readonly.gs`=`e31a53c7b017`）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| #2・#14 全店31日・4MB以下 | 済（試験） | `test_daily_learning_vegas.py` `ExportDaysTests` 2件 |
| #3 店ごとの待ち | 済（試験） | `test_daily_learning_schedule.py` `StoreHoldTest` 4件、`test_vegas_nakakecho.py` `VegasCaptureWaitTests` 3件、`test_meruhen_review.py`・`test_event_candidates.py` 更新 |
| #4 印は押したリンクと結び付き1回だけ | 済（試験・合成ページの実ブラウザ） | `test_vegas_nakakecho.py`、`test_vegas_nakakecho.mjs`（全通信を合成ページへ）|
| #4 実サイトの対象が `<a href>` か JS 移動か | 未確認 | AI はサイトにアクセスしない。利用者の次の取り込みで確かめる |
| #5・#6 | 済（試験） | `VegasKindRetryTests` 3件 |
| #8・#9・#10 | 済（試験） | `ReviewFixTests` 4件 |
| #15 | 済（試験） | `test_daily_status.py` |
| 1回目の全体ゲート（Claude の変更だけ） | 済 | `check_before_build.sh` ALL PASSED：PC 1635件、UTC 31件、Flutter 970件、analyze OK、JS・画面試験すべて OK |
| 2回目の全体ゲート（Gemini 取り込み後 `035759e`） | 済 | `check_before_build.sh` ALL PASSED：PC 1635件、UTC 31件、Flutter 972件（Flutter 3.47.1、`--enforce-lockfile`）、analyze OK、JS・画面試験 116項目 OK（新しい `test_viewer_daily_learning_browser` を含む） |
| 12/10〜11 に名掛丁へ違う区分のデータが保存されていないか | 未確認 | 機種名で確かめられる（次の作業） |

- 配布の状態：
  - ソース：`0c52afa` を `tools/push_ci.py` で正本（`imakurudev-eng/database`）へ送った（日本時間 12/11 08:41）。一時ブランチ `cloud/20261211-vegas-review-viewer` は送信後に消した。CI：[48674884047](https://github.com/imakurudev-eng/database/actions/runs/48674884047) 成功（full・pc ubuntu・pc windows すべて success）。
  - 閲覧用 Google スクリプト2本（利用者が Chrome でプロジェクト一覧を開いて貼り替えを依頼。手順は `GOOGLE_SCRIPTS.md`）：
    - 自分用閲覧のApps Script：前の中身は `793272618ffc`（前回 `dc9d53a` の版）と一致。`0c52afa` の版を貼り、貼ったあと `0c546c4325a9` で一致。保存し、既存のデプロイを新バージョンで更新して**バージョン34**（12/11 8:43）。
    - 読み取り専用スクリプト：前の中身は `928c590ef3b8` と一致。貼ったあと `e31a53c7b017` で一致。**バージョン27**（12/11 8:44）。
    - どちらも「新しいデプロイ」は使っておらず URL は同じ。`appsscript.json` は触っていない。クリップボードは空にし、タブは閉じた。
  - 閲覧ページ：`flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/`（MSYS_NO_PATHCONV=1）→ `stage_viewer.py`（記録の文字 90 種で確認・該当なし）→ `database-viewer` `63f3b04`（中身の変更は `main.dart.js` だけ）。
  - 共有カレンダー：`stage_share_viewer.py`（版 `a470ddd576c7`・20ファイル）→ 2回目のゲートの `share` ステージと一致 → `database-share` `ee86a5d`（9ファイル）。
  - Android APK：未更新（利用者の指示待ち）。
  - 実機（iPhone）での表示：未確認。

## 2026-12-11 朝 Claude（Opus 5.5）：大当たり0回でも500G以上の台はグラフを取る

- 依頼：利用者が iPhone の閲覧ページで、名掛丁 12/10 の L押忍!番長番付 6台が BB・RB とも0（G数 4,740〜7,673）で「大当たり0回（グラフ省略）」になっている画面を送り、「おそらく番長番付は信号が上がらないらしい。500g以上回ってたらグラフも取り込んでください」。
- 原因：2026-09-29 からの決まり（v12）で、BB+RB が0の台はグラフを取らない（`core.graph_done`・Android `SlotRecord.graphDone`）。信号が上がらない機種は回っていても0回になるため、グラフが取れなかった。
- 変更：
  - `database/core.py`：`no_hit_graph_wanted(row)`（0回でも `games >= 500` かつ日付が 2026-12-10 以降なら取る）を足し、`graph_done` がそれを使う。機種一覧の印（済 n/m）・次の台・日の完了・一括取り込みの済みの判定は、すべて `graph_done` を通るので一緒に変わる。
  - `database/browser_import.py`：表を保存したときの「大当たり0回のn台はグラフを省略します。」は、本当に省く台だけを数える。
  - Android `database_android/lib/models.dart`（`noHitGraphWanted`・`graphDone`）・`web_import_page.dart`（同じ文の数え方）：PC と同じ規則。P’s CUBE の保存の行は今までどおり。
- 変えていないもの：採点と日次学習。グラフが取れていない間は今までどおり「大当たり0回でグラフ省略：終点・維持は0点」、日次学習も非プラス（`no_hits`）。グラフが取れた台は、当たりのある台と同じくグラフで採点する（もとからの動き）。
- 12/9 以前の日は変えない（済んだ日を未取り込みに戻さない。サイトにもう無い日を「途中」と出し続けないため）。
- サイトへのアクセスの増え方（保存済みのデータで数えた。11/11〜12/10）：0回かつ500G以上の台は、長町南 10台/30日（1日約0.3台）、幸町 19台/30日（約0.6台）、名掛丁 10台/1日（12/10。番長番付5台など）。1日に増えるグラフのページは約11で、ほとんど名掛丁。
- 既存の試験1件を直した：`test_meruhen_bulk.py` の `test_verified_list_can_include_an_explicit_no_racks_observation_from_this_run` は、「済んだ台」として0回・ちょうど500Gの台（日付は直近）を置いていたため、新しい決まりで未取り込みになり落ちた。試験の意図（済んだ台がある）を保つため 499G にした。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 0回でも500G以上（12/10以降）は未取り込みとして数え、次の台・機種の印・日の完了に出る（PC） | 済（試験） | `test_vegas_nakakecho.py` `NoHitGraphTests` 5件（500/499G・12/9以前・採点不変・機種の進み具合と日の完了・保存の文） |
| 同じ（Android・閲覧ページ共通の Dart） | 済（試験） | `next_ungraphed_test.dart`「大当たり0回でも500G以上の台はグラフを取る」 |
| 回帰なし | 済 | PC 全試験 1640件（直す前は上の1件が失敗→直して `test_meruhen_bulk.py` 42件 OK）、`flutter analyze --no-pub --no-fatal-infos` OK（info のみ）、`flutter test --no-pub` 973件 OK |
| 実サイトで番長番付のグラフが取れるか・グラフの形 | 未確認 | AI はサイトにアクセスしない。利用者の次の取り込みで確かめる |
| Android APK | 未更新 | 利用者の指示待ち（Dart のソースだけ直した） |
- 配布：ソース `5cef375` を `push_ci.py` で正本へ送った（12/11 09:06）。CI [48678633978](https://github.com/imakurudev-eng/database/actions/runs/48678633978) 成功（full・pc ubuntu・pc windows）。閲覧ページを作り直して `database-viewer` `5572747`（`main.dart.js` だけ）。共有カレンダー・Google スクリプトは関係しないので変えていない。

## 2026-12-11 夕方 Gemini（Antigravity）：P-STATION公開取材レポートDeepSearch・イベントまとめ・共有カレンダー＆イベント別注目候補への考察反映

- 依頼：利用者「`https://p-town.dmm.com/shop_reports/576688` pstationの過去のイベント結果です。deepsearchしてイベントのまとめに使って、共有カレンダーなどの結果考察などに反映させてください」。反映範囲は着手前に確認し、利用者選択の「イベントまとめ文書（`STORE_EVENTS.md`）＋共有カレンダー参考メモ（`share_viewer/data.mjs`）＋イベント別注目候補（`database/event_candidates.py`・`database/event_learning.py` → PC生成 → GAS配信 → iPhone閲覧ページ＆共有カレンダー共通）」で実施（PCアプリ画面・Androidアプリは固定メモ欄なしのため対象外）。
- 基準コミット：正本 `imakurudev-eng/database` `2626f27`（日本時間 2026-12-11 17:04、`python3 tools/push_ci.py --dry-run` で両 `main` 一致を確認）。作業ブランチ：`cloud/20261211-pstation-event-notes`。
- データ保護・調査の前提と限界：
  - クラウド環境には原本DB・`journal.sqlite3` は存在せず未閲覧。進行中の前向き検証（`EVENT_DEEPSEARCH_PLAN_20261203.md` D1〜D4、`EVENT_RANGE_PLAN_20261112.md` R1〜R4、`pstation-forward-20261108` 等）の途中成績や判定ロジックには一切触れず、本番の採点・翌日候補・日次学習・Googleスクリプト・Dart本体・Android APK は未変更。
  - 起点URL `576688`（2026-12-11 スロセレ）は当日17〜18時の中間公開前。DMMぱちタウン（`p-town.dmm.com`）はクラウド環境からの直接ブラウザ接続が CloudFront により遮断（HTTP 403）されたため、各記事内の**データ表画像そのものは未読**。Google検索経由のDMMぱちタウン本文・掲載機種・公式企画解説、およびホールナビ・ペカセンの公開集計のみを一次情報として整理した（DMM公式「公約は一切なし」を明記し、AIによる公約推測は書かない）。
- 変更ファイルと方針（自分の変更9ファイルのみ）：
  1. `STORE_EVENTS.md`：利用者の説明・答え合わせ画像と明確に枠を分け、「公開取材レポートの記録（DMMぱちタウン・ホールナビ・ペカセン等、2026-12-11 調査）」セクションを追記（スロセレ・大和の神〔月読命/天照大御神/須佐之男命/火乃迦具土〕・超RePlay取材・ツキヌケ取材・終末への挑戦・COME BACK取材／CLIMAX／アルティメットスロット・全国結集取材・スロパチ来店取材(赤)・スロパチガール来店S の確認日・傾向・根拠・注意点）。
  2. `share_viewer/data.mjs`：`EVENT_TREND_CAVEAT` に「公開取材レポートの整理」「公約なし」を明記。`eventTrendNotes`（P-STATION）へ上記各取材の参考メモ（スロセレの金曜・17〜18時3機種時間差開示・全国実測447回-74枚の補足含む。終末への挑戦は `caution`、その他は `info`）と、`storeTrendGuide('pscube:c740601:20')` の更新を追加。イベント名無しの通常日・6の日（`[]`）や既存タグ名は維持。
  3. `database/event_learning.py`：`_GENERIC_EVENT_WORDS` へ新規取材の汎用語を追加（機種名一致R3の誤爆防止）し、`extract_event_keys` へ10種の正規化キー（`ev:yamato`・`ev:replay`・`ev:tsukinuke`・`ev:shumatsu`・`ev:comeback`・`ev:climax`・`ev:ultimate`・`ev:zenkoku`・`ev:slopachi_girl`・`ev:slopachi_raiten`）を追加。
  4. `database/event_candidates.py`：`_GENERIC_EVENT_WORDS` を統一し、`_build_pstation_entry` のスロセレ補足＋上記公開取材の参考セクションを追加。機種名併記回（例：`天照大御神(マイジャグ全)`、`ツキヌケ取材（北斗）`）は R3 機種名一致を最上位に出し公開レポ解説は `collapsed: True`。スロパチガール来店Sは物理3連番候補クラスタ（AT跨ぎ可・ジャグ跨ぎ除外）、大和の神・スロパチ来店取材は日次候補集中機種グループを参考抽出。全出力は `display_machine_name` 済み（半角カナ0）かつ `event_candidates_projection.js` 上限内。
  5. 試験4ファイル：`database_android/tool/test_share_viewer.mjs`・`database_android/tool/test_share_trend_notes_browser.mjs`・`database/tests/test_event_candidates.py`・`database/tests/test_event_learning.py` へ各取材の単体・誤爆防止・GAS射影互換・ブラウザ表示試験を追加。

| 要件 | 結果 | 証拠 |
|---|---|---|
| イベント関連 Python 単体試験（GAS射影互換・半角カナ0含む） | 済（126件 OK） | `cd database && TZ=Asia/Tokyo python3 -B -m unittest discover -s tests -p "test_event_*.py" -v`（126件・17.233秒 OK。新規 `test_pstation_public_report_events_and_gas_projection`・`test_pstation_public_report_event_keys_and_no_false_machine_match` 含む） |
| 共有カレンダー・イベント関連 非ブラウザ JS 単体試験 | 済（83件 OK） | `node --test database_android/tool/test_share_viewer.mjs database_android/tool/test_event_candidates.mjs database_android/tool/test_share_android_entry.mjs database_android/tool/test_event_history.mjs database_android/tool/test_event_history_shared.mjs database_android/tool/test_share_icon_assets.mjs`（83/83 PASS） |
| 共有カレンダー公開資材ステージング検証 | 済 | `python3 database_android/tool/stage_share_viewer.py /tmp/stage-share-20261211`（20ファイル、版 `fec9945f64b1`、記録の文字列・スクリプトID混入なし） |
| 追加したJSファイルの構文チェック | 済 | `node --check share_viewer/data.mjs`・`node --check database_android/tool/test_share_trend_notes_browser.mjs` 終了コード0 |
| Playwright ブラウザ画面試験（`test_share_trend_notes_browser.mjs` 等）・全体ゲート（`check_before_build.sh`） | 未確認 | クラウド環境に Node 用 `playwright` パッケージ未導入のため未実行。PC側ローカルAIで全体ゲートを実行して確認する |
| 正本 `main` 反映・共有カレンダー Web 公開（`database-share`）・PC版再起動 | 未実施 | クラウド引き渡しルールに従い `imakurudev-eng/database` の一時ブランチ `cloud/20261211-pstation-event-notes` へ送信（`main` 直接 push・PR 作成なし）。閲覧ページは未変更、共有カレンダーは未公開、APKは未更新（利用者の指示待ち） |

- 引き渡し先：`imakurudev-eng/database` ブランチ `cloud/20261211-pstation-event-notes`
- PC側ローカルAIでの次の手順：
  1. `git status` で別作業の混入が無いことを確認し、`git fetch origin cloud/20261211-pstation-event-notes` で取得して最新 `main` へ取り込む（`git merge --ff-only FETCH_HEAD`、進んでいれば `git merge`）。
  2. 全体ゲート（`bash database_android/tool/check_before_build.sh`）で `ALL PASSED`（`test_share_trend_notes_browser.mjs` 含む全JS画面試験・PC全試験・Flutter全試験）を確認し、結果を `AI_COLLABORATION.md` へ追記してコミット。
  3. `database_android/tool/stage_share_viewer.py` で `keyanbaitian6-cell/database-share` へ共有カレンダーを公開し、Pages 反映・公開URLでの表示確認を実施。
  4. `python tools/push_ci.py` で期間内の `main` へ1回送信し、送信後に `git push origin --delete cloud/20261211-pstation-event-notes` で一時ブランチを削除。
  5. 利用者が PC アプリ（`database/start.cmd`）を再起動すると、次回以降の `event-candidates.json` 生成から新規取材セクションが iPhone 閲覧ページ・共有カレンダーの両方へ反映される。


## 2026-12-11 夕方 Claude（PC）：Gemini の `cloud/20261211-pstation-event-notes` の取り込み・全体ゲート・共有カレンダー公開

- 依頼：利用者「Gemini（クラウド）が…作成した、P-STATION 公開取材レポートのイベントまとめ…の取り込みと公開をお願いします」（AGENTS.md のクラウド引き渡し手順どおり）。
- 取り込み：作業コピーの未コミット3ファイル（`meruhen_cloud_sync.gs`・`pscube_cloud_sync.gs`・`share_viewer/capture_health.mjs`）は改行コードだけの違いで中身の差なし（`git diff --stat` 空）、取り込む9ファイルとも重ならないことを確かめた。`git fetch origin cloud/20261211-pstation-event-notes` → `git merge --ff-only FETCH_HEAD` で `2626f27` → `8dd7d2f` に早送り。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 全体ゲート（`check_before_build.sh`、`8dd7d2f`） | 済（ALL PASSED） | PC全試験 1,642件 OK・UTCのイベント試験 OK・Flutter 973件 All tests passed・analyze OK・閲覧ページ作成と stage OK・共有ページ stage OK・JS試験 108本すべて OK（`test_share_trend_notes_browser` を含む。失敗・未実行 0） |
| 共有カレンダーの公開 | 済 | `stage_share_viewer.py` で版 `35baf8e48783`（20ファイル、記録の文字列・スクリプトID混入なし）。ゲートの `share` 段と `diff -r` で同一。`keyanbaitian6-cell/database-share` `9adc95a`（実際の差は `data.mjs` と版の文字だけの9ファイル）。Pages 48749118469 成功。公開先の `sw.js` が `35baf8e48783`、`data.mjs` に「公開取材」を確認。公開URLをヘッドレスで開いてエラー0 |
| 参考メモ・イベント別注目候補の実データでの表示 | 未確認 | 共有リンク付きのデータが要るため、AIは画面試験（合成データ）の範囲だけ確認。イベント別注目候補は PC アプリ（`database/start.cmd`）の再起動後、次の `event-candidates.json` 生成から閲覧ページ・共有カレンダーに出る |
| 閲覧ページ・APK・Googleスクリプト | 変更なし | 今回のコミットは関係しない（閲覧ページは公開し直していない。APKは利用者の指示待ち） |

- 送信：`python tools/push_ci.py` で正本へ（日本時間12/11は前半）。CIの結果と一時ブランチの削除は下に追記する。
- 送信の結果：`ebf28c2` を `push_ci.py` で正本へ送った（12/11 17:55）。CI [48749287879](https://github.com/imakurudev-eng/database/actions/runs/48749287879) 成功（full・pc ubuntu・pc windows）。一時ブランチ `cloud/20261211-pstation-event-notes` は送信後に削除した。

### 2026-12-13 Codex　database 全体の問題点と過去5回の点検の再確認

- 依頼は調査のみ。両mainを取得し、正本・手元 `23332ed82e344f6aed6b7b43dbefc71937f89fb2` が database-ci `5fb28c6` を含むことを確認。成果物は [優先順位と再現方法・過去分の状況表](DATABASE_REVIEW_20261213.md)。修正する項目は利用者が選ぶ。

| 要件 | 結果 | 証拠 |
|---|---|---|
| PC・Android・閲覧ページ・共有・GAS・CIの点検 | 済 | 高12件・中3件。Pythonのメモリ内処理とNode.jsの模擬実行で13件を再現、2件は推定。過去5回の状況を補足・内訳込み59行で照合 |
| 実際の発生・配布環境 | 未確認 | 実DB・対象サイト・日次学習の記録DB・評価日前の成績は未読。実機、実Drive、公開版、実際の発生頻度は未確認 |

- 変更は報告書とこの追記のみ。既存の同期GAS 2本と共有側の変更は対象外。全体ゲート・ビルド・同期・GAS貼り替え・公開・pushは行わず、ローカル記録まで。

### 2026-12-13 Gemini（Antigravity）：12月13日点検の優先5件を修正・回帰試験追加

- 依頼：利用者より、`DATABASE_REVIEW_20261213.md` の優先5件（①別名・同一台の二重計上、②閲覧ページの機種タイプ変更での別タブ新着消失、③当日入力・時刻不明イベントの段階2・3学習混入、④500G未満控えの機種コード誤認、⑤取り込み中店舗の途中データ採点固定）を修正し、各項目に修正前の再現条件を通す回帰試験を追加してローカルコミットまで実施。
- 基準コミット：両 `main` を取得し、正本 `imakurudev-eng/database` `23332ed82e344f6aed6b7b43dbefc71937f89fb2` が `keyanbaitian6-cell/database-ci` `5fb28c68767f97d105ce4679b857e645d41e7dda` を包含（左0・右151）すること、および手元 `HEAD` `9607d7d04370657a68f6d9546c3967d93e1cedab`（報告書コミット）に後続修正がないことを確認。作業前から改行差のみの `database_android/tool/meruhen_cloud_sync.gs`・`share_viewer/capture_health.mjs` には触れず保持した。
- 変更内容と方針（18ファイル＋本記録）：
  1. **同一台二重計上（`database/pscube_import.py`・`database_android/lib/pscube_store.dart`・`database_android/web/pscube/data.mjs`・`database_android/tool/pscube_cloud_sync.gs`・`share_viewer/data.mjs`）**：
     - 4系統すべての合流で `(store, rate, rack, day)` ごとに既存の記録一覧を保持し、正規記録は別表記の補完記録（`site777`・`anaslo`）を両順で置き換える規則に統一した。サイトセブン同士の23:30確定、アナスロ優先、`net_estimate` 移送を維持し、正規記録同士の別名衝突は自動削除せず保持する。
     - `pscube_cloud_sync.gs` は `node database_android/tool/build_pscube_cloud_sync.mjs` で生成元から再生成した。
     - 共有カレンダーの `share_viewer/data.mjs` `indexRecords` は重複・衝突キーを `[r.store, r.day, r.rack]` に改め、別名衝突の二重計上を防ぎ `conflict` として検出するようにした。
  2. **閲覧ページの機種タイプ変更競合（`database_android/web/pscube/viewer_bridge.mjs`・`database_android/web/index.html`・`database_android/lib/viewer_main.dart`）**：
     - `setPscubeType` を単一の IndexedDB `readwrite` 取引に改め、取引内で現在の `'data'` を読んで対象機種の `machine_type` のみ更新（`null` への未指定戻し含む）し、確定後の最新本文を返すようにした。`index.html` は返却本文で `remember(..., 'pscube')` を更新する。
     - `viewer_main.dart` `_editPscubeType` の冗長な `saveViewerData(text)` 再保存を除去し、返却された確定済み本文をそのまま画面反映するようにした（Drive 明示の `history_days` 置換削除は `save` → `write` → `mergeData` で維持）。
  3. **当日入力・時刻不明イベントの段階2・3学習除外（`database/event_candidates.py`・`database/event_learning.py`）**：
     - `parse_iso_time` で時刻欠落（日付のみ等）を弾きつつ、画面案内用の `all_ev_keys`（当日入力含む）と学習用の `learnable_ev_keys`（`require_prior_entry=True`：暦キー＋JST前日以前入力済みイベント名のみ）を分離。
     - 段階2（`rule_recorder`：通常ルール・`auto:ev_raw:*`・長町南 `nm:var_*`）は `learnable_ev_keys` に根拠があるもののみ記録（暦ベースは維持、当日入力・時刻不明・当日修正は除外）。
     - 段階3（`EventAwareBlindModel.fit_and_rank_many`・`update_and_prepare`）も画面表示用 `event_racks` と比較固定保存用 `shadow_*` を分離し、当日入力・時刻不明イベント名しかない非特定日は `model_predictions` を固定せず、暦特定日はイベント名を除いた特徴・キーで固定するようにした。
  4. **500G未満控えの機種コード対応付け（`database/event_candidates.py`）**：
     - `load_source_data` で `site777-absent.json` の同日機種名も補助読込し、`_reconstruct_pscube_floor` で `日付-low.json` の数字コードキーを同日出典URL（`mdc`）の保存機種名へ一意対応付け（旧形式の機種名キー互換も維持）。
     - 同日対応が不明・曖昧なコードは内部識別子 `_UNKNOWN_MODEL_PREFIX` として扱い、他機種への誤割り当て・設置3台への誤出力・コード数字の表示を防ぎ、並び表示では「機種未特定」とする。500G未満・数値なしの台に架空の0Gや差枚を作らず、並びの平均G数も記録のある台のみで算出するようにした。
  5. **取り込み中店舗の成熟採点保留（`database/event_learning.py`）**：
     - `record_mature_outcomes` に `active_stores` 引数を追加し、対象外店舗の段階2（`rule_outcomes`）・段階3（`model_outcomes`）成熟採点を保留。`update_and_prepare` でも `active_stores` で行を絞って渡し、他店舗は通常どおり処理しつつ、保留解除後にデータが揃ってから初回1回だけ採点・固定されるようにした。
- 保持した仕様・制約：サイトセブン取り込み間隔（3〜5秒）・500G未満除外・23:30確定・P’s CUBE 取り込み終了・8暦日成熟遅延・初回固定・実サイト／実Drive／運用中GAS／実DB／`journal.sqlite3`（`outcomes`・`decisions`）未接触をすべて維持。

| 要件 | 結果 | 証拠 |
|---|---|---|
| ①別名・同一台の両順合流（1台・+500枚）・既存優先規則・正規同士非自動削除・GAS一致・共有集計 | 済 | PC `test_site777_import.py` 11件 OK、Android `pscube_store_test.dart` 39件 OK、JS/GAS/共有 `test_site777_import.mjs`・`test_pscube_cloud_sync.mjs`・`test_share_viewer.mjs`・`test_viewer_parts.mjs` 含む11本 185/185 PASS（`pscube_cloud_sync.gs` と `buildCloudScript()` 一致確認） |
| ②単一 `readwrite` 取引での機種タイプ変更・2台目保持・未指定戻し・Drive置換削除維持・Dart再保存除去 | 済 | `test_pscube_data.mjs` 19/19 PASS（模擬IndexedDB単一取引・未指定戻し・Drive置換削除）、Flutter `pscube_viewer_test.dart` 含む全975件 All tests passed、`flutter analyze --no-pub --no-fatal-infos` エラー・警告0 |
| ③当日入力・時刻不明イベントの段階2・3学習除外（画面案内・暦ベース・JST0時境界/UTC・当日修正・8日遅延・初回固定） | 済 | `TZ=JST-9`（実測 `+0900`）で `test_event_learning.py` 17件 OK（`TestPriorEntryStrictLearningBoundaries` 3件追加） |
| ④`日付-low.json` 実形式（機種コード）の同日 `mdc` 対応付け・不明コード誤割当て防止・旧形式互換・架空数値なし | 済 | `TZ=JST-9` で `test_event_candidates.py` 24件 OK（`site777_session._remember_low` → `load_source_data` → `build_document` 通し試験2件追加） |
| ⑤取り込み中店舗の段階2・3採点保留と解除後の初回1回固定 | 済 | `TZ=JST-9` で `test_event_learning.py` `TestCapturingStoreOutcomeDeferral` OK（保留中1台→解除後4台→再実行） |
| 変更経路の広範囲回帰試験（PC・Flutter・非ブラウザJS） | 済 | PC `test_event_*.py`(132)・`test_site777_*.py`(152)・`test_pscube_*.py`(174)・`test_sqlite_fixture_cleanup.py`(1) 計459件 OK（`TZ=JST-9` 実測 `+0900`）、Flutter `flutter test --no-pub` 975件 OK・`flutter analyze --no-pub --no-fatal-infos` OK、非ブラウザJS 11本 185件 OK |
| Playwright ブラウザ画面試験・全体ゲート（`check_before_build.sh`）・PC全件（非関連含む） | 未確認 | この環境で Playwright モジュール未解決のためブラウザ画面試験（`*_browser.mjs`・`test_vegas_nakakecho.mjs` 等）と全体ゲートは未実施 |
| 既存データの重複整理・過去学習記録の再採点・配布（Web公開・GAS貼り替え・APK・push） | 未実施 | 依頼の制約どおり実DB・実Drive・運用GASは未変更、EXE/APK・Web公開・GAS貼り替え・push は利用者判断待ち |

- 既存データへの影響と次の判断事項：
  - **①既存保存データの重複**：今回の修正は今後の合流・復元時および共有集計時の衝突検出に効く。すでに `pscube.sqlite3` や Drive 日別原本に「別名の補完＋正規」が二重保存されている日がある場合、その調査・整理は別作業として判断が必要。
  - **③⑤既存の学習記録（`database/data/event-learning/state.sqlite3`）**：`rule_predictions`・`rule_outcomes`・`model_predictions`・`model_outcomes` は初回固定（`INSERT OR IGNORE`）のため、修正前に当日入力イベントや取り込み途中データで既に保存された過去行は自動削除・再採点されない（実ファイル未閲覧）。過去分を削除・再採点するかは別途判断が必要。
  - **反映・公開が必要な箇所**：PC版は `database/start.cmd` 再起動で反映（EXE 不要）。閲覧ページ（`database-viewer`）は①②のため再公開が必要、共有カレンダー（`database-share`）は①のため再公開が必要、P’s CUBE 同期用 GAS（`database_android/tool/pscube_cloud_sync.gs`）は①のため貼り替えが必要（`GOOGLE_SCRIPTS.md` 手順・既存デプロイ更新）。Android APK は①の取り込み側修正を含むが、指示待ち（未更新）。全体ゲート（`check_before_build.sh`）確認後に push・公開・GAS 貼り替えを判断。

### 2026-12-13 午前 Claude（PC）：Gemini の `59e1317`（点検の優先5件）の確認・全体ゲート・共有カレンダーのメルヘンの扱い

- 依頼：利用者が Gemini の引き継ぎ文を貼り、`59e1317` の差分確認・全体ゲート・記録・push・閲覧ページと共有カレンダーの公開・`pscube_cloud_sync.gs` の貼り替え（手順か可否の確認）を依頼。途中で利用者「メルヘンは今まで通りにして、P’s CUBEだけ変えて」「あとスクリプト変えておいて」（＝P-STATION 同期スクリプトの貼り替えを頼んだと受け取った）。
- 基準：手元 `main` `59e1317`（親 `9607d7d`）。`push_ci.py --dry-run` で正本・`database-ci` の両方を含むことを確認（送り先は正本、日本時間 12/13 は前半）。作業前からの `meruhen_cloud_sync.gs`・`share_viewer/capture_health.mjs` は改行だけの差（`git diff --stat` 空）なので触らず、コミットに入れない。
- 差分の確認（Claude が読んだ範囲）：PC `pscube_import.py`・閲覧 `data.mjs` の重複の解き方（台・日ごとに記録の一覧を持つ）、`viewer_bridge.mjs` の機種タイプ変更（1回の readwrite 取引の中で読んで書く）、`viewer_main.dart` の再保存の除去、共有 `indexRecords`。問題は見つからなかった（event_candidates・event_learning は試験の結果だけで判断）。
- **共有カレンダーのメルヘンの扱いを直した**：Gemini の版は共有 `indexRecords` の重複の鍵から機種名を外していた（全店）。保存済みのメルヘンの DB（`database.sqlite3` の `days`、読み取り専用）を数えると、同じ店・日・台番号に機種が2つある組が7つ（長町南 2026-09-15 の4台〔285〜287 など、頭文字D2nd と 戦国乙女5〕、幸町 2026-10-20 の3台〔1214・1242・1245〕）あり、Gemini の版ではこの2日が「衝突」になって日の集計が消える（`share_viewer/app.mjs` が衝突の日の `summaries` を消す）。利用者「メルヘンは今まで通りにして、P’s CUBEだけ変えて」で、店が `pscube:` のときだけ `[store, day, rack]`、メルヘンは今までどおり `[store, day, machine, rack]` にした（`share_viewer/data.mjs`）。試験 `test_share_viewer.mjs` に「メルヘンは同じ台番号に2機種あっても衝突にしない」を足した。P’s CUBE の保存（`pscube.sqlite3`、45,376件）には同じ店・貸玉・台・日の重複は0組だった（読み取り専用）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 全体ゲート（`59e1317` ＋共有 `data.mjs` の直し） | 済（ALL PASSED） | `check_before_build.sh`：PC 1,649件 OK、UTC のイベント試験 31件 OK、Flutter 975件 All tests passed、analyze OK（info のみ）、閲覧ページ作成・stage OK、共有ページ stage OK（版 `4908ea9a0dcc`・20ファイル。ゲートの `share/data.mjs` に今回の直しが入っていることを確認）、JS 試験 108本すべて OK（失敗・未実行 0） |
| 共有カレンダー：P’s CUBE は台番号で重複、メルヘンは今までどおり | 済 | `node tool/test_share_viewer.mjs` 失敗0（ゲートの中でも OK） |
| 既存の P’s CUBE 保存の別名重複 | 済（0組） | `pscube.sqlite3` を読み取り専用で数えた |
| `event-learning/state.sqlite3` の過去行（当日入力・取り込み途中で固定された行） | 未確認 | 開いていない。消す・採点し直すかは利用者の判断 |

- 送信・公開・Google スクリプトの貼り替えの結果は、この下に追記する。
- 送信：`03ae498`（`59e1317` と今回の直し・記録）を `python tools/push_ci.py` で正本へ送った（日本時間 12/13 10:49、`23332ed..03ae498`）。CI [49053108382](https://github.com/imakurudev-eng/database/actions/runs/49053108382) は記録の時点では実行中。
- 公開（`03ae498` から作成）：
  - 閲覧ページ：`flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/` → `stage_viewer.py`（記録の文字 90 種で確認・該当なし）→ `database-viewer` `ce7a695`（中身の差は `index.html`・`main.dart.js`・`pscube/data.mjs`・`pscube/viewer_bridge.mjs` の4ファイル）。Pages 49053260041 成功。
  - 共有カレンダー：`stage_share_viewer.py`（版 `4908ea9a0dcc`・20ファイル）→ ゲートの `share` 段と `diff -r` で同一 → `database-share` `b8b431d`（中身の差は `data.mjs` と版の文字の9ファイル）。Pages 49053264292 成功。
  - 実機（iPhone）での表示は未確認。
- P-STATION 同期スクリプト（`pscube_cloud_sync.gs`、「P-STATION自動同期のApps Script」）の貼り替え：**未実施**。利用者「あとスクリプト変えておいて」を受けて Claude in Chrome で行おうとしたが、拡張機能につながらなかった（Chrome を `--profile-directory=Default` で開き直して3回試し、応答なし）。次に貼るときの照合用：リポジトリの版の改行をそろえた SHA-256 先頭12文字は、新しい版 `59e1317`＝`2c09bf73f749`、前の版の候補 `c4bc9ca`＝`23cc4bead03b`・`7644536`＝`de6ba8740e9d`・`b1d1726`＝`700d9388e7e6`・`c9fd6ae`＝`9a229389309b`（どれもリポジトリの設定行〔`PSCUBE_FOLDER_ID = ''`・`PSCUBE_INCREMENTAL_VIEWER = false`・`PSCUBE_HISTORY_VIEWER = true`〕のまま計算。運用中の中身は設定行の値が違うので、比べるときは設定行をこの値に置き換えてから計算する）。貼るときは今の設定行の値を引き継ぐ（`GOOGLE_SCRIPTS.md`「設定のあるスクリプト」）。
- Android APK：未更新（利用者の指示待ち。①の取り込み側の直しを含む）。PC は次に `database/start.cmd` で起動したときから効く。
- **P-STATION 同期スクリプトの貼り替え（12/13 午前、利用者「chromeもひらいたよ。はりかえておいて」）**：Claude in Chrome（Default プロフィール、`/u/1/`）で「P-STATION自動同期のApps Script」を開いた。貼る前の中身は改行をそろえた SHA-256 で `de6ba8740e9d`＝`7644536` の版と完全一致（手での変更なし。設定行 `PSCUBE_FOLDER_ID`・`PSCUBE_INCREMENTAL_VIEWER`・`PSCUBE_HISTORY_VIEWER` もリポジトリと同じ値だったので、そのまま貼った）。`59e1317` の版（`c4bc9ca` の名掛丁の店名表示1か所も含む）を `ctrl+a`・`ctrl+v` で貼り、貼ったあと・保存後とも `2c09bf73f749` で一致。`ctrl+s` で保存。このプロジェクトにはデプロイが無い（「デプロイを管理」に「まだデプロイされていません」）。トリガーで動くので、次の実行から新しい版になる（手で実行はしていない）。クリップボードは空にし、タブは閉じた。上の「未実施」はこれで済み。

### 2026-12-13 午前 Claude（PC）：イベント学習の過去行への影響の点検（読み取り専用）

- 依頼：Gemini の引き継ぎの3番目（`59e1317` の③⑤より前に固定された行の影響）。利用者がこのセッションで行うよう指示。`database/data/event-learning/state.sqlite3`・`database.sqlite3`・`pscube.sqlite3` を `mode=ro`（`PRAGMA query_only=ON`）で開いた。書き込み・削除・再採点はしていない。日次学習の `journal.sqlite3` は開いていない。採点の表（`rule_outcomes`・`model_outcomes`）は鍵・日付・項目名だけ読み、成績の値は出していない。
- 記録の量：学習は 2026-12-06 から。`rule_predictions` 15、`model_predictions` 27、`rule_outcomes` 5、`model_outcomes` 3（採点済みは 12/6 の分だけ。12/13 02:26 に記録）。
- ③当日入力・時刻不明のイベント：イベント名から作った鍵（`ev:`・`ev_raw:`）を持つ予測は 25行（段階2 13・段階3 12）。本番と同じく共有イベントのファイルも読んだうえで（`load_source_data(sync_dir=…)`）、どれも前日までに入力済み（`entered_before_day` が真、`updated_at` 有り）だった。**直したあとの規則でも外れる行は0行**。保存時刻が対象日の当日だった4つ（12/6 の長町南 段階2 5行・段階3 1行、12/6 の P-STATION 段階3、12/11 の P-STATION `ps:slosele_group`）も、イベントは 11/29〜12/6 に入力済み。
- ⑤取り込み中の店の採点：採点済みの 12/6 の分（3店）は、12/6 のデータが 12/7 06:38〜08:16 に取り込み終わっていた（長町南 356台、幸町 532台、P-STATION 198台）。採点は 12/13 02:26 なので、**途中のデータで採点された行は0行**。
- **見つかったこと（③⑤とは別の形）**：予測を保存した時刻が、その店の前日分を取り込んでいる途中に重なった行が **4行** ある。どれも 12/7 07:17:01 に保存された行で、段階2 `nm:half_row` 長町南 12/7・12/8、段階3 長町南 12/8・幸町 12/8。そのとき 12/6 の分は長町南が 356台中 259台、幸町が 532台中 195台しか入っていなかった。`errors.log` には 07:03・07:15 にメルヘンの取り込み窓の日付違いがあり、PC で取り込んでいた最中と考えられる。それでも、この2店は取り込み中として外されていなかった（外されていればこの行は保存されない）。理由は記録から特定できない（窓をいったん閉じた、など）。⑤の直しも同じ判定（`open_sources()`）を使うので、この形は防げない。
  - この4行は**まだ採点されていない**。12/7 の分は基準日が 12/15 になる実行（12/14 の早い時間の見込み）で、12/8 の分はその翌日に採点され、段階2の重み・段階3の比較に1日分入る。
  - 選択肢：A 残す（影響は1日分。段階2は半減期90日・事前の回数8の重みの中の1回）／B 採点の前にこの4行だけ消す（その日の比較が無くなるだけ。消す前に DB を写しておく。利用者の許可が要る）／C 印を付けて採点から外す（コードを変える。重い）。
- 学習の途中結果を写した `day_cache`（568行）は中身の指紋で作り直されるので、対象にしていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| ③で外れるはずの過去行 | 済（0行） | 名前の鍵を持つ予測 25行を、共有イベント込みのイベント記録の `updated_at` で判定 |
| ⑤で外れるはずの過去の採点 | 済（0行） | 採点済み 8行（12/6）の元データの取り込み時刻が、採点時刻より前 |
| 取り込み途中のデータで保存された予測 | 済（4行・未採点） | 予測の保存時刻と各店の取り込み時刻（`captured_at`・`source_captured_at`）の重なり |
| 4行が取り込み中扱いでなかった理由 | 未確認 | 窓の開け閉めの記録が無い |
| 4行の扱い | 未決 | 利用者の判断待ち（12/14 の採点の前） |
- **4行を消した（12/13 11:07、利用者「写して4行消して」）**：先に `database/data/event-learning/state.pre-partial-capture-delete-20261213-110712.sqlite3` へ写した（SQLite のバックアップ機能。`integrity_check` ok、件数は元と同じ。このファイルは git に入れない）。そのあと1つの取引で、対象日・店・規則・保存時刻（`2026-12-07T07:17:01+09:00`）がそろう行だけを消した：`rule_predictions` の `2026-12-07|nagamachiminami|nm:half_row`・`2026-12-08|nagamachiminami|nm:half_row`、`model_predictions` の `2026-12-08|nagamachiminami`・`2026-12-08|saiwaichou`。どれも採点の行は無かった（確かめてから消した）。消したあとは `rule_predictions` 13・`model_predictions` 25・`rule_outcomes` 5・`model_outcomes` 3。予測は次の対象日の分だけ保存するので、12/7・12/8 の分が作り直されることはない。上の表の「4行の扱い」は「済（消した）」。

### 2026-12-15 朝 Claude（Opus 5.5）：P-STATIONの同期が「pscube-backup-auto.json が48MiB超え」で一部失敗→履歴方式では読まないようにした

- 依頼：利用者が P-STATION の Apps Script の実行ログ（12/15 6:59）を見せて「どうしようか」。ログ：「状態：一部失敗（ほかは反映済み）（2026-12-14T21:59:52Z）・履歴を日別に保存・0日更新」「取り込めないファイル：pscube-backup-auto.json（ファイルが48MiBを超えています。…）」。基準コミット `57aa594`。
- 原因（確認済み）：同期フォルダ `G:\マイドライブ\database共有\pscube-backup-auto.json`（PCが保存のたびに書く全期間の控え、`pscube_import._auto_backup`）が **51,004,888バイト**（12/15 6:31）で、上限48MiB（50,331,648バイト）を超えた。12/3 の点検（`DATABASE_REVIEW_20261203.md`）では約46MB。履歴方式の `vhPscube`（`database_android/tool/viewer_history_adapters.js`）が、PCの閲覧用 `pscube-viewer-drive.json`（8,337,391バイト・直近31日）に加えて、この控えも入力にしていた。
- 影響（直す前）：閲覧用の入力は読めていたので、閲覧ページ・共有カレンダーの直近の日は更新されていた（ログの「ほかは反映済み」）。届かなかったのは、31日より前の日の直し・新しい日の全点グラフ（閲覧ページはもともと16点に間引く）・診断の元数値（`net_capture.probe`、公開パーツには載せない）。控えは保存のたびに版が変わるので、毎回「一部失敗」になっていた。
- 利用者に案A（Googleが控えを読まない）・案B（PCが直近31日・全点グラフの別ファイルを書いて読む）・案C（何もしない）を示し、利用者「案Aで進めて」。
- 変更：`viewer_history_adapters.js` の `vhPscube` の入力から `pscube-backup-auto.json` を外した（`.filter(i => i.name !== 'pscube-backup-auto.json')`）。入力から外れると、`vhSync` が今ある入力に無いIDの失敗の記録（`pscubeCloudErrors`・`pscubeCloudFailed`）を消すので、ログの「取り込めないファイル」も次の同期で消える見込み。旧方式（`PSCUBE_HISTORY_VIEWER = false`）の全期間統合は変えていない。`node -e "import('./build_viewer_parts.mjs').then(m=>m.buildPartsFiles())"` で `pscube_cloud_sync.gs`・`meruhen_cloud_sync.gs`（同じ部品を同梱。メルヘンでは `vhPscube` は動かないので貼り替え不要）を作り直した。説明は `database_android/PSCUBE_CLOUD_SYNC.md` に追記。
- 残る制限（利用者に伝えた）：PCで31日より前の日を直した・足した分（アナスロの過去分など）は Google の日別原本へ届かない。必要になったら案B（直近の全点グラフのファイル）か、期間を分けた控えを検討する。PCの手動バックアップ `pscube-backup-pc-*.json` を同期フォルダに置くと、全期間で48MiBを超えて1回だけ「取り込めないファイル」になりうる（版が変わらなければ読み直さない）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 履歴方式で控えを読まない・48MiB超えでも失敗にしない・前の失敗の記録を消す・旧方式は読む | 済 | 新しい試験「P-STATION履歴：PCの全期間の控え（pscube-backup-auto.json）は48MiBを超えても読まず、前の失敗の記録も消す」。直す前の .gs では落ちることを確認 |
| 既存の履歴方式の試験（31日以前の保持・不正入力・診断の元数値・Drive時刻）が守る中身は保つ | 済 | 4件は、全期間の入力を今も読む手動バックアップの名前 `pscube-backup-pc-*.json` に付け替える形に直した（`pcFullAsManual`） |
| P’s CUBE 同期の試験 | 済 | `node --test test_pscube_cloud_sync.mjs` 51件 pass（`PYTHON` はプロジェクトの .venv） |
| 関係する試験（メルヘン同期・閲覧ページの部品・Drive スクリプト・共有の読み直し・名掛丁ほか11ファイル） | 済 | 152件中149件 pass、残る3件は playwright の場所の指定不足 → ゲートと同じ `NODE`・`PLAYWRIGHT_MODULE` で `test_share_history_reread_browser.mjs`・`test_vegas_nakakecho.mjs` 7件 pass |
| 全体ゲート | 未実施 | ビルド・公開をしないため（.gs と試験だけの変更） |
| Google への貼り替え | 済（利用者） | 12/15 7:09ごろ利用者が手で貼り替え。設定の行は動いていた版と同じ（`PSCUBE_FOLDER_ID = ''`・`PSCUBE_HISTORY_VIEWER = true`・`PSCUBE_INCREMENTAL_VIEWER = false`）なのでリポジトリの版（`2297611`、改行をそろえたSHA-256先頭 `ae9024083ba2`）をそのままクリップボードに入れて渡した。Google側の版のハッシュはAIは確かめていない |
| 実際の Google の次の同期で「取り込めないファイル」が消える | 済（利用者のログ） | 利用者が貼ったログ 7:09:15〜7:09:22：「状態：正常に完了（2026-12-14T22:09:20.729Z）・履歴を日別に保存・0日更新」、取り込めないファイルの行なし、差分出力0パーツ |

### 2026-12-15　Codex　メルヘン閲覧ページの「Googleドライブの更新」1回で重なる全履歴（調査のみ）

- 依頼は、全履歴の写しと保存後の照合を調べ、表示・採点・保存結果を保てる削減案を示すこと。公開記録（このファイルの12/13、閲覧ページ `ce7a695`）の元 [03ae498](https://github.com/imakurudev-eng/database/commit/03ae49864353e127fb1ccff2193b5d5fa2d9ada1) を別フォルダーに展開し、同じ版のソースで計測。公開中の配信物とのバイト比較は未確認。調査開始時の正本 `1910813` はCI側 `5fb28c6` を含む。Claudeの未コミット差分は含めていない。以下の行番号はこの公開元の `database_android/` から。

#### PCのChromiumでの合成データの値

- Windows、Chromium 151.0.7922.34、Node 26.13.1。例示用の種データと固定済みの依存関係を使用。`flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/` → `python tool/stage_viewer.py ../staged`。公開はしていない。
- 11月のB2と同じ108日×730件、旧78,840件・33,454,899文字。1日だけ20件追加。`SCENARIOS=changed1`、`WAIT_SCORES=1`、`FALLBACK_MS=120000`、`HEAP_LIMIT` を変えて `node tool/measure_viewer_update_peak.mjs ../staged <結果JSON> 1 108 730`。起動を含む。外部通信を遮断し、Googleは計測器の模擬応答。計測器単体はB2後に終了できる（同:147-166）。そこで `PLAYWRIGHT_MODULE` に実行時だけ監視を加え、診断の各段階を開発者ツール経由で読み、最後の1.5秒待ちをB5の結果が出るまで延長した。アプリと計測ファイルは変更なし。初回の370はWindowsのプロセス情報取得で失敗し集計外。
- **完走の境目は今回の試行では340超〜350 MiB以下**。340は初回に更新中に応答が途切れ、再試行でも120秒で更新未完了（原因は未確認）。350・360・370は各1回、すべてB0〜B5一致・保存78,860件、最終日750件、33,464,812文字。上限別のJSヒープ最大は順に342.9・345.7・348.9 MiB。上限なし1回は833.5 MiB、終了時の回収後69.1 MiB。上限はV8の旧世代の設定値で、総メモリではない。11月の340未完・370完走の範囲内（`ai_collaboration/2026-11-11_20.md:1630`）。試行が少なく、回収時期にも左右される。11月比の改善・悪化、iPhoneの値、Safariの停止原因はいずれも未確認。
- **別の1回で参照を直接確認。** 同じ合成データで、生成した `main.dart.js:57439`（更新直前）に旧本文33,454,899文字、同:57555・57575（B0とB5の直前）に旧表示 `k` 78,840件＋新表示 `m.d` 78,860件（別物）と受信本文 `j` 33,464,812文字が残っていた。`f.c` の保存本文も同じ値で1本として数えた。`h` はnull。起動本文がB5まで残るかは未確認。デバッガーありの値は上限比較に使っていない。本文の取得は起動1回・履歴保護1回・要約1回・B0で1回、保存は1回（`web/index.html:170,180,447,483,405`）。

#### どこで何組が重なるか

以下は通常の起動直後・日別部品あり・要約成功・共有イベント差分なし。文字列、行オブジェクト、表示用の全記録（ViewerData）を別々に数えた。参照だけの配列・辞書は行の複製に数えず、日別文字列は合計で全履歴相当なら1組とした。各行は別の時点で、足し算はできない。ブラウザー内部の保存用コピー・回収前のごみは含めない。

| 場面 | 同時に参照し得る全履歴と根拠 |
|---|---|
| 起動 | 旧本文1＋解析した旧行1組＋旧表示1組。起動関数は表示後も更新完了を待つ（`lib/viewer_main.dart:237-269`、`lib/viewer_data.dart:87,109-167`）。以下ではこの旧本文が残る場合は別途＋1。手動更新では起動の持ち越しはない。 |
| 版確認と履歴の保護 | 同版なら本体取得なし。新版は旧表示1＋旧本文の再読1。Blobに変換する瞬間にバイト列1組もでき、元の変数はnullにする。日付取得は1件ずつ。日別側も全日を順に開く（`web/index.html:178-190,294-304`、`tool/viewer_parts_client.js:186-198`）。不足時だけ再度旧本文1＋旧行1組を展開し、欠けた日を補う（同:167-180）。 |
| 部品取得・組み立て | 旧表示1＋全日の部品文字列約1組＋解析済みの行1組。取得・ハッシュ・保存待ちにまたがる。変更日の新旧は一時重複。`parsedRows` と `doc.records` は同じ行を指す。通常の保存対象は変化した日。JSの検査は型確認、軽量化はその場で行い、全行の複製はない。最後に行1組から受信本文1を作る（`tool/viewer_parts_client.js:69-78,316-365,374-424` → `web/viewer_parts.mjs:392-500`、`web/index.html:77-128,335-355`）。 |
| 要約・統合・保存 | 旧表示1＋受信本文1に、要約用の旧本文再読1とBlobが一時重なる。行は順に捨てるが外枠には件数分のnullが入る（`web/index.html:444-458`、`web/backup_stream.mjs:9-18,55-59,83-91`）。次に旧表示1＋受信本文1＋Dart解析行1組＋新表示1。イベント・同期状態等で文書が変わると保存文字列がさらに1、同じなら受信本文を兼用。通常の保存は1回でJS側の再解析なし（`lib/viewer_data.dart:573-607,618-676`、`lib/viewer_main.dart:312-344`、`web/index.html:391-420`）。 |
| 保存後のB0 | 照合開始時の持ち越しに加え、保存結果の本文1を読み返す。日別を先に1日ずつ読み、本文は1回の取得後に約100万文字ずつに区切って日別件数とハッシュを照合する。全行の追加保持は0組。再読を省くと保存結果を検査できなくなる（`web/index.html:469-505`、`tool/viewer_parts_client.js:232-262`）。 |
| B1〜B5 | 各段階で本体再読0、保存0。5回とも日別ストアを全日順に開く。B2・B4の開始日フィルターは取得後、解析前。対象日ごとにJS解析→日単位の文字列化→Dart解析。5組同時には持たない（`lib/viewer_main.dart:367-381,385-549`、`web/index.html:55-74,507-535`、`tool/viewer_parts_client.js:24-37,269-284`）。 |
| 照合の内訳 | B1は日別集計、B2は1店31日、B3は31日と対象台の推移、B4は通常31日・対象機種61日。B5は1店の週・直近分などに加え低稼働の連続記録を保持する。全期間ずっと閾値未満ならその店の全期間に伸びる。閾値別の配列は行参照が共通で、全店全履歴の複製5組ではない（`lib/day_score_check.dart:57-106`、`lib/rack_trend_check.dart:41-70`、`lib/next_day_check.dart:62-102,163-167`、`lib/variety_pages_check.dart:37-41,105-161`）。 |

#### 直す順番の提案（件数は削減見込み。修正後の実測は未確認）

1. **起動の読込・統合保存を、後続処理の前に完了する別関数に分ける。** `lib/viewer_main.dart:237-269,289-381`。起動本文1、保存後の受信・保存本文1〜2、旧表示1組の参照を早く切れる見込み（画面が別に参照する場合を除く）。保存失敗時は旧表示を維持し、成功時は新表示と本体IDだけ引き継ぐ。同じ合成入力で保存本文（読込時刻を固定）・表示・B0〜B5・自動停止・手動再試行を比較し、同じ上限で再測定。受信行から新表示を作る瞬間まで消えるわけではない。
2. **日付確認と要約を同じ読取りで作る。** `web/index.html:178-190,300-304,444-458`。旧本文1回・Blob1回・全行走査1回を削減。新本文との重なりを避ける。別タブの変更を取り逃がさないよう、本文と同時に識別子を読み、統合時に再検証する。イベントだけの変更ではIDが変わらないため、IDだけの再利用は不可。全書き込みを区別する版がなければ再読を維持。別タブのイベント追加・削除、端末だけの古い日、欠けたキャッシュ、壊れた本文を試験する。
3. **共有イベントが変わる場合の再解析を減らす。** `lib/viewer_main.dart:573-620`、`lib/viewer_data.dart:243-268,391-428`、`lib/viewer_bridge_web.dart:58-62`、`web/index.html:391-405`。変更時だけ本体を再読・全行解析・再文字列化してもう一度全文保存する。ここは `meruhen` 未指定でJSも判定のために全文解析し、さらに表示用にDartが再解析する。読んだ本文と書く本文の2本に加え、全行解析が延べ3回（同時3組とは限らない）。メルヘン形式を確認済みの経路で明示すればJSの1回、統合結果を再利用すればDartの1回を省ける。同じ版の記録なら表示用の再構築も1組削減候補。本文の二重保存を1回減らすには、共有取得が失敗しても本体が残る条件と別タブ競合への対策が必要。追加・削除・古い時刻・同時更新・容量不足でイベント、記録、本体ID、カレンダー差枚、採点を比較。今回の合成計測は共有差分なし。
4. **要約で足りない場合は受信側の解析を引き継ぐ。** `lib/viewer_data.dart:550-569,630-669,702-732`。端末にしかない日や古い書き出しで要約を断念すると、受信側をもう一度解析し、旧側も全文解析する。受信行1組分の再生成を省ける。新旧本文2＋新旧行2組はこの経路では必要になり得る。統合すれば保存文字列がさらに1。部分更新・空の日・端末の方が新しい場合・破損時の保存見送りで既存結果を照合。
5. **大きな変更として日別部品の一括保持をやめる。** 部品文字列約1組を日単位に絞る余地がある。全件の行と文字列を往復するJS→Dartの受け渡しまで変えるなら、ハッシュ不一致・途中中断・再開・旧形式移行・全期間の表示と採点を含めて比較する。単純な検査削除やB0〜B5の省略は勧めない。B2・B4は対象外の日を取得前に判定できれば読取りは減るが、全履歴の常駐削減は0組で、範囲外のキャッシュ欠損の検出条件も変わる。

- 変更は `AI_COLLABORATION.md` 末尾のこの記録だけ。コード変更・公開・実Googleへの接続・対象サイトへのアクセス・GAS貼り替え・端末操作・push・CI実行なし。修正の採否はClaudeのコミット後に利用者が決める。

### 2026-12-15　Codex　メルヘン閲覧ページの追加点検（保存競合・更新待ち・診断・カレンダーの参照）

- 依頼は、更新処理でほかに問題が起きそうな箇所の確認。基準 `f078b25`（[正本1910813](https://github.com/imakurudev-eng/database/tree/19108139918555f5a40cbe2826316c1282d8ef7d/database_android) とコード同一、CI側 `5fb28c6` を含む）。作業中の変更を含めず別フォルダーで `flutter pub get --offline --enforce-lockfile`、`flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/`、`python tool/stage_viewer.py ../staged`。PCのChromium・Playwrightと `node --input-type=module -` で合成データと模擬応答を使用。行番号は基準版の `database_android/` から。

1. **高　共有イベント保存で別タブの新版を巻き戻す。** タブAが1台の本文を読み共有イベントを反映、保存直前で試験用に待機。タブBの同じ保存先に `databaseViewer.save` で2台の新版を保存後、Aを再開。イベントは残り、端末の本文は2台→1台、書き出し時刻と本体IDも旧値に戻った。実際の保存先はブラウザー内のIndexedDB。根拠は `lib/viewer_main.dart:592-602` と `web/index.html:391-410`。手入力（同Dart:1196-1208）にも同型の処理がある（こちらは推定）。案はイベントだけの保存でも進める版を設け、書込トランザクション内で読取時の版と照合し、競合時は最新の本文に再統合。日別差枚表の本体IDはイベントだけの変更で同一のため単独での競合検出には足りない。
2. **中　共有ファイルの読込が終わらないと更新操作が戻らない。** 本体の確認後にイベントの模擬応答を保留。27秒後に同じGETが計4本、更新と手動ファイル選択は無効。応答を返すと復帰した。実物の `fetchShared` に模擬通信と仮想時計を渡した別試験でも、応答なし・本文途中で停止の2通りとも180秒後に保留中、中止0、残りタイマー0。`web/shared_events.mjs:13-19`、`web/drive_fetch.mjs:22-85`、`lib/viewer_main.dart:364-382,573-620,1359-1376`。案は共有GETに本文読了までの中止期限を設け、失敗時も後続処理へ進める。例外時の更新中表示の解除は最外側のfinallyで保証する。
3. **中　別タブが開くだけで中断扱い・自動更新6時間保留。** Aの更新確認中に同じブラウザーでBを開く。Bに「前回の更新が途中で止まった」の案内が出て、Aが正常に終わっても診断は完了0・途中1・保留6時間。両版で同じ診断キーと実行中欄を使う（`web/storage_report.mjs:6,30-63,190-207`、`web/index.html:436-439,461-464`、`web/pscube/viewer_bootstrap.mjs:31-39`）。画面・タブ・実行を識別し、他タブで進行中の処理と本当の中断を区別する。本当の中断時に保険が効くことも試験する。利用者の診断19回の内訳は未確認。
4. **中　日別差枚を見た後、更新前の全件がカレンダー用の索引に残る。** 「日別の差枚（推定）」を開いて戻り、同じ日の600台を601台へ更新。生成JSの更新末尾で `_dayRecords` に旧600件が残っていることを確認。メモリ回収を実行し、次の変更なしの手動更新末尾でも、新表示の601件と別の600件を参照していた。`lib/viewer_main.dart:795-812,1144-1167,1442-1450`。B1末尾（同:548）は `_netData` だけを無効化。前の調査①の関数分割に加えて、表示データ交換時に古い索引・差枚検索用の参照を外し、再度開くときに再構築する案。旧行の参照を解放できても、削減量は未測定。再表示時の差枚・台一覧と採点は要照合。

- 以上4件は合成条件での再現。実際の発生頻度、iPhoneでの挙動・停止原因、各案の修正効果は未確認。今回の変更はこの記録だけ。実データ・対象サイト・実Googleへの接続、コード修正、公開、push、CI実行はなし。

### 2026-12-15 Gemini（Antigravity）：メルヘン閲覧ページの更新修正（全履歴の参照期間短縮＋追加点検4件：保存競合・共有タイムアウト・2タブ診断・カレンダー索引解放）

- **依頼と引き継ぎ**：
  - 当初依頼（Codex 調査 `f078b25` 指摘①）：メルヘン閲覧ページの `_start`・`_refreshFromDrive` を関数分離し、起動旧本文・旧表示データ・受信／保存本文が後続処理（共有取得・B0〜B5）まで残る時間を短くする。
  - 追加引き継ぎ（Codex 追加点検 `8f2d082` の4項目）：途中で止めた Claude の未コミット JS 変更を引き継ぎ、Dart 側実装・回帰試験・計測・デバッガー確認・コミットまで Gemini が一括担当。
- **基準コミット**：
  - 今回の修正・計測・比較の基準：**`b120a5e`**（両 `main` を含む `8f2d082`〔正本 `1910813`・`database-ci` `5fb28c6` を包含〕の上に、Claude が利用者の指示で P’s CUBE 版修正 5 ファイルをコミットした状態）。※参考：12/15 調査時の基準は公開中閲覧ページ `ce7a695` の公開元 `03ae498`（着手前の予備計測のみ `f078b25` で実施）。
  - 改行コード差のみの 3 ファイル（`database_android/tool/viewer_drive_script.gs`・`database_android/tool/viewer_drive_script_readonly.gs`・`share_viewer/capture_health.mjs`）は未接触・コミット除外。
- **Claude 由来部分の採否と修正・Gemini 追加分**：
  1. **全履歴の参照期間短縮＋カレンダー索引解放（Gemini 実装：`database_android/lib/viewer_main.dart`）**：
     - `_start` から `_openInitialBody(loadUrl)` を分離し、起動旧本文の解析・`_show` 後に `text = null` で解放して関数終了させることで、自動更新待ち・更新中へ旧本文を持ち越さないようにした。
     - `_refreshFromDrive` から `_syncDriveBody(url, manual: manual)` を分離し、`knownExportedAtText`・`knownExportedAt` のみ先行取得して旧 `ViewerData` をローカルに保持せず、保存前に `incoming`・`stored`・`merged` を解放、保存後に `saveText = null` とし、戻り値は `({bool saved, bool continueAfter})` のみに絞った。表示更新も `setState(() => _show(data))` としてウィジェット木から旧表示データへの参照を B0〜B5 の前に切るようにした。
     - `_show` で `_netData = null; _netLookup = null; _dayRecords = const {}; _storedNets = null;` を解放し、カレンダー／日別差枚を開いた後の更新でも旧全件索引が残らないようにした（再表示時は `_indexCalendar` で再構築）。
  2. **項目1（保存競合防止：Claude の JS 側を採用・1点修正＋Gemini が Dart 側を実装）**：
     - **採用（Claude 由来：`database_android/web/index.html`）**：書き込み版 `data_rev`、`readStoredWithId()`、`loadedRev()`、`loadSummary()` の `rev` 返却、`writeMeruhen`、`saveIf(text, keepId, expectRev)`。
     - **Gemini によるバグ修正（`database_android/web/index.html`）**：回帰試験で、`writeMeruhen` の `saveIf` 経路（`current.onsuccess` 内）で `store.put` が `QuotaExceededError` を投げた際に非同期ハンドラー内未捕捉例外として `AbortError` に化け、`save_fail.name` が失われる不具合を検出。`try { write(); } catch (e) { fail = e; try { tx.abort(); } catch (_) {} reject(e); }` で元の例外をそのまま返すよう修正した。
     - **Gemini 実装（`database_android/lib/viewer_bridge_web.dart`・`viewer_bridge_stub.dart`・`viewer_main.dart`）**：`saveViewerDataIf`・`loadedViewerDataRev`・`_summaryRev` を追加。メルヘンの Drive 更新保存（`_syncDriveBody`）・共有イベント反映（`_applyMeruhenSharedEvents`）・手動イベント保存（`_saveMeruhenEvents`）の 3 経路すべてを `saveViewerDataIf` による最大 3 回の読み直し・再統合ループへ統一した。Drive 更新の競合時は最新本文を読み直して `ViewerData.prepareMerge(latest, saveText)` で再統合し、別タブのイベント追加・編集・削除や新版レコードを巻き戻さない（P’s CUBE の保存経路は従来どおり維持）。
  3. **項目3（共有 GET タイムアウト・復帰保証：Claude の JS 側・試験を採用＋Gemini が Dart 側を実装）**：
     - **採用（Claude 由来：`database_android/web/shared_events.mjs`・`tool/test_shared_events_timeout.mjs`）**：`fetchShared` に `SHARED_TIMEOUT_MS = 45000`（リクエスト開始〜本文読了までの `AbortController`＋`Promise.race`＋`finally` タイマー解放）。
     - **Gemini 実装（`database_android/lib/viewer_main.dart`）**：`_refreshFromDrive` 最外側を `try ... finally` で囲み `_syncing = false` 復帰を保証。`_pullShared` では 1 つが中止期限切れ（`_isSharedTimeout`）になった時点で同じスクリプトへの残りの共有 GET を省いて `_eventCandidatesStatus = EventCandidatesStatus.error` とし（最長約 135 秒→約 45 秒）、そのまま B0〜B5 へ進むようにした（期限切れ以外の失敗は従来どおり後続の共有読み込みを継続）。`test_daily_learning.mjs` の静的検査互換のため `fetchSharedEvents(url, '...')` 直接呼び出しを維持。
  4. **項目4（2タブ同時進行の誤中断防止：Claude の JS 側・試験を採用＋Gemini が実ビルド 2 タブ画面試験を追加）**：
     - **採用（Claude 由来：`database_android/web/storage_report.mjs`・`web/pscube/viewer_bootstrap.mjs`・`web/index.html` の `await phaseStarted`・`tool/test_viewer_storage_report.mjs`）**：`log.runs[実行ID]`＋Web Locks による別タブ進行中判定・画面名 `view` 記録・旧形式互換。
     - **Gemini 追加（`database_android/tool/test_viewer_drive_hold_browser.mjs`）**：実ビルド閲覧ページで「タブ A が `drive` 更新中に同じブラウザーでタブ B を開く」場面を追加し、中断案内・`drive_halt`・`unfinished` 誤計上が起きず両タブ完走することを確認。
- **変更ファイル（計 12 ファイル＋本記録）**：
  - Dart：`database_android/lib/viewer_main.dart`、`database_android/lib/viewer_bridge_web.dart`、`database_android/lib/viewer_bridge_stub.dart`
  - Web JS（Claude 引き継ぎ＋`index.html` 例外修正）：`database_android/web/index.html`、`database_android/web/shared_events.mjs`、`database_android/web/storage_report.mjs`、`database_android/web/pscube/viewer_bootstrap.mjs`
  - 試験：`database_android/tool/test_shared_events_timeout.mjs`（Claude 由来・新規）、`database_android/tool/test_viewer_storage_report.mjs`（Claude 由来・更新）、`database_android/tool/test_viewer_drive_hold_browser.mjs`（2タブ追加）、`database_android/tool/test_viewer_refresh_lifecycle_browser.mjs`（新規・4シナリオ）、`database_android/tool/test_viewer_conflict_and_timeout_browser.mjs`（新規・5シナリオ）
- **デバッガー参照確認（ヒープ上限比較とは別実行・`b120a5e` 修正前後）**：
  - 同じ合成データ（108日×730件・最終日+20件）で生成した `staged/main.dart.js` に CDP `Debugger` でブレークポイントを置き、自動更新呼び出し直前・B0 直前・B5 直前のローカル／クロージャー変数を直接検査した。
  - **修正前（`b120a5e`）**：自動更新呼び出し直前（`:57443`）に起動旧本文 `l`（33,454,899 文字）、B0 直前（`:57559`）・B5 直前（`:57579`）に旧表示データ `k`（78,840 件）・受信本文 `j`（33,464,812 文字）・保存本文 `f.c`（33,464,812 文字）・要約文字列 `e`（397,555 文字）・新表示データ `f.a`/`c`（78,860 件）が残存。
  - **修正後（`b120a5e`＋本修正）**：自動更新呼び出し直前（`:57468`）・B0 直前（`:57687`）・B5 直前（`:57707`）のいずれでも、更新処理のローカル／クロージャー変数は `ViewerHomeState` のみとなり、起動旧本文・旧表示データ・受信本文・保存本文・要約文字列への参照がすべて切れていることを確認（B0〜B5 全一致）。
- **PCのChromiumでの合成データの値（修正前後比較・`b120a5e` 基準）**：
  - 環境：**Windows、Chromium 151.0.7922.34、Node v26.13.1、Flutter 3.47.1**（※iPhone 実機・Safari の値ではない）。分離した git worktree で `flutter pub get --offline --enforce-lockfile` → `flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/` → `stage_viewer.py` を作成（終了後 `git worktree remove` で削除済み）。
  - 条件：`measure_viewer_update_peak.mjs`、108日×730件（旧 78,840 件・33,454,899 文字、最終日 +20 件）、`SCENARIOS=changed1`、`WAIT_SCORES=1`、`FALLBACK_MS=120000`。実行時ラッパー（`PLAYWRIGHT_MODULE`）で 1,500ms 待ちを B5（`variety`）完了まで延長し、120 秒未完時はタイムアウト打ち切り・診断記録（アプリ本体と計測器ファイルは未変更）。完走した全試行で **B0〜B5 全 `match`（B1 `switched: true`）・保存 78,860 件（33,464,812 文字・最終日 750 件）**を確認。
  - **修正前（`b120a5e`）**：完走境界は **340 超〜350 MiB 以下**。
    - `HEAP_LIMIT=340`：0/2 完走（2 回とも 120 秒未完）
    - `HEAP_LIMIT=350`：2/2 完走（JS ヒープ最大 **342.4・341.3 MiB**、終了後 69.2・69.1 MiB、描画プロセス 895.9・895.6 MiB）
    - 上限なし：1/1 完走（JS ヒープ最大 **861.8 MiB**、終了後 69.1 MiB、描画プロセス 1,293.7 MiB）
    - ※参考：着手前の `f078b25` でも 340 MiB 0/2 完走、350 MiB 3/3 完走（342.4・342.0・342.6 MiB）、上限なし 1,018.0 MiB で同じ境界。
  - **修正後（`b120a5e`＋本修正）**：完走境界は **270 超〜290 MiB 以下（280 MiB 付近で揺らぎ）**。340・350 MiB は余裕で完走し、完走境界が約 60〜70 MiB 低下した。
    - `HEAP_LIMIT=260`：0/1 完走（120 秒未完）
    - `HEAP_LIMIT=270`：0/2 完走（2 回とも 120 秒未完）
    - `HEAP_LIMIT=280`：1/2 完走（1 回目完走：JS ヒープ最大 **275.2 MiB**・終了後 69.4 MiB・描画プロセス 873.5 MiB／2 回目：120 秒未完）
    - `HEAP_LIMIT=290`：1/1 完走（JS ヒープ最大 **280.5 MiB**、終了後 69.4 MiB、描画プロセス 838.0 MiB）
    - `HEAP_LIMIT=300`：2/2 完走（JS ヒープ最大 **277.4・282.9 MiB**、終了後 69.4 MiB、描画プロセス 797.7・866.1 MiB）
    - `HEAP_LIMIT=320`：1/1 完走（JS ヒープ最大 **289.7 MiB**）
    - `HEAP_LIMIT=330`：1/1 完走（JS ヒープ最大 **321.8 MiB**）
    - `HEAP_LIMIT=340`：2/2 完走（JS ヒープ最大 **322.4・320.7 MiB**、終了後 69.4 MiB、描画プロセス 871.6・887.6 MiB）
    - `HEAP_LIMIT=350`：2/2 完走（JS ヒープ最大 **322.6・296.9 MiB**、終了後 69.4 MiB、描画プロセス 851.9・881.3 MiB）
    - 上限なし：1/1 完走（JS ヒープ最大 **538.8 MiB**、終了後 69.4 MiB、描画プロセス 1,112.6 MiB）

| 要件 | 結果 | 証拠 |
|---|---|---|
| Flutter 静的解析・全単体試験（Claude の `b120a5e` P’s CUBE 修正との両立含む） | 済 | `flutter analyze --no-pub --no-fatal-infos` エラー・警告 0（既存 info 34 件のみ）、`flutter test --no-pub` 978 件全合格（最終微調整後の `viewer_merge_summary_test.dart`・`pscube_viewer_test.dart`・`viewer_history_guard_test.dart`・`daily_learning_vegas_test.dart` 27 件も全合格） |
| 同一合成入力での修正前後一致（保存本文・表示/採点・本体 ID・共有イベント/🌈・B0〜B5） | 済 | `test_viewer_refresh_lifecycle_browser.mjs`（自動更新・手動更新/更新なし・保存失敗・端末だけの過去日の 4 シナリオ）を `b120a5e` 修正前後ビルドで実行し、`loaded_at` 固定スナップショットが完全一致（`EXACT MATCH b120 before === after`） |
| 項目 1・3・追加点検④の新規実ブラウザ回帰試験 | 済 | `test_viewer_conflict_and_timeout_browser.mjs` 5 シナリオ全合格（共有イベント競合＋旧形式 `data_rev` なし／Drive 更新逆順競合＋イベント編集・削除保持／共有 GET 中止期限切れ＋残りスキップ＋B0〜B5 完走＋`finally` 復帰／カレンダー索引解放後の再表示一致／手動イベント保存競合） |
| 項目 4（2 タブ同時進行）の実ブラウザ・単体試験 | 済 | `test_viewer_drive_hold_browser.mjs`（2 タブ同時進行追加）合格、`test_viewer_storage_report.mjs` 18 件・`test_shared_events_timeout.mjs` 5 件全合格 |
| 関連 JS・ブラウザ試験（メルヘン・P’s CUBE・日次学習・共有） | 済 | 非ブラウザ JS 10 本 165/165 合格（`test_pscube_data`・`test_pscube_sync`・`test_daily_learning`・`test_event_history`・`test_event_candidates`・`test_viewer_parts`・`test_viewer_day_store`・`test_viewer_backup_parser`・`test_shared_events_timeout`・`test_viewer_storage_report`）、既存ブラウザ試験 13 本全合格（`test_viewer_update_saved_text`・`test_viewer_update_equivalence`・`test_viewer_save_failure`・`test_viewer_day_cache_check`・`test_viewer_calendar_check`・`test_viewer_history_guard`・`test_viewer_event_calendar`・`test_viewer_shared_calendar`・`test_viewer_built_drive`・`test_viewer_daily_learning`・`test_viewer_rainbow`・`test_pscube_drive`・`test_pscube_viewer_guards`） |
| デバッガーでの参照切れ確認（ヒープ計測と別実行） | 済 | `b120a5e` 修正前後で CDP `Debugger` により自動更新直前・B0 直前・B5 直前のスコープを直接確認（旧本文・旧表示・受信/保存本文・要約の参照 0） |
| 合成データの完走境界比較（PC・Windows・Chromium 151） | 済 | 修正前 340 超〜350 MiB 以下 → 修正後 270 超〜290 MiB 以下（280 MiB 付近境界、340/350 MiB 全完走、上限なし 861.8→538.8 MiB）。全完走回で B0〜B5 全一致・保存 78,860 件を確認 |
| 全体ゲート（`check_before_build.sh`）・PC 試験全体 | 未実施 | 閲覧ページ（Dart/JS）のみの変更かつ公開・push 対象外のため未実行。公開・push 前に実施する |
| 実データ・実 Google・実 iPhone（Safari）・配布反映 | 未確認・未実施 | 実データ・実 Google・対象サイトへ未接続。Web 公開（`database-viewer`）・GAS 貼り替え・Android APK・GitHub push はいずれも未実施（ローカルコミットまで） |

### 2026-12-15 夕方 Claude（Opus 5.5）：閲覧ページの修正（`b120a5e`・`3a9630c`）の最終点検・全体ゲート・閲覧ページの公開・送信

- **依頼**：利用者から、`b120a5e`（P’s CUBE 版の要約での統合・全履歴の写しの早期解放）と `3a9630c`（Gemini、メルヘン版の全履歴の参照期間の短縮・保存競合の防止・共有GETの期限・2タブの誤中断防止・カレンダー索引の解放）について、最終点検・全体ゲート・閲覧ページの公開・送信を頼まれた。基準は `3a9630c`（両 `main` を含む `8f2d082` の上）。改行だけが違う3ファイル（`tool/viewer_drive_script.gs`・`tool/viewer_drive_script_readonly.gs`・`share_viewer/capture_health.mjs`）には触れていない。
- **差分の点検（`b120a5e..3a9630c`）**：問題は見つからなかった。
  - `index.html` の `writeMeruhen`：照合（`data_rev`）と書き込みが同じ readwrite の中にある。競合のときは中止して `{conflict:true}` を返し、保存の失敗には数えない。`saveIf` の経路では `store.put` が投げた例外をそのまま返す。P’s CUBE の `save` は、`active_source` を書くだけの今までの動きのまま。
  - `viewer_main.dart`：`_openInitialBody`・`_syncDriveBody` に分けたことで、起動時の本文と受信・保存の本文は関数の中で手放される。保存は最大3回まで読み直して統合し（`prepareMerge(最新, 統合済み)`）、最新と同じなら巻き戻さずにその最新を表示する。`_refreshFromDrive` は最外側の `finally` で `_syncing` を必ず外す。`_pullShared` は期限切れのとき残りの共有GETを省いて B0〜B5 へ進む。`_show` での `_netData` などの解放は、`_indexCalendar` が使うときに作り直すので表示は変わらない。P’s CUBE の保存経路（`saveViewerData(meruhen:false)`）は変わっておらず、`b120a5e` の P’s CUBE 要約（`rev` なし）とも両立する。
- **全体ゲート**（`CHECK_BUILD_WORK=/c/w/cbw-viewer-20261215`、作業コピーは `3a9630c`）：1件だけ失敗。PC 1,649件 OK、UTC のイベント試験 31件 OK、Flutter 978件 All tests passed、analyze OK（info 34件のみ）、閲覧ページの作成と stage OK、共有ページの stage OK（版 `4908ea9a0dcc`・20ファイル）、JS 試験は111本中110本が OK。失敗したのは `test_viewer_daily_learning_browser`（2つ目の場面で読み込みの記録が `[]`、期待は `['daily-learning-v2','daily-learning']`）。
  - 原因は試験の待ち方にあった（アプリの不具合ではない）。ホーム画面の翌日候補に、同じ台番号（`101番台`・`525番台`）が最初から出ている。そのため「101番」を待つだけでは、日次学習の画面が開く前に先へ進めてしまい、通信より先に記録を照合していた。押す直前の表示を一時的な写しの試験で確かめ（写しは消した）、単体では4回とも合格すること、待ちが延びると再現することも確かめた。
  - 直し（`01760e3`、試験だけ）：読み込みの回数がそろうまで待ってから、日次学習の画面にしか出ない見出し（「ベガス名掛丁・12月11日（金）・1機種の保存済み候補」「長町南・…」）を確かめ、そのあとに台番号を見る。試験は弱めていない（日次学習の画面を開いたことを、新たに確かめるようになった）。
  - 流し直し（決まりの「落ちた項目だけの流し直し」。変えたのは試験ファイル1つだけ）：`node --test tool/test_viewer_daily_learning_browser.mjs` をゲートで作った閲覧ページ（`VIEWER_WEB_ROOT=/c/w/cbw-viewer-20261215/viewer/`）に対して3回流し、3回とも合格。
- **GAS の貼り替え・共有カレンダー**：`git diff 1910813..HEAD -- '*.gs' share_viewer/` に差は無い。ゲートで作った共有ページの版 `4908ea9a0dcc` は、公開中の `database-share` `b8b431d`（12/13）と同じ。共有ページは閲覧側の `web/*.mjs` を取り込んでいない。このため、どちらも**不要として行っていない**。
- **閲覧ページの公開**：`flutter build web --no-pub -t lib/viewer_main.dart --release --base-href /database-viewer/` → `stage_viewer.py`（記録の文字列 90 種で確かめ、該当なし）→ 公開物はゲートの `viewer` 段と `diff -r` で同じ → `keyanbaitian6-cell/database-viewer` [`7132082`](https://github.com/keyanbaitian6-cell/database-viewer/commit/7132082)（source `01760e3`。アプリのソースは `3a9630c` と同じ）。中身の差は `index.html`・`main.dart.js`・`storage_report.mjs`・`shared_events.mjs`・`pscube/sync.mjs`・`pscube/viewer_bootstrap.mjs`・`pscube/viewer_bridge.mjs` の7ファイルで、メルヘン版と P’s CUBE 版の両方を新しくした。Pages の実行 [49489161412](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/49489161412) は成功。
- **配信の照合**（`https://keyanbaitian6-cell.github.io/database-viewer/`）：上の7ファイルはすべて HTTP 200 で、公開コミットと SHA-256 が一致した。`database-viewer.json`・`data.json`・`database-backup.json`・`assets/database_seed.json`・`.git/config` は 404。PC の Chromium（Playwright、ヘッドレス）でメルヘン版と P’s CUBE 版（`active_source=pscube`）を開いたところ、ページのエラー・コンソールのエラー・失敗した通信はいずれも0件で、通信先は github.io と fonts.gstatic.com だけ（Google のスクリプトへの通信なし）。診断は新しい形式（`runs`）だった。

| 要件 | 結果 | 証拠 |
|---|---|---|
| `b120a5e..3a9630c` の差分の点検（`writeMeruhen`・`_syncDriveBody` の競合再統合・`_pullShared` の期限・`finally`・索引の解放・P’s CUBE との両立） | 済（問題なし） | 上の点検 |
| GAS の貼り替え・共有カレンダーの再公開が要るか | 済（不要） | `git diff 1910813..HEAD -- '*.gs' share_viewer/` に差なし。共有ページの版 `4908ea9a0dcc` は公開中と同じ |
| 全体ゲート | 済（1件失敗 → 試験の直し → その項目を3回流し直して合格） | `/c/w/cbw-viewer-20261215`：PC 1,649・UTC 31・Flutter 978・analyze OK・JS 110/111。`01760e3` のあと `test_viewer_daily_learning_browser` 3/3 合格 |
| 閲覧ページの公開（メルヘン版・P’s CUBE 版） | 済 | `database-viewer` `7132082`。Pages 49489161412 成功 |
| 配信の照合 | 済 | 7ファイル 200 で SHA-256 一致、非公開のパス 404、ヘッドレスでエラー0（両版） |
| 送信（正本） | 済（CI は記録の時点で実行中） | `python tools/push_ci.py`（日本時間 12/15 16:36）で正本へ `1910813..a9d5d04`（`f078b25`・`8f2d082`・`b120a5e`・`3a9630c`・`01760e3`・`a9d5d04`）。CI [49489563426](https://github.com/imakurudev-eng/database/actions/runs/49489563426) |
| iPhone 実機（Safari）での更新・2タブ・競合の確かめ | 未確認 | 実機・実 Google・実データには触れていない |

- **未確認・次の手順**：利用者の iPhone で、閲覧ページを開き直してから「Googleドライブの最新を読み込む」を1回行い、落ちないか、診断の「途中で終わった」が増えないか、B0〜B5 が一致のままかを見る。Android APK は作っていない（利用者の指示待ち）。
- **利用者の報告（12/15 夕方）**：閲覧ページ `7132082` の iPhone 実機での確かめについて、利用者から「OKだったよ」。AI は実機を直接見ていない。どの画面・どの操作で確かめたかの詳しい内容は聞いていない。上の表の「iPhone 実機」の行は、利用者の報告で OK とする。
- **CI の結果（`a9d5d04`）**：[49489563426](https://github.com/imakurudev-eng/database/actions/runs/49489563426) は**失敗**。`pc`（ubuntu・windows、UTC）は成功で、`full`（Linux のビルド前ゲート）の `test_viewer_drive_hold_browser` だけが落ちた。`test_viewer_drive_hold_browser.mjs:103` が `log.running` を `null` と期待したところ、段階B4の区切り（`{phase:'nextday', view:'meruhen'}`）がまだ実行中だった。手元の Windows のゲート（`/c/w/cbw-viewer-20261215`）では合格している。B0〜B5 が終わる前に照合する試験の待ち方の競合（`3a9630c` で Gemini が足した2タブの場面か、そのあとの照合）の疑いが強いが、**原因は未調査**。利用者の指示でPCをシャットダウンするため、ここで止めた。次の手順：CI のログ（`test_viewer_drive_hold_browser.log`）と試験の69〜103行目を読み、B5 まで終わるのを待ってから `running` を照合する形にする（試験は弱めない）。直すまで CI を再実行しない。閲覧ページ `7132082` は公開済みのまま（利用者の iPhone では OK）。

### 2026-12-17 0時台 Claude（Opus 5.5）：メルヘンの Apps Script の実行ログの確認（見ただけ。コードは変えていない）

- 依頼：利用者がメルヘン用 Apps Script の実行一覧の画面写真を見せた（文は無し）。基準コミット `9533484`。
- 写真の内容（利用者の画面・AIはGoogleに触れていない）：12/17 0:35:47 のエディタからの実行が 189.6秒で完了。ログ「状態：正常に完了（2026-12-16T15:38:56.619Z）・履歴を日別に保存・3日更新」「閲覧用 106358件・49.1MB（日別履歴・合計48MiB制限なし）」「今回の差分出力：6パーツ・1923.2KB」「注意：処理に176秒かかりました（Googleの上限は6分）」。前後の時間主導型（0:08・0:38 など）は 2.7〜8.6秒で完了。
- 判断：失敗ではない。注意の行は `meruhen_cloud_sync.gs:515` が120秒以上で必ず出す目安の表示。49.1MB は履歴方式なので48MiBの上限の対象外（ログの「合計48MiB制限なし」）。3日分を作り直した手動実行が重かっただけで、直後の自動実行は2.7秒に戻っている。手を入れる必要は今のところ無い。なぜ3日分の更新に176秒かかったかは調べていない（実行の中身はログに出ていない）。自動実行が毎回2分を超えるようになったら、日別保存の処理を調べる。

### 2026-12-17 Claude（Opus 5.5）：Codex の点検22件の確認と、3つの AI への分担

- 依頼：利用者が Codex に点検を頼み（直さない・見つけるだけ）、その報告を Claude が読んで分担する。利用者「分担も決めていいよ」「claudeの方が使用上限遠そうだから割合増やして。codexは濃い目のやつを1つか2つでいいよ。geminiは残りをやる」。
- 報告：リポジトリの外 `../outputs/codex-review-20261217/報告.md`（基準 `9533484`。22件：高4・中11・低7）。各項目の場所・再現の方法・直し方の案は報告にある。
- Claude の確かめ（コードを読んだだけ。試験は流していない）：01 は `web/pscube/data.mjs` で、サイトセブン同士が同じ鍵のとき前の記録が `records` に残り、`observed_at` が無いため回転数の比較（`r.games < previous.games`）で新しい確定の記録を古いと判断する。報告どおり。04 は `forward_validation.py` の `run` で、「待ち行列が空」と判断してから `finally` で解除するまでに届いた依頼が、`finally` の `_queued = None` で消える。報告どおり。ほかの20件は未確認（Codex の報告のまま）。
- **作業中の差分**（12/17 時点、未コミット）：`database_android/web/storage_report.mjs`・`tool/test_viewer_storage_report.mjs`・`tool/test_viewer_drive_hold_browser.mjs`（合計約30行。10・11 の対策らしい）。誰の作業かは未確認。`viewer_drive_script.gs`・`viewer_drive_script_readonly.gs`・`share_viewer/capture_health.mjs` は改行コードの違いだけで中身の差は無い。担当の AI は、触る前に利用者に持ち主を確かめる。

**分担**（同じファイルを2つの AI が同時に触らないように分けた。番号は Codex の報告の ID）

| 担当 | 項目 | 主に触るファイル | 順番・注意 |
|---|---|---|---|
| Codex | **A：01・02**（高。サイトセブンの確定値とグラフの統合） | `web/pscube/data.mjs`（577〜625行付近）、`tool/viewer_history_adapters.js`、`tool/build_pscube_cloud_sync.mjs` の生成元から `pscube_cloud_sync.gs` を作り直す、`database/pscube_import.py` | 最初にやる。Google スクリプト（`pscube_cloud_sync.gs`）は利用者の貼り替えが必要 |
| Codex | **B：05・06・22**（閲覧ページの保存の競合） | `lib/viewer_main.dart`、`web/index.html`、`lib/viewer_data.dart` | A のあと。iPhone での確かめは利用者 |
| Claude（PC） | 03・04（高）、07・08（サイトセブン取り込みの再開・済み印・進捗） | `database/site777_session.py`、`site777_browser.py`、`forward_validation.py` | 最初にやる。WebView2 で確かめる |
| Claude（PC） | 09・17（営業日・同じページの判定。PC と Android をそろえる）、18 | `database/browser_import.py`、`lib/web_import_page.dart`、`lib/capture_flow.dart`、`tools/prepare_google_updates.py` | 03・04 のあと |
| Claude（PC） | 10・11・19（閲覧ページの診断・CI の試験）、13（B2・B4 の読み込み）、15（半角カナ） | `web/storage_report.mjs`、`tool/test_viewer_drive_hold_browser.mjs`、`tool/viewer_parts_client.js`、`web/viewer_parts.mjs`、診断を出す Dart | 10・11 は作業中の差分の持ち主を確かめてから。15 は `viewer_main.dart` も触るので、Codex の B が入ったあと |
| Gemini（クラウド） | 16（🌈の同じミリ秒内の順番）、14（B5 の低稼働の集計） | `database/core.py`（1781〜1799行）、`share_viewer/data.mjs`、`tool/viewer_drive_script.gs`、`lib/variety_pages_check.dart`、`lib/variety_idle.dart` | 先にやる。`cloud/20261217-<作業名>` ブランチで渡す |
| Gemini（クラウド） | 12（Google と閲覧ページで、共有イベントを受け付ける条件をそろえる） | `tool/viewer_drive_script.gs`、`web/pscube/data.mjs`（350〜397行）、`web/pscube/viewer_bridge.mjs`、`meruhen_cloud_sync.gs` | `data.mjs` を Codex の A と共有するので、**A が main に入ってから**始める |
| 見送り | 20（CI の重複。Codex も「今は減らさない」）、21（AGENTS.md の書き直しは利用者の確認が要る） | — | — |

- 共通の決まり：AGENTS.md のとおり、自分の変えたファイルだけをコミットする。試験は弱めない。不具合ごとに再発を捕まえる試験を足す。対象サイトに接続しない。`outcomes`・`decisions` を開かない。Google スクリプトを変えたら、利用者の貼り替えが要ることを報告に書く（貼り替えは利用者が頼んだときだけ）。表示が変わるときは、閲覧ページ・共有カレンダーの公開が要るかを書く。
- Gemini の分は `cloud/…` ブランチで渡し、PC の Claude が取り込んで全体ゲート・送信・公開をする（AGENTS.md の手順）。Codex は手元で作業する。全体ゲートで ALL PASSED になってから `tools/push_ci.py` で送る。
- 次の手順：Claude は 03・04 から始める（完了の条件を利用者に見せてから）。

### 2026-12-17 Claude（Opus 5.5）：CI 49489563426 の失敗（`test_viewer_drive_hold_browser`）の直し・閲覧ページの再公開

- **依頼**：利用者「今直せる？」（12/15 の CI の失敗を受けて）。基準は `9533484`（`database-ci` の main `5fb28c6`、正本の main を含む）。
- **原因1（試験の待ち方）**：`test_viewer_drive_hold_browser.mjs` の手動更新の場面が「B2（scores）が数えられ、何も動いていない」まで待っていた。今は B2 のあとに B3〜B5 が続くので、B2 と B3 の間のすき間で抜けてしまい、B4（`nextday`）の実行中に `running` を照合して落ちた。`phaseStarted` がロックを取るようになって、区切りの間が少し伸びたことも効いている。→ 最後の B5（`variety`）の回数が増えるまで待つ形にした。2タブの場面も、両タブの B5（2回）まで待つようにした（試験を流して、2回数えられることを確かめた）。
- **原因2（本体の不具合、`web/storage_report.mjs`）**：上を直して繰り返したところ、3回に1回、2タブの場面で `drive_halt`（6時間止める印）が付いた。`phaseStarted` は「ロックの一覧を取る → 記録を読む」の順に動く。その間に別のタブが新しい区切りを始める（ロックを取って記録を書く）と、その実行は一覧に無く記録にだけあるため、途中で終わったと数えていた。実際の iPhone でも、2タブで開くと自動更新が6時間止まることがありえた。→ 一覧を取り始めた時刻より後に始まった実行は、数えないようにした（Web Locks の無いブラウザーでは今までどおり数える）。単体試験に、この順序を再現する場面を足した。直す前は落ち、直したあとは合格する。
- **原因3（試験の待ち方）**：直したあとの全体ゲートで、`test_viewer_refresh_lifecycle_browser.mjs:506` が1回落ちた。共有イベントが画面に出た時点で読んだ🌈の保存が、まだ null だった（取り込みはイベント→🌈の順）。→ 🌈の保存がそろうまで待ってから読むようにした。
- **試験**：`test_viewer_storage_report` 19件合格（新しい1件を含む）。作り直した閲覧ページで `test_viewer_drive_hold_browser` を6回、6回とも合格。全体ゲート（`/c/w/cbw-viewer-20261217`）は、PC 1,649・UTC 31・Flutter 978・analyze OK・閲覧ページと共有ページの stage OK・JS 110/111 で、落ちたのは上の原因3の1件だけ。試験ファイルだけを直し（落ちた項目だけの流し直し）、同じ閲覧ページで4回流して4回とも合格。
- **コミット**：`77afc50`（`web/storage_report.mjs`・`tool/test_viewer_storage_report.mjs`・`tool/test_viewer_drive_hold_browser.mjs`・`tool/test_viewer_refresh_lifecycle_browser.mjs`）。
- **閲覧ページの再公開**：`database-viewer` [`c6b91c9`](https://github.com/keyanbaitian6-cell/database-viewer/commit/c6b91c9)（source `77afc50`）。中身の差は `storage_report.mjs` の1ファイルだけ（ゲートの `viewer` 段と `diff -r` で同じ）。Pages [49842333763](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/49842333763) は成功し、公開URLの `storage_report.mjs` は 200 で SHA-256 が一致した。GAS・共有カレンダーは変えていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| CI の失敗の原因 | 済 | 上の原因1〜3（2と3は直す途中で見つけた） |
| 2タブで6時間止める誤りの直し | 済 | 単体試験の新しい場面が、直す前は落ち直したあとは合格。画面試験は6回とも合格 |
| 全体ゲート | 済（1件失敗 → 試験の直し → 4回とも合格） | `/c/w/cbw-viewer-20261217` |
| 閲覧ページの再公開 | 済 | `c6b91c9`、Pages 成功、配信の SHA-256 一致 |
| 送信と CI | この下に追記 | `python tools/push_ci.py` |
| iPhone 実機 | 未確認 | 実機・実 Google には触れていない |
- **送信と CI（12/17）**：`4fdfe48` を `database-ci` へ送った。CI [49842694757](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/49842694757) は、`pc`（ubuntu・windows）が成功、`full` が**失敗**。落ちたのは `test_viewer_shared_calendar_browser` で、P’s CUBE のカレンダーのイベント名を3回打っても入らず、「保存」が30秒押せないままだった。10月下旬にも同じ落ち方があり（`ai_collaboration/2026-10-16_31.md`、単独では合格）、負荷で文字入力を取りこぼす試験側の不安定さで、今回の変更とは関係ない画面。→ 3回打っても違うときは入力欄に直接入れ（`fill`）、中身がそろったことを確かめてから押すようにした（`test_viewer_shared_calendar_browser.mjs` だけ）。ゲートの閲覧ページで3回とも合格。打つ処理を止めた一時的な写しでも合格し、直接入れる経路が効くことを確かめた（写しは消した）。閲覧ページは変わらないので再公開しない。
- **CI（12/17）**：`e3133b8` を `database-ci` へ送った。この送信には、同じ作業コピーにあった別のAIのコミット `189fe8f`・`5938cad` も含まれる。CI [49846275918](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/49846275918) は `full`・`pc`（ubuntu・windows）ともに**成功**。12/15 の CI の失敗は、これで解消した。

### 2026-12-17 深夜 Claude（Opus 5.5）：点検の 03・04・07・08・09・13・17・18 を直した（分担の Claude の分）

- 依頼：利用者「03・04から始めて」「終わったらどんどんclaudeの分進めちゃってね。スクリプトの張り替えあるときはやっていいからね」。点検は `../outputs/codex-review-20261217/報告.md`、分担はこのファイルの「3つの AI への分担」の節。基準 `9cea20f`。
- **コミット**：`189fe8f`（03・04）、`5938cad`（07・08・09・13・17・18）。どちらも、もう1つの Claude の会話の送信（`e3133b8`）に入って `database-ci` へ送られ、CI [49846275918](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/49846275918) は全部成功（その会話の記録のとおり）。
- **03（`database/site777_session.py`・`site777_browser.py`）**：再開の予定をロックの中で取り出したあと、ロックの外で `configure(True)` を呼んでいたので、その間に止めるボタンが押されると古い予定で ON に戻っていた。→ 予定を取り出したときの `_epoch`（`configure` が毎回進める）を `configure(..., _resume_epoch=)` に渡し、進んでいたら何も変えずに `None` を返す。ON にしたあと URL を読む前にも照らし、窓の見張りは読み込み直しの直前に `_resume_reload_ok()` で確かめる。待ち3分・5回・アクセス量は変えていない。
- **04（`database/forward_validation.py`）**：`run` が「控えが空」と判断してから実行中を解除するまでに届いた依頼が、`finally` で控えごと消えていた。→ 実行中かの判定・控えの登録・最後の空の判定と解除を、すべて `_state_lock` の中で行う。9時を過ぎた控えは知らせを返してからもう一度控えを見る（`break` → `continue`）。例外のときは今までどおり控えを捨てて解除する。
- **07・08（`site777_session.py`）**：同じ窓で23:30より前に済みにした機種を `_done_unfinished` に覚え、その日が確定したあとに同じ日を開始・再開したら済みから外して取り直す（カードに「23:30より前に済みにしたn機種は、確定した数値で取り直します」）。確定の表で確定前の台を置き換えた数（`updated`）を進捗に数え（`_own_saves`、続けて再開した回数が戻る）、状態の文に「確定の数値に更新n台」と出す。確定前どうしの取り直し・推定差枚だけの補完は数えない。`pscube_import.py` は Codex が作業中なので触っていない。
- **09（`database/browser_import.py` の `today_iso`、`lib/web_import_page.dart` の `todayIso`）**：メルヘンの営業日を日本時間で数える。省いたときは日本時間の今、時差の付いた値は日本時間に直す。時差の無い値は今までどおり日本時間の時計の値として扱う（既存の試験・呼び出しの意味を変えない）。利用者の PC・スマホは日本時間なので、今の動きは変わらない（UTC の端末のときだけ変わる）。
- **17（`browser_import.py` の `same_page_url`、`lib/capture_flow.dart` の `meruhenSamePageUrl`）**：区切りを表す符号（%26・%3D・%23・%3F・%25）は戻さずに比べる（大文字・小文字はそろえる）。日本語の機種名の%の形の違い・末尾の空白・#以降の日付は今までどおり。PC と Android で同じ規則・同じ例の試験。
- **18（`tools/prepare_google_updates.py`）**：書くバイト列と照合用の SHA-256 を同じにした（`write_text` は Windows で CRLF にしていた）。
- **13（`tool/viewer_parts_client.js` → `web/viewer_parts.mjs`・`share_viewer/viewer_parts.mjs`）**：日別キャッシュの `stream(key, from)` が開始日より前の日の本文を読まないようにした。from を省くと全日を読み、欠けた日の検出・最後の見出しの照合は今までどおり。生成物は `build_viewer_parts.mjs` の `partsClient()` だけで作った（.gs は Codex が作業中なので作り直していない。`viewer_parts_client.js` は .gs に入らないので、Google スクリプトの貼り替えは要らない）。
- 10・11 は、もう1つの Claude の会話が `77afc50` で直して公開済み（その会話の記録）。19 も同じ試験の待ち方の直しに含まれる。15（半角カナ）は Codex の B（`viewer_main.dart`）が main に入ってから行う。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 03：止めたあと古い予定で ON に戻らない | 済 | `test_a_stop_that_cuts_into_a_due_resume_keeps_capture_off`（ON にする前・URL を読むとき・読み込み直しの前の3つの場面）。直す前のコードでは「ON に戻る」で落ちる |
| 03：実 WebView2 で止まる・再開・読み込み直し1回 | 済（偽のサイト） | `tests/smoke_site777_session.py --failed-load` → `{"ok": true, "failed_load_stopped": true, "resumed_once": true, "table_requests": 2, "records": 32}`。実サイトには接続していない |
| 04：解除の間際に届いた依頼を流す | 済 | `test_completion_arriving_as_the_run_hands_back_is_not_lost`。直す前のコードでは2回目が流れず落ちる。`test_forward_validation` 40件合格 |
| 07・08 | 済 | `test_same_window_restarted_after_2330_retakes_machines_done_before_2330_and_counts_the_update`。直す前のコードでは「完了」になって落ちる |
| 09 | 済 | PC `test_business_day_is_counted_in_japan_time_whatever_the_offset`（TZ=JST-9・UTC とも合格、直す前は落ちる）。Android `machine_list_test.dart` に UTC の例 |
| 17 | 済 | PC `test_encoded_delimiters_in_a_value_are_not_the_real_delimiters`（直す前は落ちる）。Android `capture_flow_test.dart` に同じ例 |
| 18 | 済 | `database/tests/test_prepare_google_updates.py`（Windows で直す前は SHA-256 が一致せず落ちる） |
| 13 | 済 | `test_viewer_calendar_check_browser.mjs` に「from より前の欠けた日で照合を止めない」を足した（全体ゲートで合格） |
| 全体ゲート | 済（ALL PASSED） | `5938cad` の別フォルダ（`C:/w/fix0304`、作業中のほかの AI の差分を含まない）で `check_before_build.sh`：PC 1,656・UTC 31・Flutter 980・analyze OK・閲覧ページの作成と stage OK・共有ページの stage OK・JS 111 |
| 送信と CI | 済（ほかの会話の送信に含まれた） | `e3133b8` の送信、CI 49846275918 成功 |
| 閲覧ページの公開 | 済（下に配信の照合） | `database-viewer` `3f108d5`（source `5938cad`）。中身の差は `viewer_parts.mjs` だけ（ゲートの `viewer` 段と改行を除いて同じ） |
| 共有カレンダーの公開 | 済（下に配信の照合） | `database-share` `b8a40c1`（版 `1c5f4cc8db43`、source `5938cad`）。中身の差は `viewer_parts.mjs` と版の印だけ（ゲートの `share` 段と同じ） |
| Google スクリプトの貼り替え | 不要 | 私の変更は .gs に入らない |
| iPhone 実機 | 未確認 | 実機・実 Google には触れていない |
- **配信の照合**：Pages の実行は閲覧ページ [49851800647](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/49851800647)・共有カレンダー [49851815270](https://github.com/keyanbaitian6-cell/database-share/actions/runs/49851815270) とも成功。公開URLの `database-viewer/viewer_parts.mjs`・`database-share/viewer_parts.mjs?v=1c5f4cc8db43`・`database-share/sw.js` は HTTP 200 で、ゲートの公開物と SHA-256 が一致（改行を除いて比べた）。
- **未確認・次の手順**：iPhone で閲覧ページを開き直し、「更新・差枚の取得状況」の B2・B4 が一致のままかを見る（利用者）。Claude の残りは 15（半角カナ。Codex の B のあと）。
- **追記（12/17 朝、利用者の iPhone）**：診断の照合はすべて一致（B0 137日・106,358件、B1 137日・244マス、B2 長町南 11/09・12/16 の2日・712台、B3 幸町 12/16・30台、B4 長町南 11/21・12/16 の2日・候補152台・★13台、途中で終わった0回）。ただし照合の時刻は 12/17 0:44 で、今回の公開（1:52）より前の版の結果。照合は更新で新しいデータが届いたとき（`sync.saved`）だけ走るので、↻ では走り直さない。**新しい版での B2・B4 の確認は、次の取り込み・同期のあとに利用者が見る**（利用者「次の更新のあとに見る」）。

### 2026-12-17 Gemini（クラウド）：Codex 点検の 16（🌈の小数6桁時刻比較）・14（B5低稼働集計の軽量化）を修正（12 は Codex の 01・02 取り込み待ち）

- **依頼**：Codex の点検22件（`../outputs/codex-review-20261217/報告.md`）のうちクラウド担当の 16・14・12。作業前に正本 `imakurudev-eng/database`（`9533484`）と `keyanbaitian6-cell/database-ci`（`9cea20f`）の両 `main` を取得し、新しい `database-ci/main` を基準に独立ワークツリーで実施した。
- **ブランチ名**：`cloud/20261217-review-16-14`（`imakurudev-eng/database` へ push。`main` への push・PR 作成なし）
- **基準コミット**：`9cea20fa27a874191b87d39f6f49f6686a103942`（`database-ci/main`。正本 `origin/main` `9533484` を包含：左0・右2）
- **12 の扱い（未着手・待機）**：基準コミット `9cea20f` の `main` には Codex 担当の A（01・02）がまだ入っていないため、分担表および依頼の条件（「main に Codex の 01・02 の修正が入ってから」）に従い、`database_android/web/pscube/data.mjs`・`viewer_bridge.mjs`・`meruhen_cloud_sync.gs` を含む 12 は今回は触らず待機とした。担当外ファイル（`site777_*`・`forward_validation.py`・`browser_import.py`・`viewer_main.dart`・`web/index.html`・`storage_report.mjs` 等）も一切未接触。
- **変更ファイル（10ファイル＋本記録）と方針**：
  1. **16（🌈の同じミリ秒内の順番・同時刻規則の統一）**：
     - 共通規則：イベントと同じく **時差付き ISO 時刻を小数6桁（マイクロ秒）まで比較** し、新しい方を採用する。小数6桁まで完全に同一時刻（時差表記違いを含む）の場合は後から来た方（`incoming`）を採用し、同じ状態（`on`）かつ同じ時刻文字列の再適用は無変更とする。
     - `database/core.py`：`_valid_rainbow_mark`・`pull_shared_rainbow`・`_merge_pending_rainbow_marks`・`set_rainbow`・`_newer_rainbow` をイベントと共通の `_event_time`（時差必須・小数6桁）へ統一。`_newer_rainbow` の `state(row)` も解除時に `rainbow: False` を残さない正規化にそろえた。
     - `share_viewer/data.mjs`：`isoTime`・`validMark`・`applyRainbowMarks`・`mergeMarks`・`markTime`・`rainbowTodayRows` でイベントと共通の `parseEventTime`・`compareEventTime`（小数6桁比較）を使うよう修正し、同時刻規則をそろえた。
     - `database_android/tool/viewer_drive_script.gs`：`postRainbow` と `validMarks` でイベントと共通の `parseEventTime`・`compareEventTime` を使うよう修正。
     - `database_android/tool/viewer_drive_script_readonly.gs`：`viewer_drive_script.gs` と同じ `EVENT_TIME`・`parseEventTime`・`compareEventTime` を導入し、`postRainbow`・`validMarks` の挙動を完全にそろえた。
     - 回帰試験：`database/tests/test_rainbow.py`・`database_android/tool/test_share_viewer.mjs`・`database_android/tool/test_viewer_drive_script.mjs`（両 `.gs` 対象）に、`.123900Z` 解除後に `.123100Z` 付与が届いた場合の解除保持・逆順到着・時差表記違いの同一時刻（小数6桁一致）・同内容再送無変更・時差なし拒否を追加。
  2. **14（B5 の低稼働集計で過去配列の毎日コピーを廃止）**：
     - `database_android/lib/variety_idle.dart`：比較・並び替えに要る最小の値（先頭日 `from`・最新の台 `latest`・件数 `count`・最大回転数 `maxGames`）だけを持つ `IdleRackSummary`（`fromRack`・`extend`・`spanDays`）を追加。既存の `IdleRack`・`idleVarietyRacks`・画面表示は変更なし。
     - `database_android/lib/variety_pages_check.dart`：`_runs` の保持型を `List<SlotRecord>` から `IdleRackSummary` へ変更し、`addDay` で配列複製をせず `O(1)` で1日進めるようにした。`_compareIdle` は従来どおり全件計算 `idleVarietyRacks` と `idleTexts` / `idleSummaryTexts` で照合する。
     - 回帰試験：`database_android/test/variety_pages_check_test.dart` に、180日連続低稼働（途中日の最大回転数499G・店の欠日3日）・欠台リセット・同台番の機種変更・しきい値境界（500G/1000G）を含む全件計算との全日一致試験を追加。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 16：PC（JST・UTC）の🌈小数6桁比較・同時刻規則・関連回帰 | 済 | `TZ=JST-9`（実測 `+09:00`）で `test_rainbow.py` ほか関連10本 **103/103 PASS**、`TZ=UTC`（実測 `+00:00`）で `test_rainbow.py`・`test_event_calendar.py` **41/41 PASS** |
| 16：共有カレンダー・Google スクリプト2本の小数6桁比較・同時刻規則・生成物整合 | 済 | `build_daily_learning.mjs --check`・`build_event_candidates.mjs --check`・`build_event_history_share.mjs --check` OK、`node --test`（`test_share_viewer`・`test_viewer_drive_script`・`test_viewer_drive_script_readonly`・`test_rainbow_today`・`test_variety_week`・`test_daily_learning`・`test_event_candidates`・`test_event_history_shared`）**115/115 PASS**、`stage_share_viewer.py` OK（20ファイル、版 `e062bcea6edb`） |
| 14：B5 低稼働の最小集計化・全件計算との一致（108/180日＋180日連続境界） | 済 | `flutter analyze --no-pub --no-fatal-infos` エラー・警告0、`flutter test --no-pub test/variety_pages_check_test.dart test/variety_idle_test.dart test/rainbow_marks_test.dart` **30/30 PASS**（試験用の一時 `assets/database_seed.json` は確認後に削除済み） |
| PC 全試験（`selenium` 依存・WebView2 含む）・Playwright 実ブラウザ試験・全体ゲート（`check_before_build.sh`） | 未確認 | クラウド担当範囲の関連単体試験のみ実行。PC 側で `main` 取り込み後に全体ゲートで確認する |
| 12（共有イベントの受理条件統一） | 未着手（待機） | Codex の 01・02 が `main` に入ってから着手する |
| Google スクリプト貼り替え・Web 公開・実機（iPhone）確認 | 未実施・未確認 | Google スクリプトは自分で貼り替えていない。Web 公開・APK 更新なし |

- **配布・反映が必要な項目（取り込み後の手順）**：
  - **Google スクリプト（利用者の貼り替えが必要、`GOOGLE_SCRIPTS.md` 手順・既存デプロイ更新）**：
    - `database_android/tool/viewer_drive_script.gs`（改行そろえ SHA-256 先頭12文字：`42b15911cc93`）
    - `database_android/tool/viewer_drive_script_readonly.gs`（改行そろえ SHA-256 先頭12文字：`fabdb744fec4`）
  - **共有カレンダー（`database-share`）**：`share_viewer/data.mjs` を変更したため、`stage_share_viewer.py` による再公開が必要。
  - **閲覧ページ（`database-viewer`）**：`variety_pages_check.dart`・`variety_idle.dart` を変更したため、取り込み・全体ゲート後に再公開が必要。
  - **PC アプリ**：`database/core.py` を変更したため、取り込み後に `database/start.cmd` 再起動で反映（EXE 不要）。Android APK は指示待ちで未更新。


### 2026-12-17 Gemini（クラウド）：Codex 点検の 12（Google と閲覧ページで共有イベントの受理条件を統一・既存不整合を黙って消さず通知）

- **依頼**：利用者「12やって」（Codex の点検22件 `../outputs/codex-review-20261217/報告.md` の項目 12）。作業前に正本 `imakurudev-eng/database`（`9533484`）と `keyanbaitian6-cell/database-ci`（`d11d054`）の両 `main` を取得し、新しい `database-ci/main` を基準に独立ワークツリーで実施した。Codex の未コミット差分（`data.mjs` 579〜592行・`meruhen_cloud_sync.gs` 1556行付近）および先の `cloud/20261217-review-16-14`（`viewer_drive_script.gs` 234〜242・321行）とは変更箇所が分離しているため競合しない。担当外ファイル（`site777_*`・`forward_validation.py`・`browser_import.py`・`viewer_main.dart`・`web/index.html`・`storage_report.mjs` 等）は一切未接触。
- **ブランチ名**：`cloud/20261217-review-12`（`imakurudev-eng/database` へ push。`main` への push・PR 作成なし）
- **基準コミット**：`d11d054cb38f7b148f6f62ababd19543b4483b77`（`database-ci/main`。正本 `origin/main` `9533484` を包含：左0・右10）
- **変更ファイル（8ファイル＋本記録）と方針**：
  - **統一した受理条件（4点）**：
    1. **実在する日付**：`YYYY-MM-DD` かつ `0000-` 不可、`Date` 往復で実在日を確認（`2026-02-30`・平年 `2026-02-29`・`2026-13-40` を拒否、うるう年 `2024-02-29`・`2026-02-28` は許可）。`updated_at` の日付部・時刻（`00-23`/`00-59`/`00-59`）・時差（`00-23`/`00-59`）も同様に検証。
    2. **`+09:00` の時差の形**：時差必須（時差なし拒否）。短縮表記 `+0900` は `+09:00` の形に正規化して保持・出力（既存の `test_viewer_drive_script.mjs:326` を維持しつつ Dart 側とも整合）。
    3. **店舗コード**：P’s CUBE（`pscube-events`・`web/pscube/data.mjs`・`viewer_bridge.mjs`）は `/^c\d{1,39}$/` に統一。メルヘンは `meruhen_cloud_sync.gs` が `MERUHEN_STORES`、`viewer_drive_script.gs` の `events` は既存5,002件上限試験と互換の `/^[a-z0-9]{1,40}$/` を維持。
    4. **削除の `null`**：共有イベントの削除は明示的な `name === null` のみ（`name` 欠損 `undefined`・空文字・空白のみ・制御文字 `[\u0000-\u001f\u007f]`・60文字超を拒否）。`data.mjs` の `validateData`／`cleanEventName` は既存バックアップ互換（`'' -> null`）を保ちつつ `name` 欠損を拒否。
  - **既存の不整合を黙って消さず、通知する仕組み**：
    - `database_android/tool/viewer_drive_script.gs`：保存済み共有ファイルに既存の不整合（例：`2026-02-30`）があるとき、元ファイルを一切書き換えずに保持し、不整合件数と先頭例を含むエラー応答で通知する。
    - `database_android/tool/meruhen_cloud_sync.gs`：`meruhenValidDateEvent` に `meruhenValidDay`・`meruhenEventTime`（時差必須＋`+09:00` 正規化）・`name === null`・制御文字検査を適用。不整合なイベントを除外するときは元バックアップを保持したまま `console.log` にファイル名・件数・先頭例を通知する。
    - `database_android/web/pscube/data.mjs`：`pscubeEventTime`・`normalizeEventTime`・`eventScope`・`validateDateEvents` を更新し、共有ファイル用の `partitionSharedDateEvents(raw)` を追加。
    - `database_android/web/pscube/viewer_bridge.mjs`：`mergeShared` で `partitionSharedDateEvents` を使い、1件の不整合で正常な他イベント一式が取り込めなくなる不具合を解消。既存の不整合は黙って消さずに `console.warn`・`localStorage`・画面上部の閉じるボタン付き通知バナー（`data-role="pscube-shared-events-notice"`）・`bridge.sharedEventsNotice()` で通知し、不整合0件の共有ファイルを読んだら通知を解除する。
    - `database_android/tool/pscube_cloud_sync.gs`：`node database_android/tool/build_pscube_cloud_sync.mjs` で生成元 `data.mjs` のイベント検証変更を同期（`test_pscube_cloud_sync.mjs:232` 一致維持）。
  - **再発防止試験**：`database_android/tool/test_viewer_drive_script.mjs`・`database_android/tool/test_meruhen_cloud_sync.mjs`・`database_android/tool/test_pscube_data.mjs` に実在日・`+0900`→`+09:00` 正規化・店舗コード・削除 `null`・既存不整合の保持と通知（および正常イベント一式の取り込み維持）を追加。

| 要件 | 結果 | 証拠 |
|---|---|---|
| Google スクリプト2本＋生成物整合（`viewer_drive_script.gs`・`meruhen_cloud_sync.gs`・`pscube_cloud_sync.gs`）と閲覧ページ（`data.mjs`・`viewer_bridge.mjs`）の受理条件統一・既存不整合通知 | 済 | `build_daily_learning.mjs --check`・`build_event_candidates.mjs --check`・`build_event_history_share.mjs --check` OK、`node --test` 関連9本（`test_viewer_drive_script`・`test_viewer_drive_script_readonly`・`test_meruhen_cloud_sync`・`test_pscube_data`・`test_pscube_cloud_sync`・`test_site777_import`・`test_viewer_parts`・`test_release_info`・`test_pscube_sync`）**198/198 PASS** |
| PC 全試験（`selenium` 依存・WebView2 含む）・Flutter 全試験・Playwright 実ブラウザ画面試験・全体ゲート（`check_before_build.sh`） | 未確認 | 変更対象の JS・GAS 単体試験のみ実行。PC 側で `main` 取り込み後に全体ゲートで確認する |
| Google スクリプト貼り替え・Web 公開・実機（iPhone）確認 | 未実施・未確認 | Google スクリプトは自分で貼り替えていない。Web 公開・APK 更新なし |

- **配布・反映が必要な項目（取り込み後の手順）**：
  - **Google スクリプト（利用者の貼り替えが必要、`GOOGLE_SCRIPTS.md` 手順。`viewer_drive_script.gs` は既存デプロイを新バージョン更新、同期スクリプトは設定行を引き継いで保存）**：
    - `database_android/tool/viewer_drive_script.gs`（本ブランチ単体の改行そろえ SHA-256 先頭12文字：`8cc30fb66b5d`。`cloud/20261217-review-16-14` と両方マージしたあとの最終版で貼り替える）
    - `database_android/tool/meruhen_cloud_sync.gs`（本ブランチ単体：`417aaad5fb1c`。Codex の 01・02 と両方マージしたあとの最終版で貼り替える）
    - `database_android/tool/pscube_cloud_sync.gs`（本ブランチ単体：`c2608b29e16a`。Codex の 01・02 と両方マージしたあとの最終版で貼り替える）
  - **閲覧ページ（`database-viewer`）**：`web/pscube/data.mjs`・`web/pscube/viewer_bridge.mjs` を変更したため、取り込み・全体ゲート後に再公開が必要。共有カレンダー・PC アプリ・Android APK は今回未変更。

### 2026-12-17 Codex：サイトセブン確定値の統合と閲覧ページのタブ間保存（点検 01・02・05・06・22）

- 点検報告の基準は `9533484`。修正 A・B は、両リモートの履歴を含む `database-ci` の `d11d054` を基準に、コードを `de0b768` にまとめて隔離作業ツリーで検証した。検証中に送信先へ届いた `d6594e1` の変更は共同作業記録だけだったため、それを基準に載せ直して `6eab451` とした。検証した版との Git 差分がこの記録に限られることを確認した。
- 01・02 では、閲覧の `web/pscube/data.mjs` が、サイトセブンの確定前の記録を置き換えられるときは回転数の比較より新しい取得を優先する。PC の `pscube_import.py` と同じく、同じ鍵で画像のハッシュとゼロ線が一致し、新旧とも曲線がある場合に詳しい点列を保つ。新しい曲線が不明ならその理由を保持する。正規記録・確定済み記録の優先規則と、同じ表・同じ画像の推定差枚だけを補う規則は継続。Google 履歴方式の PC 入力は `viewer_history_adapters.js` からサイトセブンの曲線を共通処理へ渡す。`build_pscube_cloud_sync.mjs` で `pscube_cloud_sync.gs` を再生成した。生成物の一致を保つためメルヘン用の生成物も更新し、共通ファイル内の P’s CUBE 用関数だけに差がある。
- 05 では、閲覧の🌈を `rainbow_marks` 用の IndexedDB トランザクションで、直前に読んだ内容と照合して保存する。競合時は最新の印と再統合し、明示的な付け外しは同じ台の直前の操作より新しい時刻で最大3回試す。本体は再保存しない。
- 06 では、手動ファイル読み込み時に端末のイベント・削除印と `data_rev` を同じ読み取りで取得する。競合時は選んだ台データに最新のイベント・削除印を当て直す。読み取り失敗や3回の競合では保存を見送り、画面に理由を出す。
- 22 では、共有イベントの保存が3回競合したら、閲覧中のタブの「更新・差枚の取得状況」に未反映と競合回数を表示する。🌈とイベント別候補の取得は続ける。
- P’s CUBE 用 `pscube_cloud_sync.gs` は、利用者が履歴方式の設定 `PSCUBE_HISTORY_VIEWER = true` を保って貼り替える必要がある。今回の5件を閲覧ページへ反映するには、`stage_viewer.py` を通したメルヘン版・P’s CUBE 版の再公開が必要。Google の貼り替え、閲覧ページの再公開、実 Google・対象サイト・利用者の端末での確認は未実施。
- 検証経緯。最初の基準 `4fdfe48` のゲートは、別担当の修正が送信先に入った時点で中断した。`e3133b8` に載せ直した直後は、隔離作業ツリーに試験用の初期データがなく、PC と UTC の試験は通ったが Flutter の試験・解析・ビルドが失敗した。`.github/workflows/regression.yml` と同じサンプルを追跡対象外の `database_seed.json` に配置した。Node.js 26・2本並列の全体ゲートでは JavaScript 110/111 本が合格し、`test_viewer_drive_hold_browser` の両タブ完了後に `drive_halt` が残った。この場面は共有イベント・🌈の入力を返さず、該当の製品ファイルと試験は今回の差分に含まれない。同じ閲覧ビルドで Node.js 24 の単独再確認は合格したため、全体ゲートを Node.js 24・標準の直列実行で確認した。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 01 同じ鍵・別の鍵で回転数が減る・同じ・増える確定取得を優先し、正規・確定済みの台を保護 | 済 | PC の `test_pscube_import.py`、閲覧と Google 履歴方式の `test_site777_import.mjs`。3経路で各6条件。既存の正規記録の優先試験も合格 |
| 02 別画像の旧曲線を引き継がず、同じ画像の簡略曲線と曲線不明を扱う | 済 | `test_site777_import.mjs`、`test_pscube_import.py`。生成物と生成元の一致および Google 履歴方式の回帰試験も合格 |
| 05 2タブの🌈を保持 | 済 | `test_viewer_rainbow_browser.mjs`。別の台の未送信の印、同じ台の付け直し、共有送信失敗、再読み込み、本体の同一性を確認 |
| 06 手動読み込み中に別タブで改名・解除したイベントを保持 | 済 | `test_viewer_import_browser.mjs` の2版。選んだ台データが保存され、別タブの改名・削除印が残ることと、イベント読み取り失敗時の本文保護を確認 |
| 22 共有イベントの競合による未反映を診断に表示 | 済 | `test_viewer_conflict_and_timeout_browser.mjs` の6場面。3回競合しても別タブの本体を保ち、未反映を表示し、残りの共有読み込みを続ける |
| ビルド前の全体ゲート | 済 | `bash database_android/tool/check_before_build.sh` が **ALL PASSED**。Windows、Python 3.14.6、UTCオフセット +09:00 実測、Node.js 24.22.1、Playwright 1.62.1。PC 1,657件、UTC 31件、Flutter 980件、静的解析、閲覧と共有のステージ、JavaScript 111本。ログは `../outputs/codex-fixes-20261217/gate-node24/` |
| 配布と実機 | 未実施・未確認 | ソースは `python tools/push_ci.py` で12月後半の `keyanbaitian6-cell/database-ci` の `main` へ A・B と本記録をまとめて送る。Google と閲覧ページの反映、iPhone 実機の確認は上記のとおり |

## 2026-12-17 朝 Gemini の 16・14・12 の取り込み、Codex の A・B との合流、公開・Google スクリプト4本の貼り替え（Claude）

- 依頼：利用者が Gemini の引き継ぎ文を貼った（`cloud/20261217-review-16-14` `ecd0a27`、`cloud/20261217-review-12` `9a74577`）。取り込み・全体ゲート・公開・Google スクリプトの貼り替え（12/17 未明に利用者「スクリプトの張り替えあるときはやっていいからね」）。途中で利用者が Codex の完了報告（A・B、`96c1dcc` 送信済み）を貼った。
- 取り込み：作業フォルダに Codex の作業中の差分があったため、別フォルダ（worktree `C:/w/gem`、ブランチ `merge/gemini-20261217`）で `d6594e1` に2本を merge。ぶつかりは `AI_COLLABORATION.md`（追記どうし、両方残した）と `test_viewer_drive_script.mjs`（16 と 12 の試験どうし、両方残した）だけ。その後 Codex の `96c1dcc` も merge（ぶつかりは共有記録だけ。`meruhen_cloud_sync.gs`・`pscube_cloud_sync.gs`・`web/pscube/data.mjs` は自動で合わさった。`build_pscube_cloud_sync.mjs --check`・`build_viewer_parts.mjs --check` OK）。
- **1回目の全体ゲート（Codex 合流前）で `test_pscube_browser` が落ちた**：12 で `web/pscube/viewer_bridge.mjs` に足された通知の帯（`position:fixed;top:0;z-index:99999`）が Flutter の上の「戻る」ボタンに重なり、押せずに30秒で止まった（試験の偽 Drive が共有イベントの呼び出しにも台データを返すため「形式が合わない」の帯が出た）。利用者に聞き、**「帯は出さない」**と決まった（新しい画面要素を利用者の確認なしに足さない決まりにも当たる）。`e708aa2`：帯を作る部分を外し、知らせは localStorage・console・`sharedEventsNotice()` だけに残す。`test_pscube_browser.mjs` に「帯が画面に無い」ことの確認を足した。`test_pscube_data` 20件合格。
- 2回目の全体ゲート（`6cae1e1`＝Gemini 2本＋帯の直し＋Codex の A・B、`CHECK_BUILD_WORK=/c/w/cbw-gem`）：**ALL PASSED**。PC 1,658・UTC 31・Flutter 981・analyze（infos のみ）・閲覧ページの作成と stage・共有ページの stage（版 `a8862845888b`）・JS 111。そのあと `GOOGLE_SCRIPTS.md` だけのコミット `57fc3de`（利用者「今後もスクリプト張替えの際はdevを開いてね」：貼り替えは Chrome の「dev」〔`Profile 1`〕で行う、に書き換え）。
- 送信：`py -3 tools/push_ci.py`（日本時間 07:17、`database-ci` `96c1dcc..57fc3de`）。CI 49918994449 は記録時点で実行中。一時ブランチ2本は `imakurudev-eng/database` から削除した。作業フォルダの main も `57fc3de` へ進めた（Codex の作業中の差分は送信済みで、残っていた `viewer_drive_script*.gs` は改行だけの差＝中身は HEAD と同じことを確かめてから戻した。`share_viewer/capture_health.mjs` の改行だけの差は残してある）。
- 公開：閲覧ページ `database-viewer` `b302148`（`index.html`・`main.dart.js`・`pscube/data.mjs`・`pscube/viewer_bridge.mjs`）、共有カレンダー `database-share` `1496da4`（版 `a8862845888b`、9ファイル）。Pages 49919113620・49919123553 成功。配信中の `pscube/viewer_bridge.mjs`・`pscube/data.mjs`・`data.mjs?v=a8862845888b`・`sw.js` は公開物と SHA-256 一致（改行をそろえて比べた）。
- **Google スクリプト4本の貼り替え**（Claude in Chrome、`dev` プロフィール、`/u/1/`。どれも貼る前の中身が前回の版と一致＝手での変更なし。設定の行もリポジトリと同じ値だったので、リポジトリの版をそのまま貼った。改行をそろえた SHA-256 先頭12文字）：
  - 自分用閲覧：前 `0c546c4325a9`（`f2db2c2`）→ 新 `96f580e93569`（`57fc3de`）。既存デプロイを新バージョンで更新、**バージョン35**（7:20）。
  - 読み取り専用：前 `e31a53c7b017` → 新 `fabdb744fec4`。**バージョン28**（7:22）。
  - P-STATION自動同期：前 `ae9024083ba2`（`2297611`）→ 新 `880325ad9d6a`（Codex の A と Gemini の 12 を含む）。デプロイ無し（トリガーで動く）、保存のみ。
  - メルヘン用：前 `3ce35550d748`（`c4bc9ca`）→ 新 `028a90952257`（12 と、間の `2297611` の部品の作り直しを含む）。デプロイ無し、保存のみ。
  - 4本とも開き直して新しいハッシュのまま残っていることを確かめた。「新しいデプロイ」は使っていない。クリップボードは空にし、タブは閉じた。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 2本の取り込み | 済 | `371589a`・`851e8d4`（ぶつかり2ファイル、両方残した） |
| ゲートで見つかった帯の問題 | 済（利用者の決定で帯を外した） | `e708aa2`、`test_pscube_browser` に確認を追加 |
| 全体ゲート | 済 ALL PASSED | PC 1,658・UTC 31・Flutter 981・JS 111（`6cae1e1`） |
| 送信・一時ブランチの削除 | 済 | `57fc3de`、CI 49918994449（記録時点で実行中） |
| 閲覧ページ・共有カレンダーの公開 | 済 | `b302148`・`1496da4`、配信のハッシュ一致 |
| Google スクリプト4本 | 済 | 上のハッシュとバージョン35・28 |
| PC アプリ | 未（利用者） | `database/core.py`（16）が変わったので `database/start.cmd` で起動し直すと反映 |
| iPhone 実機・実 Google の動き | 未確認 | 次の同期・更新のあとに見る |
| APK | 未更新（利用者の指示待ち） | 14 の Dart はAPKにも入るが作っていない |

- 次：CI 49918994449 の結果を確かめる。Claude の 15（半角カナ）は Codex の B が入ったので着手できる。

## 2026-12-17 朝 点検 15（半角カナの機種名が残る診断と読み上げ）の直し（Claude）

- 依頼：分担の Claude の残り 15。Codex の B（`viewer_main.dart`）が入ったので着手した（利用者「はいお願いします」）。
- 直し（`fb760b8`）：
  - `database_android/lib/capture_health_ui.dart`：「更新・差枚の取得状況」に出す行をすべて `displayMachineName` に通して表示する（照合の「一致しない」例＝`storage_report.mjs` の4行や、同期の状況に入る保存したままの機種名が、長町南・P-STATION では半角カナで□になるため）。元の文字列・照合・保存は変えない。Android アプリも同じ画面を使う（全角にそろうだけ）。
  - `database_android/lib/recommendations_view.dart`：4大おすすめの顔文字ボタンの読み上げラベル（`FaceMenuButton.label`）の機種名を `displayMachineName` に通す（見出しは前から変換済み）。
  - `storage_report.mjs`・`viewer_main.dart` は変えていない（表示の直前の1か所で変換する方が、診断の行が増えても漏れない）。共有カレンダーは端末の字体で出るので対象外（AGENTS.md）。
- 試験：`capture_health_ui_test.dart` に半角カナ・半角中点入りの診断行が全角で出ること、`recommendations_test.dart` に顔文字ボタンの読み上げが全角になること、を足した。どちらも直す前のコードで落ちることを確かめた（2件失敗）。直したあと3ファイル13件合格、analyze 問題なし。
- 全体ゲート（`fb760b8`、worktree `C:/w/fix15`）：**ALL PASSED**。PC 1,658・UTC 31・Flutter 983・JS 111。
- 送信：`py -3 tools/push_ci.py`（日本時間 08:08、`database-ci` へ `fb760b8`）。前の送信 `57fc3de` の CI 49918994449 は3ジョブとも成功。
- 公開：閲覧ページ `database-viewer` `fddea56`（`main.dart.js` だけ）。Pages 49928486600 成功、配信中の `main.dart.js` は公開物と SHA-256 一致（`f31769de5d9e`）。共有カレンダーは中身が変わらない（ゲートの版の印が改行の違いで `bc17bbf347fc` になっただけ）ので公開し直していない。Google スクリプトは .gs を変えていないので貼り替え不要。APK は未更新（利用者の指示待ち）。
- 未確認：iPhone 実機での表示（半角カナの例が出るのは照合が「一致しない」ときだけ）。
- これで Claude の受け持ち（03・04・07・08・09・13・15・17・18、10・11・19 はもう1つの Claude の会話）はすべて済み。
- **利用者の確認予定（12/17 朝、利用者「更新のあとに見る」）**：次の取り込み・同期のあとに iPhone で①「更新・差枚の取得状況」の照合が 0:44 より新しい時刻で一致（一致しないなら例の機種名が全角か）②イベントを1つ保存してエラーが出ない（12 で Google 側の受け付け条件を厳しくしたため）③🌈を付け外しして開き直しても残る。PC アプリは `database/start.cmd` の起動し直しで 16 が入る。結果を聞いたらここに書く。

## 2026-12-17 朝 点検 20・21 の片付け（Claude）

- 依頼：見送っていた 20・21 を、利用者「片付けて」。
- **20（CI で Ubuntu・UTC のイベント試験が二重）**：**変えないことにした**。`pc (ubuntu-latest, UTC)` が PC の全試験を UTC で流し、`full` の全体ゲート（`TZ=Asia/Tokyo`）の中の `pc-event-timezone-utc` が `test_event_calendar.py`（31件）だけをもう一度 UTC で流している。重なるのは確かだが、ゲートのその段は手元では日本時間の PC で UTC を確かめる唯一の場所なので残す必要があり、CI だけ外しても縮むのは約2秒（12/17 のゲートで 31件 1.8〜1.9秒）。ジョブの分数は分単位の切り上げなので、無料枠の消費はほぼ変わらない。点検の報告の案（「現状は削減しない」）とも同じ。`regression.yml`・`check_before_build.sh` は触っていない。
- **21（文書の記述が古い）**：文書だけ直した（CI は動かない）。
  - `AGENTS.md`「今後の予定・約束」の段階B：「次は、iPhoneでB3の一致と…B3の切り替え・B4」を、12/17 時点の状態（B0〜B5 実装・公開済み、切り替えたのはカレンダー〔B1〕だけで B2〜B5 は照合だけ、12/17 0:44 の iPhone の診断で B0〜B4 一致・途中で終わった0回、次は B6 の照合→B2〜B5 の切り替えを B7 と一緒に）に書き換えた。
  - `AGENTS.md`「今後の予定・約束」の P-STATION の前向き検証：23:30〜23:59 に取り込みが最後まで終わったときは印を残し、翌0時〜9時に PC アプリが開いていれば自動で実行する経路（`forward_validation.start_pending`。5分おきの確認・取り込み窓が閉じたとき・アプリを閉じるとき、9時までに失敗したら1回だけやり直す〔`MAX_PENDING_ATTEMPTS = 2`〕）を足した。コード（`forward_validation.py` の `start`・`start_pending`、`app.py` の呼び出し）で確かめた。
  - `VIEWER_DAY_STORE.md`：見出しが「未公開」のままだった B1の切り替え・B3・B4 に、公開済みと 12/17 の iPhone の診断で確かめたことを足した（B4 は `665436e` が 12/2 の公開 `cca1cff` に入っていることを `git merge-base` で確かめた）。B5 の節に、12/17 の診断で B5 の照合は15回・途中で終わった0回、一致の行そのものは写真の外で未確認、を足した。
- これで Codex の点検 22件はすべて片付いた（20 は変えないと決めて記録）。

## 2026-12-17 朝 今日の点検以外の改善点の洗い出し（Claude、利用者「今日の修正以外も改善点あればなおして」）

- 冒頭の「いま生きている引き継ぎ」の古い2行（Chrome のプロフィール→「dev」、担当8 の段階B の状態）を今に合わせた。
- PC の `database/data/errors.log`（12/7〜12/17）を種類ごとに数えた：`meruhen.no_racks` 27（12/8 0時台の1機種の繰り返しだけで、それ以降なし）、`meruhen.save.db_busy` 9、`ports.exhausted` 8、`meruhen.save.graph` 8、`meruhen.save.table` 7、`forward.auto` 1。
  - `db_busy`：朝の一括取り込みで保存が最大32秒待たされたが、どれも保存できている。12/4 に利用者の決定で入れたやり直し（`PatientStore`、最大300秒）が働いた結果で、不具合ではない。
  - `meruhen.save.graph`（グラフの数値がまだ出ていない）・`save.table`（日付・対象の一覧が違う）：取り込みの決まりどおりに止めたもの。12/16 19:56 の日付違いは、夜に前の営業日（12/15）を選んだまま当日の表示を保存しようとしたもの。
  - **`ports.exhausted`（Windows の TCP・UDP の使い捨ての番号が足りない、12/8〜12/16 に8回）**：`data/logs/ports.log` の、その瞬間の記録を集計した。プログラム別の使用数は WebView2 でも 30〜70 程度と多くない。一方、終わったばかりの接続（TIME_WAIT）の大半が **DNS（53番）への TCP 接続**で、ルーター（192.168.0.1:53）とプロバイダの DNS（IPv6）あてに数百〜1,500件あった（12/8・12/10・12/12・12/15・12/16）。番号の範囲は既定（49152 から 16384 個）。DNS を TCP で大量に引く何かがあるらしいが、どのプログラムかは TIME_WAIT からは分からない。コードの直しではなく PC・回線側の調べ物になるので、進めるかを利用者に聞いた。

### 2026-12-17 朝 ポート不足（`ports.exhausted`）の原因調べ（Claude、利用者「お願い」。読むだけ・設定は変えていない）

- **時間の流れ**（12/15 6:21〜6:40、`ports.log`）：取り込み窓の見張りが始まった1分後（6:22:32）から、DNS（53番）への TCP 接続の TIME_WAIT が30秒ごとに 12→214→458→731→1,140→1,312→1,426→1,504 と増え、窓が開いている間ずっと 800〜1,500 のまま。TIME_WAIT は約120秒残るので、**取り込み中は1秒に約12回 DNS を TCP で引いている**計算。取り込みが無い今（12/17 朝）は 120秒で約23件（1秒に約0.2回）。
- **誰が引いているか**：TIME_WAIT にはプログラムが残らないので、今この場で20秒、TIME_WAIT 以外の DNS への TCP 接続を50ミリ秒ごとに見た。`chrome.exe` と `ChatGPT.exe`（どちらも Chromium）が、ルーターとプロバイダの DNS へ直接 TCP でつないでいた。Windows の DNS の仕組み（svchost）ではなく、**Chromium が自前の DNS の仕組みで、しかも TCP で引いている**。取り込み窓の WebView2 も Chromium なので、取り込み中の大量の TCP の DNS はこれと同じものと見られる（取り込み中の持ち主は未確認）。
- **TCP になる理由は「DNS の答えが長い」ではない**：ルーター（192.168.0.1）とプロバイダの DNS（IPv6）に、UDP で A・AAAA・HTTPS を、`www.google.com`・`www.microsoft.com`・メルヘン・サイトセブンのホスト名で問い合わせた。どれも答えの切り捨ての印（TC）は無い（サイトには接続していない。DNS への問い合わせだけ）。
- **番号の範囲は既定どおり**：TCP・UDP とも 49152 から 16384 個。予約で外れているのは TCP・UDP とも数百だけで（WSL・Hyper-V の分）、範囲を食いつぶしてはいない。`TcpTimedWaitDelay` は既定。
- **不足は30秒ごとの見張りの合間の数秒に起きている**：Windows の記録（System・Tcpip）では12/6以降に UDP の不足（4266）6回、TCP の不足（4231）5回。見張りの数は最大でも TCP 約1,700・UDP 約120で、16,384 に届く瞬間は見えていない。
- **見立て（未確認）**：Chromium は、DNS の UDP の送り元の番号が十分ばらついていない、または UDP の口を開けない（番号の不足など）と判断すると、毒入れの対策で DNS を TCP に切り替える作り（`DnsUdpTracker` の low entropy）がある。いったん番号が足りなくなると、Chromium 系（取り込み窓・Chrome・ChatGPT のアプリ）が TCP で DNS を引き続け、TIME_WAIT が積み上がり、また足りなくなりやすい、という悪循環の可能性。最初の一気の不足を起こしているプログラムはまだ分からない。
- **案（利用者に相談）**：
  1. 取り込み窓の WebView2 に、Chromium の自前の DNS を使わず Windows の DNS の仕組みを使わせる起動の指定（`--disable-features=AsyncDns`）を足す。Windows 側は窓どうしで答えを使い回すので、問い合わせが減る見込み。取り込みのブラウザを変えるので、`CAPTURE_APP_DEVELOPMENT.md` を読み、偽のサイトの実 WebView2 で確かめてから入れる。効果は次の取り込みの `ports.log` の DNS の TIME_WAIT で見る。サイトへのアクセスは増えない。
  2. 見張り（`port_watch.py`）に、取り込み中だけ DNS への TCP 接続の持ち主を短い間隔で数えて残す。1 の前に「本当に取り込み窓か」を確かめられる。
  - Windows の設定（TIME_WAIT の秒数など）を変えるのは、PC 全体に効き管理者の権限が要るので勧めない。

### 2026-12-17 朝 ポートの見張りに「DNS を TCP で引いているプログラム」を足した（Claude、利用者「お願い」＝案2→案1の順）

- **変えたもの**：`database/port_watch.py`。見張り（取り込み窓が開いている間30秒ごと、不足の記録のあとは5秒ごと）の1回ごとに、3秒間・50ミリ秒ごとに Windows の TCP の一覧（`GetExtendedTcpTable`、IPv4・IPv6、1回約17ミリ秒）を読み、DNS（53番）への TIME_WAIT 以外の接続を（PID・自分のポート）で1本ずつ数えて、`ports.log` の各行に `dns_tcp_top`（[名前, PID, 本数] の上位5）と `dns_tcp_seen`（合計）を足す。読めなかったら `dns_tcp_error` を残し、ほかの数えは続ける。Windows 以外では何もしない。見張りは別の糸なので画面は止まらない。サイトへのアクセスは増えない（自分の PC の一覧を読むだけ）。
- **試験**（`database/tests/test_capture_diagnostics.py`、+3件）：同じ接続を1本に数え TIME_WAIT・PID 0 を数えない／`snapshot` が持ち主の名前を引き、読めなくても続ける／Windows で自分が開いた待ち受け（IPv4・IPv6）が正しいポート・PID で見える。直す前の版で4件落ち（Windows 以外の空の確かめを含む）、直したあと `test_capture_diagnostics` 34件合格、PC 全試験（`TZ=JST-9`）OK、py_compile 問題なし（pyflakes はこの環境に無く未実行）。
- **実機**：この PC で40秒・20ミリ秒ごとに数えると、`ChatGPT.exe` の DNS の TCP 接続を3本捕まえた（取り込み中ではない）。
- **送信**：`34bca41` を `database-ci` へ。CI 49948375712 は3ジョブとも成功。
- **起動し直し**：12/17 11:40 に Claude が `start.cmd` で PC アプリを起動した（利用者「起動し直していいよ」。その前はアプリは閉じていた）。利用者「取り込みのあとに見て」→ 次の取り込みのあと、Claude（または気づいた AI）が `ports.log` の `dns_tcp_top` を見て利用者に伝える。
- **次**：利用者が PC アプリを `start.cmd` で起動し直したあとの次の取り込みで、`ports.log` の `dns_tcp_top` に WebView2（`msedgewebview2.exe`）が出るかを見る。出たら案1（取り込み窓の WebView2 に Windows の DNS の仕組みを使わせる起動の指定）を、`CAPTURE_APP_DEVELOPMENT.md` を読んでから入れる。出なければ、出たプログラムを利用者に伝える。

## 2026-12-17 昼 改善点の洗い出しと小さな直し（Claude、利用者「何かすること見つけて」→「色々見つけて全部修正かけて」）

- 基準：手元 main `16ff780`（`database-ci` の main と同じ。`push_ci.py --dry-run` で確認）。作業フォルダの `share_viewer/capture_health.mjs` は改行コードだけの差（`git diff --ignore-cr-at-eol` で中身の差なし）で、Claude の変更ではないので触っていない。
- **調べたこと**：
  - Flutter `flutter analyze`：34件、すべて info（書き方の指摘。`if` の波かっこ・`?` の書き方・相対 import・`DropdownButtonFormField.value` の非推奨1件）。動きの不具合は無し。直していない（他の AI と同じファイルを触るぶつかりの元になるだけで、効果が無いため。`value`→`initialValue` は再描画のときの動きが変わりうるので、触るなら画面の試験と一緒に）。
  - Python（pyflakes を作業用フォルダにだけ入れて実行。プロジェクトの環境は変えていない）：使っていない import 15個・使っていない変数2個・置き換えの無い f 文字列1個。どれも他のファイル・試験から参照されていない（`module.name` と差し替えの文字列を grep で確認）。下のとおり直した。`daily_learning_ui.py` の `status_parts` は `# noqa: F401`（わざと残す印）なので残した。試験用の smoke の f 文字列3個は動きに関係ないので残した。
  - JS：`share_viewer/*.mjs`・`database_android/web/**.mjs`・`database/assets/*.js` の27ファイルを `node --check`、構文の誤りなし。
  - 過去の点検（12/2・12/3・12/13）の「未対応」は、どれも利用者の判断で現状維持と決まったもの。12/3 の「同期フォルダに書き出し途中の一時ファイルが残る」は、今の同期フォルダ（`G:/マイドライブ/database共有`）に `.tmp` が1つも無く、直しが効いている。
  - 引き継ぎの「12/16：`database-ci` を正本に追いつかせる」は済んでいた（`database-ci` の main ＝ 手元 `16ff780`）ので、冒頭の欄から外した。
  - ポート不足の調べ（`dns_tcp_top`）：PC アプリを起動し直した 11:40 以降に取り込みが無く（`ports.log` の最終更新 0:34）、まだ見られない。
- **直したもの**（動きは変わらない。使っていない名前を消しただけ）：`database/app.py`（import 2・変数 `blue`）、`browser_import.py`（import 1、関数内の import 2か所）、`collector.py`（2）、`daily_learning.py`（1）、`daily_learning_runtime.py`（4）、`event_candidates.py`（変数 `bb`）、`pscube_import.py`（`shutil`）、`site777_import.py`（`unquote`）、`tools/split_ai_collaboration.py`（f 文字列）。
- **大事な発見：段階B の B6 の対象がずれている**（`VIEWER_DAY_STORE.md` にも追記）：
  - 予定表の B6「候補検証・過去の評価（`next_day_backtest.dart`・`focus_validation.dart`）」の2ファイルは、`tool/*.dart`（手元の検証ツール）と試験からしか読まれていない。閲覧ページ（`viewer_main.dart` から import をたどった64ファイル）には入っていない。閲覧ページの「検証候補」画面（`pscube_validation_page.dart`）は保存済みの候補ファイルを出すだけで、記録から計算し直さない。
  - 代わりに、閲覧ページで全記録（`all`・`data.records`）を受け取るのに B1〜B5 のどれにも入っていない画面がある：**答え合わせ**（`AnswerCheckPage`。全部の日について、前の日の翌日候補〔B4 と同じ `dayCandidates`〕とその日の採点〔B2 と同じ `scoreRecord`〕を組み合わせる）、**日別差枚**（`DailyNetPage`、全日）、**店の入れ方**（`StorePatternPage`、全日）、**探索の予想**（`ExploratoryForecastPage`、直近5日など）、**候補一覧**（`CandidateListPage`、P-STATION の機種コード）、**日次学習**（`DailyLearningPage`）。B7 で起動時の全件読み込みをやめるには、これらも日別の読み込みで同じ値になることを確かめる必要がある。
  - **利用者の決定（12/17 昼）**：B6 を「答え合わせ・日別差枚・店の入れ方・探索の予想・候補一覧・日次学習の照合」に決め直す（利用者「6画面で決め直す」）。まず答え合わせから実装する（照合だけで、画面の値は替えない）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 静的解析で見つかった不具合を直す | 済（不具合は無く、使っていない名前だけ） | pyflakes の残り1件（noqa）、flutter analyze info のみ、node --check 27件 |
| 直しで動きが変わらない | 済 | PC全試験 1,661件 OK（`TZ=JST-9 .venv python -m unittest discover -s tests`、381秒） |
| B6 の対象の確かめ | 済（ずれを発見、利用者が6画面に決め直した） | viewer_main.dart からの import のたどり（64ファイル） |

### 2026-12-17 昼 段階B6：答え合わせ・新規予測の照合（Claude、利用者「6画面で決め直す」）

- 完了の条件（着手前に利用者に示した）：答え合わせを日別キャッシュの窓から出して今の計算と照合し、診断に出す（画面の値は替えない）・試験で全記録の計算と全日一致・全体ゲート ALL PASSED・閲覧ページを公開。
- 6画面を読んだ結果（詳しくは `VIEWER_DAY_STORE.md`「段階B6」）：新しい照合が要るのは**答え合わせ**と**新規予測（試験）**の2つだけ。日別差枚は B1、店の入れ方は B0、候補一覧は B4 で同じ計算を確かめ済み。日次学習はメルヘン版では記録を使わない。新規予測は画面の方式（`blend`）なら前30暦日で決まるので、答え合わせ（窓は前61暦日）と一緒に比べる。
- 作ったもの：`lib/answer_day_check.dart`（`AnswerDayCheck`）、`viewer_main.dart` の `_checkAnswerFromCache`（B5 のあと、1店の最新の日＋順に回す1日）、`checkViewerAnswer`（bridge web・stub）、`web/index.html` の `checkAnswer`、`web/storage_report.mjs` の区切り `answer`（`recordAnswer`・`answerHold`・診断の行「答え合わせ・新規予測の日別計算（窓内の比較）」）。
- 試験：`test/answer_day_check_test.dart` 11件（合成108・180日で全日一致、前31日で切ると変わる日がある、新規予測は前30日で決まり前の日が欠けると変わる、当時の候補、欠け・1台の違い・日別キャッシュに無い日を検出 など）。`tool/test_viewer_storage_report.mjs` 20件、`tool/test_viewer_calendar_check_browser.mjs` に B6 を追加。
- 途中の経過：答え合わせだけでゲートを始めたあと、新規予測も同じ窓で比べられると分かったので、ゲートを PC の試験の途中で止め（残ったプロセスが無いことを確認）、足してから流し直した。
- 全体ゲート（`c6baebf`、`CHECK_BUILD_WORK=/c/w/cbw-b6`）：**ALL PASSED**。PC 1,661・UTC・Flutter 994・analyze（infos のみ）・閲覧ページの作成と stage・共有ページの stage・JS 111。
- 送信：`py -3 tools/push_ci.py`（日本時間 12:57、`database-ci` `16ff780..c6baebf`。`c780edb`〔小さな直し〕・`5be126f`・`c6baebf` の3つ）。CI 49971761077 は3ジョブとも成功。
- 公開：閲覧ページ `database-viewer` `6056f67`（`index.html`・`main.dart.js`・`storage_report.mjs` の3つ。ゲートの `viewer` 段と改行を無視して比べ、差はこの3つだけ）。Pages 49971734340 成功、配信中の `main.dart.js` は公開物と SHA-256 一致（`e3d804e0f06b`）。共有カレンダーは変えていないので公開し直していない。Google スクリプトは .gs を変えていないので貼り替えない。APK は未更新（利用者の指示待ち）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 答え合わせ・新規予測を日別キャッシュの窓から出して照合 | 済 | `answer_day_check_test.dart` 11件（108・180日で全日一致） |
| 診断に行を出す・途中で終わったら B6 だけ止める | 済 | `test_viewer_storage_report.mjs` 20件、`test_viewer_calendar_check_browser.mjs` |
| 全体ゲート | 済 ALL PASSED | PC 1,661・Flutter 994・JS 111（`c6baebf`） |
| 閲覧ページの公開 | 済 | `6056f67`、Pages 49971734340、配信のハッシュ一致 |
| CI | 済（3ジョブ成功） | 49971761077 |
| iPhone での一致・照合の時間 | 未確認 | 次の取り込み・同期のあとに利用者の診断で見る |
- 次：B2〜B6 の画面の切り替えを B7 と一緒に行う（`VIEWER_DAY_STORE.md`「段階B6」の「次」）。`AGENTS.md` の段階B の予定の行も今に合わせた（`6c88f61`）。

## 2026-12-17 昼過ぎ P-STATION の共有イベントが PC の DB に入っていなかった件の直し（Claude、利用者「登録したイベント名、結果発表のデータなどから deepsearch し翌日候補の精度向上に努めて」の下調べで発見）

- **見つけたこと**：同期フォルダの `pscube-events-shared.json`（閲覧ページ・共有カレンダーで入れた P-STATION のイベント、78件、12/14 更新）に対し、PC の `pscube.sqlite3` の `date_events` は 58件で、11/30〜12/20 の21件（12/3 整列ドリラー取材・12/11 スロセレ・12/5・12/15 進撃 など）と、利用者が 11/28 に「さぁ整列だ」→「整列ドリラー取材」へ直した 10/3・10/31 の2件が入っていなかった。メルヘン側（`database-events-shared.json` 110件）は DB と一致。
- **原因**：`app.py` の `pull_shared_events_now` が、画面で選んでいる店の側だけを取り込んでいた（P’s CUBE を選んだときだけ P-STATION）。11/22 に P’s CUBE の取り込みをやめ（AGENTS.md）、P’s CUBE の画面を開かなくなったため、取り込まれなくなった。
- **影響**：PC の DB のイベントを読むもの。DeepSearch の前向き検証 D3（スロセレ）・D4（整列）の `review.py`（「両DBの date_events」、評価 2027-04-08 以降）、P-STATION の日次学習・前向き保存の入力など。ここまでの D3・D4 の対象日（12/3・12/11）が数えられない状態だった。入力時刻（`updated_at`）は共有ファイルの値がそのまま入るので、取り込みが遅れても「前日までに入力」の判定は変わらない。
- **直し**：`app.py`：選んでいる店に関係なく、メルヘンと P-STATION の両方を毎回取り込む（`pull_meruhen_events`・`pull_pscube_events`、片方が失敗しても、もう片方は続ける）。試験 `tests/test_event_calendar.py` に1件（取り込む側を店で分けていないこと。直す前の `app.py` では落ちることを確認）。`test_event_calendar` 32件・`test_app_startup`・`test_pscube_import` 合格（`discover -s tests`）。pyflakes 問題なし。
- **データ**：PC アプリを起動し直す前でも数が合うよう、アプリと同じ `PscubeStore.pull_shared_events` で今の `pscube.sqlite3` に取り込んだ（先に差分を数え、23件を確認してから。2回目は0件。78件になった）。消した記録は無い（新しい入力が残る取り込み）。
- PC アプリは `database/start.cmd` で起動し直すまで古い作りのまま（次の分は起動し直すまで自動では入らない）。
- **未確認**：P-STATION の共有イベントを読むほかの経路（閲覧ページ・共有カレンダーは共有ファイルを直接読むので影響なし。`event_candidates.py` も共有ファイルを直接読む）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| P-STATION の共有イベントが PC の DB に入る | 済 | 23件取り込み、2回目0件、`date_event_for('2026-12-11')`＝スロセレ |
| 店の選び方に関係なく両方を取り込む | 済 | `test_the_app_pulls_both_shared_event_files_whatever_store_is_selected`（直す前は失敗） |
| PC アプリでの動き | 未（利用者） | `start.cmd` で起動し直すと効く |

## 2026-12-17 午後 イベント名の DeepSearch（事前情報だけ）と、機種名入りイベントの機種抽出の直し（Claude）

- 依頼：利用者「登録したイベント名、結果発表のデータなどから deepsearch し翌日候補の精度向上に努めて」。11/13 以降のイベント日の成績は前向き検証（R1〜R4：2027-02-15、D1〜D4：2027-04-08）の途中成績にあたるため確認し、利用者は「事前情報だけで調べる（11/13 以降のイベント名の仕組みを Web で調べる。結果は見ない。本番は変えない）」を選んだ。
- **Web 調べ**：11/13 以降に初めて出たイベント名（セブフラ目覚まし・Sプレミアム・SNIPE・暁・リバイバルZduo・星の名前のシリーズ・金だるま・ネジネジベガベガ など）を検索。取材・企画としての説明は、格付けの審判S（第三者ブログに店の公約例、P-STATION での中身は不明）・スロパチガール（S/P/PS の別）・ヒカル系（まとめサイトで公約なし）だけ。ほかは見つからず、店・地域の独自の名前と考える。結果発表・台データは開いていない。`STORE_EVENTS.md` に節を足した。**新しい前向き検証は固定していない**（名前から対象を決められる事前情報が無かったため）。
- **見つけて直したこと①（機種抽出）**：翌日候補のイベントの節「対象機種のピックアップ」（`event_candidates._extract_event_machine_matches`、PC が作る `event-candidates.json` → 閲覧ページ・共有カレンダー）が、少しでも一致した機種を全部出していた。今週の長町南「4大おススメ（カバネリ 戦国乙女5 マギアレコード 番長番付）」で、名前に無い いざ番長・番長4・番長ZERO・戦国コレクション6・戦国恋姫・戦国乙女4 まで拾い（11機種）、見出しは先頭4機種で切れて戦国乙女5 が出ていなかった。11/23 週の「4大おススメ(東京喰種 化物語 プリズムナナ DMC)」でも東京リベンジャーズを拾っていた。
  - 直し：イベント名を区切り（空白・括弧・中黒など）で分け、区切りごとにいちばん長く一致した機種（同じ長さなら、区切りをそのまま名前に含む機種を優先）だけを出す。今週は カバネリ2機種・マギアレコード・番長番付・戦国乙女5 の5機種。
  - 登録済みの全イベント名（4店・65種）で直す前と後を比べ、変わったのは長町南の4大おススメ2回だけ（ほか63種は同じ。ツキヌケ取材（北斗）・天照大御神(マイジャグ全)・業火の極 なども同じ）。
  - 前向き検証 R3 の判定（`../outputs/event-range-forward-20261112/review.py` の `r3_targets`、名前全体でいちばん長い一致）は変えていない。画面の抽出とは別の規則のまま。
  - 試験：`tests/test_event_candidates.py` に3件（`TestEventMachineMatchSegments20261217`）。
- **見つけて直したこと②（今日の先の直しの不具合）**：`4d0b780`（共有イベントを両方の店で取り込む）が、P’s CUBE の DB が無い環境でも `pscube.sqlite3` を作ってしまい、`test_shared_output_ui`（存在しない別サイトのDBを作らない）と、それを中で流す `test_tk_threads` が落ちた。先の送信の前に流したのは関係する3ファイルだけで、全体を流していなかった（AI の誤り）。選んでいない店の DB がまだ無いときは取り込まない（作らない）よう直し、`test_event_calendar` の試験にもその確認を足した。`4d0b780`・`6e7a042` の CI はこの2件で落ちる見込み（原因はこの記録のとおり。再実行はしない）。
- 試験：PC 全試験 `cd database && TZ=JST-9 .venv/Scripts/python.exe -m unittest discover -s tests` 1,665件 OK。pyflakes（app.py・event_candidates.py・試験2ファイル）指摘なし。閲覧ページ・共有カレンダーのコードは変えていない（値は PC が作る `event-candidates.json` から届く）ので、公開・全体ゲートは不要と判断。
- 反映：PC アプリを `database/start.cmd` で起動し直したあと、次に `event-candidates.json` を作ったときから、閲覧ページ・共有カレンダーの「対象機種のピックアップ」が直る。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 成績・結果発表を見ずに事前情報だけで調べる | 済 | Web 検索のみ。台データは機種名だけを読んだ（比較に使用） |
| 4大おススメで名前に無い機種を拾わない | 済 | `TestEventMachineMatchSegments20261217`（3件）、全65種の前後比較で変化は2種だけ |
| 前向き検証の規則を変えない | 済 | `review.py` は触っていない |
| 選んでいない店の DB を作らない | 済 | `test_shared_output_ui`・`test_tk_threads` 合格 |
| PC 全試験 | 済 | 1,665件 OK |
| 画面での表示 | 未（利用者） | PC アプリの起動し直しのあとに閲覧ページで見る |

## 2026-12-17 夕方 翌日候補の精度を上げる方法の DeepSearch（Claude、利用者「他に何か精度を上げる方法を deep search して」）

- 詳しくは `NEXT_DAY_DEEPSEARCH_20261217.md`。本番は変えていない。進行中の検証の途中成績は見ていない（使った台データは 11/7 まで）。
- Web：検証された「翌日の高設定を当てる手法」は無し。使える考え方は店の傾向を事前確率に入れたベイズの設定推定＝11/16 の伸びしろ⑤（物差しの追加）。
- **前日最終スタートの探索（11/16 の伸びしろ③）**：長町南・幸町、〜11/7、同じ日・同じ機種の中で深い台と他の台の当日プラス率を比較。12通りで向きがそろわず（幸町 AT 300G +3.6pt、長町南 AT 500G −19.0pt、ほかは 0 をまたぐ）、効果は確かめられず。候補に使わない。`../outputs/laststart-explore-20261217/`。
- 未固定の案（利用者の返事待ち）：案A 30日のハナハナ（長町南・幸町、対象 12/30〜6/30、判定 2027-07-08 以降。**固定するなら 12/29 まで**）、案B 2027-02-01 の判定に設定配分の物差しを並べる。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 外部の手法を調べる | 済 | Web 検索（文書の参照） |
| 前日最終スタートを1回確かめる | 済（効果は確かめられず） | `explore.py`・`result.txt`、12通り |
| 検証中の成績を見ない | 済 | データは 11/7 まで、候補の成績・journal は開いていない |
| 案A・案B の固定 | 未（利用者） | 文書の4章 |

## 2026-12-17 夕方 案A（30日のハナハナ）・案B（直近高成績の判定に参考の物差し）を固定（Claude、利用者「両方固定して」）

- **案A**：`HANAHANA30_PLAN_20261217.md`。長町南・幸町のハナハナ、毎月30日の当たりの率を同じ店・同じ月のほかの日と比べる（主：log 比、副：プラス率の差）。対象 2026-12-30〜2027-06-30（2店で12回）、**判定は 2027-07-08 以降に1回だけ**（8回未満なら 9/30 まで延ばし 2027-10-08 以降に1回）。スクリプト `../outputs/hanahana30-forward-20261217/review.py`・`test_review.py`（架空データ7件合格）。実データは読み込みの件数だけ確かめた（成績は計算していない）。SHA-256 は計画書。
- **案B**：`NEXT_DAY_RECENT_HIGH_PLAN_20261017.md` 末尾に「参考の物差しの追加」。判定（`overlap.py`）は変えず、同じ候補で翌日の「設定4以上の確率」「当たりの率」の差を並べるだけ。`../outputs/normal-trends-20261017/claude-v9/extra_measure.py`（2027-02-01 より前は実行を拒む、1回だけ）。候補の作り方は `overlap.py` から写し、計画の前の期間（〜10/16）で候補の数が `result.json` と全期間一致（15,745件・直近高い 1,460件）。過去の期間の値は `result-extra.json`（すでに検討済みの期間）。
- `AGENTS.md` の「今後の予定・約束」に、2027-07-08（案A）と、2027-02-01 の判定で `extra_measure.py` も流すことを足した。
- 本番の採点・翌日候補・日次学習・閲覧ページは変えていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 結果を見る前に規則・判定を固定 | 済 | 計画書・スクリプトの SHA-256、対象の最初の日 12/30 より前 |
| 判定スクリプトが期日前・2回目を拒む | 済 | `test_runs_once_and_not_before_the_date`、`extra_measure.py` の OPENS |
| 判定のふるまい（強い・弱い・差なし・保留） | 済 | 架空データの試験7件 |
| 案B の候補が判定と同じ | 済 | 過去の期間で候補数が `result.json` と一致 |
| 期日を全員の AI が見られる | 済 | `AGENTS.md` の「今後の予定・約束」 |

## 2026-12-17 夜 データサイトが止まったときの前向き検証の扱いを固定（Claude）

- 利用者「2月までにデータサイトつぶれるかも」。どのサイトか聞いたところ「全てのサイト。公開が禁止になるとか」、扱いは「止まった日で区切る決まりを足す」。
- `DATA_END_RULE_20261217.md`：取り込めない日が14日続き、利用者が終わったと確かめたら、店ごとに取り込めた最後の日で対象期間を終える。全店止まったら最後の日の7日後以降に1回だけ判定してよい（`--today` に元の期日を渡す。`overlap.py`・`extra_measure.py` は 2027-02-01 を待つ）。回数の下限・判定の条件は変えない、延長はしない（足りなければ「判定できず（データの終了）」）、データは消さない。日次学習の自動の判定は早めない。
- どの検証の成績も見ずに決めた。各計画書・スクリプトは変えていない（SHA-256 もそのまま）。`AGENTS.md` の「今後の予定・約束」の先頭に1行足した。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 成績を見る前に決める | 済 | 成績・journal は開いていない |
| 全部の前向き検証を対象にする | 済 | 文書の表（9件） |
| 判定の条件を変えない | 済 | 計画書・スクリプトは未変更 |

## 2026-12-17 夜 広告宣伝ガイドライン第4版を確かめ、データ終了の決まりに「差枚だけ消える」場合を足した（Claude）

- 利用者「ガイドライン更新されたからそれみてきて」「多分2月までじゃないか？」。報道（グリーンべると・DMMぱちタウン・パーラーフルスロットル全文掲載ほか）で確かめた：12/11 発出、店外で禁止は差枚・スランプグラフ・MY・出玉率・勝率など。総回転数・BB・RB は禁止の一覧に無い（明記は未確認）。店自身・依頼した第三者は 12/26 から、データ公開事業者は 2027-02-01 から（サイトセブンは 2/1）。メルヘンの取り込み先テラモバがどちらかは不明。2027-03-31 までに第三者取材の禁止を含む追加の制限の方針。
- `DATA_END_RULE_20261217.md` に追記：差枚・グラフだけ消えたら、プラス・マイナスを使う物差しだけ店ごとに「差枚の最後の日」で区切り、当たり回数の物差しは元の期間・期日のまま。成績は見ずに決めた。各計画・スクリプトは変えていない。
- **次に気をつけること**：12/26 以降と 2/1 以降に、メルヘン（テラモバ）・サイトセブンの台のページから差枚・グラフが消えるかを、取り込みの結果（グラフなしの台の割合）で確かめる。消えたら、グラフが出ない台を読み込み直す仕組み（サイトセブンは1台3回まで）がアクセスを増やすので、取り込みを直す（今は先回りして作らない）。

## 2026-12-17 夜 差枚・グラフが消えたかの確認の予約（Claude、利用者「うん、確かめて消えてたら直して」）

- 道具：`../outputs/graph-presence-20261217/graph_presence.py`（リポジトリ外、CI を動かさないため）。店・日ごとに、500G以上の有効な台のうち「向きが分からない（outcome None）」「グラフ無し」「差枚・MY の記録有り」の割合を出す。プラス・マイナスの向きは数えない。基準（12/13〜16）：向き不明 0〜6%、グラフ無し 0〜2%、P-STATION の差枚・MY 100%。
- 予約（このPCの Claude アプリの予定タスク、1回ずつ）：`graph-presence-check-20261228`（2026-12-28 9:43、12/26 以降・メルヘン中心）、`graph-presence-check-20270203`（2027-02-03 9:47、2/1 以降・全サイト）。半分を超えて消えていたら、取り込みの失敗と区別したうえで、グラフの出ないページで止まらない・同じ日を取り込み続けない・読み込み直しでアクセスを増やさないよう直す（仕様は利用者に見せてから）。対象サイトは AI が開かない。
- 直す場所の見当：サイトセブンは `site777_session.py`（`graphless_limit`＝機種の未保存台数の半分まで、graph_wait の読み込み直し3回）・`assets/site777_capture.js`・`assets/site777_overlay.js`。メルヘンは `core.graph_done`・`day_fully_graphed`・`browser_import.graph_auto_save_blockers`（グラフがそろうまで日を済にしない）。今のままグラフが全部消えると、サイトセブンは機種ごとに半分を超えたところで止まり、メルヘンは同じ日を取り込み続けるおそれがある。
- アプリを閉じている・PC が寝ている時刻だと、予約は次に起動したときに動く。

## 2026-12-17 夜 閲覧ページの段階B7（起動時は直近92日だけを段階的に読む）をソースに実装（Claude、未公開）

- 依頼：利用者「お願いします」（段階B の続き）。案を見せたところ「日付ごとに分けて段階的に読み込むとかは可能？」→ AI の説明（段階的に読み、92日で上限。読み足しの途中は値を出さない）に「はい」。対象はメルヘン版だけ。基準は `5af5629`（設計の文書）。
- 設計と実装の差分・確かめたこと・元に戻す手順は `VIEWER_DAY_STORE.md`「段階B7」の「実装」。要点：開くと日別キャッシュの直近62日→92日→窓より前の小さな索引の順に読み、本体は読まない・書かない（凍結）。全期間を使う5画面と、古い日をカレンダーで開いたときだけ足りない日を読み足す。更新は記録を受け取らず外枠（`window_meta`）だけを保存して窓を読み直す。B0が全日一致したら次に開いたときから日別読み込みになる。
- 変えたファイル：`database_android/lib/viewer_window.dart`（新規）・`viewer_main.dart`・`viewer_pages.dart`・`shared_widgets.dart`・`event_calendar_page.dart`・`viewer_data.dart`・`viewer_bridge_web.dart`・`viewer_bridge_stub.dart`・`web/index.html`・`web/storage_report.mjs`・`tool/viewer_parts_client.js`・`tool/build_viewer_parts.mjs`（と生成物 `web/viewer_parts.mjs`・`share_viewer/viewer_parts.mjs`）・`tool/measure_viewer_update_peak.mjs`（`WINDOW=1`）。試験：`test/viewer_window_test.dart`・`test/viewer_window_home_test.dart`・`tool/test_viewer_window_browser.mjs`、`tool/test_viewer_parts.mjs` に1件。
- 途中で見つけて直したこと：①橋渡しの `shape` が `history_first` を見出しの中に入れていて、日別読み込みの更新で「期間内の時刻の無いイベント」が消えなかった（外に出すよう直し、実ビルドの試験に入れた）②108日では窓（92日）が本体とほぼ同じ量で、更新のときに記録を二重に持っていたため、山が下がらなかった（更新では記録を受け取らず窓を1日ずつ読み直す・読み足しは足りない日だけ、に変えた）。
- APK は未更新（利用者の指示待ち）。閲覧ページは**未公開**：公開は、利用者の iPhone の診断で B5・B6 の一致を見てから（利用者と決めた順番）。公開したら、iPhone の診断で「途中で終わった」が増えないかを見る。

| 要件 | 結果 | 証拠 |
|---|---|---|
| ①表示する値が今の作りと一致 | 済（合成120・180日） | `viewer_window_test.dart` 8件、`viewer_window_home_test.dart` 2件。365日は未実施（読む範囲は日数によらないため120・180日で代えた） |
| ②起動直後と更新1回のメモリが下がる | 済（Chromium・合成） | 180日：開くだけ 406→214MiB、更新1回 802→572MiB。108日：263→205、530→321（各1回） |
| ③全体ゲート ALL PASSED | 済（12/18、3回目） | `C:\w\cbw-b7b`：PC 1,665件・UTC 32件・Flutter 1,004件・analyze（エラー・警告0）・viewer-build・viewer-stage・share-stage・JS 全項目（OK 120行） |
| ④公開後、iPhone の「途中で終わった」が増えない | 未確認 | 未公開 |
| ⑤元に戻す手順 | 済 | `VIEWER_DAY_STORE.md`「元に戻す手順」 |
| 実ビルドで日別読み込みに入る・本体を読まない・更新で外枠だけ書く | 済 | `test_viewer_window_browser.mjs` PASS |
- **12/17 深夜 中断（利用者「一旦止めてシャットダウンして」）**：全体ゲートは途中で止めた（JSの試験の pscube まで約40項目が通り、失敗は無し。ALL PASSED は未確認）。B7 の変更はすべて**未コミット**（作業コピーにだけある）。VIEWER_DAY_STORE.md の設計 `5af5629` も未送信。次の手順：①Claude が途中で誤って `dart format lib test` をかけ、B7 と関係ない `database_android/lib`・`test` の約49ファイルが整形だけ変わっている。自分の B7 のファイル（上の一覧）以外は `git checkout --` で戻す（中身は整形だけ。他の AI のコミットに混ぜない）②全体ゲートを流し直す ③通ったら B7 のファイルだけをコミットし、`tools/push_ci.py` で1回で送る ④公開は iPhone の診断で B5・B6 の一致を見てから。

## 2026-12-17 夜〜12/18 共有カレンダーを品質を落とさず良くする方法の洗い出し（Claude、調べただけ。コードは変えていない）

- 依頼：利用者「共有カレンダーについてクオリティを落とさずより良くする方法ないかな？」。基準 `5af5629`（作業コピーには段階B7の未コミットの変更があり、`share_viewer/viewer_parts.mjs` はその版を読んだ。触っていない）。
- 今の作り（コードで確認）：開くと端末の保存データ（全履歴）を読んで表示し、「最新を読む」を押したときだけ取りに行く（2026-10-14 利用者の指定）。初回は日別の部品を8日分ずつ順に取る（`fetchViewerParts`、`VP_BATCH = 8`、2店は同時）。
- 実データ（`G:/マイドライブ/database共有` の一覧、12/17 0:3x 時点、読むだけ）：メルヘン 137日・106,358件（幸町73,362・長町南31,204・名掛丁1,792）・部品の文字 51.5MB・初回18回。P-STATION 166日・46,438件・42.8MB・初回21回。直近31日なら各4回。
- 測定（このPC、Node、`node --expose-gc scratchpad/measure_share_model.mjs`。iPhone は未測定）：全履歴の読み込み＋解析 768+840ms、モデル組み立て 中央値454ms、ヒープ 171.7MiB。開くたびにこの全件を組み立てている。
- 「最新を読む」1回：メルヘンの一覧の見出しに共有カレンダーが使わない `answer_candidates`（約0.18MB）、イベント履歴を毎回丸ごと（約0.72MB）。圧縮後の実転送量は未確認。
- アンケート：回答は1件（2026-10-12、iPhone・毎日・バラエティ🌈の表が「見づらい・探すのに時間がかかる」、🌈の機種ごとの回数・曜日の傾向・日付と末尾の相関が見たい）。今のコードは🌈を台ごと30日で数えるだけで、機種・曜日・日付と末尾は無い。
- アイコンの無劣化の圧縮：画素は同じで約4%しか減らない（不要）。
- 提案（利用者の決定待ち）：①月の差枚の内訳（取得値・推定値・要確認、10/31 #4・11/10 で未実装のまま）②段階B7と同じ「新しい日から段階的に読む」を共有カレンダーにも（B7 の公開・iPhone 確認のあと）③アンケートの🌈の要望（件数と「参考・採点外」を添える）。不要：アイコン圧縮、毎回の通信の削減（Google のスクリプトの貼り替えが要るわりに効果が測れていない）。
- 未確認：iPhone で開いてから出るまでの秒数、共有リンクの初回読み込みで困っている人がいるか。
- 12/18 利用者の報告：iPhone で共有カレンダーを開いてからカレンダーが出るまで「2.3秒」（2〜3秒と読んだ。利用者の体感で、AI は測っていない）。このPCの測定（約2秒）とほぼ同じ。毎日開くときの待ちは短いので、②（段階的に読む）は急がない。初めて開く人の約1分の待ちが問題になったら見直す。次は①を勧めた（出す画面を利用者に確認中）。
- **12/18 再開（利用者「つづきをお願い」）**：整形だけ変わった49ファイルを `git checkout --` で戻した。全体ゲート（`C:\w\cbw-b7`）は3項目で落ちた：①`pc-tests` のエラー2件（`test_app_output_worker`・`test_app_startup` の一時フォルダの片付けで WinError 32。11/27 と同じ負荷のときの現象。単独で流すと 7件 OK。`database/` は変えていない）②`test_viewer_history_guard_browser` ④：**B7 の不具合**。照合（B0）のあとで同じページ・別のタブが本体を書き替えても、書き替えたあとの本体の版で日別読み込みに入っていた（`loadedViewerDataRev()` を入る直前に読んでいたため）。照合を始める前に版を控え、その版のときだけ入るよう直し、試験に「入らない」ことを足した ③`test_viewer_drive_parts_pending_browser`：照合が一致すると日別読み込みに入るので、そのあとの更新は本体でなく外枠に入る（正しい動き）。試験を今の作りに合わせた（外枠に新しい日・本体は書かない・照合しない）。直したあと、この3本と `test_viewer_window_browser` を作り直したビルドで流して PASS。全体ゲートを流し直し中（`C:\w\cbw-b7b`）。
- 12/18 3回目の全体ゲート（`C:\w\cbw-b7b`）は **ALL PASSED**。B7 のファイルだけをコミットして `tools/push_ci.py` で送った（閲覧ページは未公開のまま）。

### 2026-12-18 朝 段階B7の閲覧ページを公開（Claude）

- 利用者の iPhone の診断（12/18 6:12 の更新）で B4・B5・B6 が一致（B6：長町南・12/16・12/17の2日・答え合わせ2日・候補150台・新規予測140台。B5：幸町・11/29・12/17）。12/17 0:44 の診断で B0〜B3 も一致・照合の途中で終わった0回。決めた順番どおり、これを見てから公開した。
- 公開：3回目の全体ゲート（`C:\w\cbw-b7b`、ALL PASSED、ソース `fb9985a` と同じ。ゲート後に `database_android/` は変えていない）の `viewer` 段をそのまま使った。`database-viewer` との差は `index.html`・`main.dart.js`・`storage_report.mjs`・`viewer_parts.mjs` の4ファイルだけ（`diff -rq` で確認）。`keyanbaitian6-cell/database-viewer` [`1da0fa0`](https://github.com/keyanbaitian6-cell/database-viewer/commit/1da0fa0)（前の版 `6056f67`）。Pages の実行 [50159747670](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/50159747670) は成功、公開URLの `viewer_parts.mjs` の SHA-256 がゲートの物と一致。共有カレンダー・GAS は変えていない。APKは未更新（利用者の指示待ち）。
- **元に戻す手順**：`database-viewer` で `git revert 1da0fa0` して push（中身は `6056f67` に戻る）。古い作りは `window_meta` を読まず、凍結した本体を読み、次の更新で最新に追いつく（日別読み込みの間に入れたイベントは共有カレンダーから取り込む）。ソース側も戻すときは `fb9985a` を revert してゲートを通す（`VIEWER_DAY_STORE.md` B7「元に戻す手順」）。
- 未確認：利用者の iPhone で B7 の版が開くか（診断の「本体の保存先」の行に「日別読み込み」が出るか）、公開後に「途中で終わった」が増えないか（完了の条件④）。
- 公開直後（12/18 6:21）の利用者の iPhone の診断（比べるときの基準）：起動時の読み込み「途中で終わった11回」（最後 12/17 16:15:35）、Google ドライブの更新「途中で終わった37回」（最後 12/17 19:48:29）、照合 B0・B1 は途中で終わった0回。どちらの「最後」も公開（12/18 6:17）より前。これより増えたら B7 の版で起きたものとして調べる。

### 2026-12-18 朝 長町南：水→木・木→金の翌日候補の的中率に差があるか（Claude、分析だけ）

- 依頼：利用者「長町南の過去のデータ遡れたら全て…水曜日から木曜日、木曜日から金曜日の2パターン…翌日候補の的中率…差があるか統計学的に論じて」。本番の候補・採点・画面・元データは変えていない。
- データ：PC の `database.sqlite3` の写し（長町南は 2026-09-08 から）。候補はアプリと同じ `core.day_candidates`（D 日までの記録で選ぶ。今の式で作り直した候補で、当時保存した候補ではない）。的中＝翌日の合計点60点以上（閲覧ページの答え合わせと同じ）。比べる目安＝同じ日に両日とも記録のある候補以外の台。
- 期間：翌日が **2026-11-12 まで**。11/13 以降は長町南を含む前向き検証（イベントの範囲 11/13〜、入れ替え 11/16〜、日次学習の「現行」側 11/20〜、初回判定 2027-03-11）と重なるので使っていない。候補が10台未満の 9/9・9/10・9/16・9/17 は除外（履歴が3日に満たない）。水→木 8日（候補328台）、木→金 7日（候補306台）。
- 結果：候補の的中率 水→木 29.0%・木→金 28.4%（差 +0.4pt、日を単位にした並べ替え検定〔全6435通り〕両側 p=0.91、95%区間 −5.4〜+6.7pt）。候補−他の台の差も 水→木 +0.6pt・木→金 −0.0pt（p=0.86）。参考のプラス率の差は +3.4pt（p=0.11、3つ比べたうちの1つ）。**差は確かめられない。どちらの曜日でも、候補は他の台とほぼ同じ率。** 日ごとのばらつき（sd 6pt）から、この日数で見分けられるのは約9pt以上の差だけ。
- スクリプトと結果：`../outputs/nagamachi-weekday-nextday-20261218/`（`analyze.py`・`stats.py`・`racks.json`・`result.txt`）。11/13 以降を足せるのは、日次学習の初回判定（2027-03-11）より後。
- **同日 6:4x 追記（12/17 まで延長）**：利用者「9/8から昨日までじゃだめなの？」→ AI が、11/13 以降は前向き検証（特に日次学習の「現行」側、初回判定 2027-03-11）の途中の成績と重なること、判定の方法はスクリプトと文書で固定済みなので見ても判定は動かないことを説明し、例外として流してよいか聞いた → 利用者「はいお願いします」。**決まりの例外として、長町南の今の候補の翌日の的中率（11/13〜12/17）を見た。** 日次学習・イベントの範囲・入れ替え直後の機種の判定の条件は変えない。`outcomes`・`decisions` は開いていない（PC の DB の記録から計算）。
  - 翌日が 2026-12-17 まで：水→木 13日（候補537台）・木→金 12日（候補545台）。候補の的中率 水→木 26.6%・木→金 29.0%（差 −2.4pt、並べ替え検定〔無作為20万回〕両側 p=0.33、95%区間 −6.8〜+2.1pt）。候補−他の台：水→木 −2.9pt・木→金 −0.2pt（差 −2.7pt、p=0.34）。参考のプラス率の差 −0.7pt（p=0.74）。**差は確かめられない。** 11/12 までの結果（水→木 +0.4pt）と向きが逆になったのも、偶然の揺れの範囲。水→木の 12/2・12/9・12/16 で候補が他の台より 9〜14pt 低かった（探索の結果。どちらの曜日でも候補が他の台を上回る根拠は無い）。この日数で見分けられるのは約7pt以上の差。
  - 11/12 までの結果は `until-1112/` に移した。`analyze.py` は2つ目の引数で最後の翌日を指定、`stats.py` は組合せが20万通りを超えると無作為の並べ替え（種7）。

## 2026-12-18 朝 共有カレンダー：月間差枚の内訳を出した・公開（Claude、利用者「はいお願い」）

- 依頼：12/17 夜の洗い出しの①。「①は共有カレンダーだけに出せばよいですか？それとも PC・Android・閲覧ページにも出しますか？」に利用者「はいお願い」→ **共有カレンダーだけ**と読んだ。PC・Android・閲覧ページは変えていない。基準 `1b0a908`、ソース `9dd792e`。
- 出し方：月の集計の「月間差枚」の下に `data-net-breakdown` の1行「差枚の内訳（延べ）：取得値 ○台・推定値 ○台（うち要確認 ○台）・差枚なし ○台」。0台の区分は出さない。「内訳について」（畳み）に意味と、日の画面と同じ取得元ごとの推定の説明（`netEstimateNote`）。
- 数え方（`share_viewer/data.mjs` `netBreakdown`・`netBreakdownText`）：月間差枚と同じ台（`byDay`＝同じ内容の重複は1台、競合・ありえない値は除外）を延べで数える。取得値＝`estimated` でない差枚、推定値＝`estimated` の差枚、要確認＝推定値のうち `needsCheck`（内数）、差枚なし＝記録はあるが `net` が無い台。記録の無い台・日は数えない（母数を推測しない。`SHARED_CALENDAR_UPDATE_20261110.md` の案どおり）。月間差枚・勝率・換算など、ほかの値と計算は変えていない。
- 公開：`keyanbaitian6-cell/database-share` `1077cc3`（版 `1f96fd934b28`、前の版 `1496da4`）。差は10ファイル（`app.mjs`・`data.mjs`・`index.html`・`android.html` と版の印）。**共通部品 `viewer_parts.mjs` は B7（`fb9985a`）の変更も一緒に出た**：足されたのは読む範囲（from/to）を渡したときだけ働く部分で、共有カレンダーは渡さないので動きは同じ（差分を読んで確認、共有の試験は全部成功）。Pages の実行 50168332262 成功。配信中の `viewer_parts.mjs` はバイト一致、`data.mjs`・`app.mjs`・`index.html`・`sw.js` は改行コードを除いて一致。
- 元に戻す手順：`database-share` で `git revert 1077cc3` して push。ソースは `9dd792e` を revert。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 内訳を月の集計に出す（0台の区分は出さない） | 済 | `test_share_viewer_browser.mjs`：P-STATION「取得値 2台」、幸町「推定値 1台・差枚なし 2台」、説明・はみ出しなし。393px の画面写真で確認 |
| 取得値＋推定値＝月間差枚に足した台数、重複は1台・競合は除外 | 済 | `test_share_viewer.mjs` に2件（49件成功）。幸町の例で「取得分 延べ1台」と推定値1台が一致 |
| 全体ゲート ALL PASSED | 済 | `check_before_build.sh`（`C:\w\cbw-netbd`）120項目 OK：PC 1,665件・UTC 32件、Flutter 1,004件、analyze（info 35件）、JS・画面の試験112本 |
| 公開と公開URLでの確認 | 済 | `database-share` `1077cc3`、ゲートの `share` 段と `diff -rq` で同じ。公開URLで `test_share_viewer_browser`・`test_share_calendar_review_browser` 成功 |
| 利用者の iPhone での見え方 | 未確認 | オンラインでページを開き直すと新しい版になる（「最新を読む」はデータだけで、画面の版は変わらない） |

### 2026-12-18 朝 長町南の翌日候補を曜日別に独立再集計（Codex、分析のみ）

- 利用者指定、基準 `844bfe4`。長町南のみ、2026-09-08〜12-17の101日。PCの `database/data/database.sqlite3` を読み取り専用で開き、メモリ上の写しを使用。11/13〜12/17 は今回に限る利用者の例外許可。対象サイト・日次学習DBにはアクセスせず、前向き検証の条件・スクリプト、本番の候補・採点・画面・元データは変えていない。
- Dまでの営業日の記録だけで `core.day_candidates` を再計算。当時保存された候補とは異なり得る。D+1の同機種・同台番で `core.score`（v12、答え合わせと同じ同日新台比較なし）の合計60点以上。500G以下・異常値等の採点不能を除き、両日ある候補以外と比較。以下は **木→金 から 水→木 を引く**、上乗せ＝候補−同日の候補以外。単位はポイント。
- 選考29日中9/9だけ候補0台で率なし。残り全日合算で水→木14日 143/539＝26.53%、他672/2,293＝29.31%、上乗せ−2.78。木→金14日 160/551＝29.04%、他652/2,250＝28.98%、上乗せ+0.06。参考の週単位ジャックナイフ・t近似で候補の差+2.51（95%区間−2.86〜+7.87、p=0.333）、上乗せ差+2.84（−3.31〜+8.98、p=0.339）。
- 主分析は週ごとに2日の率の差を取り13週で平均。9/10と12/16は相方が9/9候補なし・12/18期間外のため全日合算だけ。対応のある両側t検定、2比較をボンフェローニ補正。候補の日平均25.32%対34.37%、差+9.05（個別95%区間−8.17〜+26.27、p=0.275、補正p=0.549）。上乗せ−4.96対+5.95、差+10.91（−9.83〜+31.66、p=0.274、補正p=0.548）。符号反転全8,192通りでもp=0.275・0.273。**曜日差は確認できず、同等性も不明。**
- 通常機種の履歴が少ない序盤の9/16・17は0/2対2/2。この週を除く感度分析12組では差+1.47（−3.90〜+6.84、p=0.559）・+1.75（−4.41〜+7.91、p=0.545）。週差の標準偏差から非心t分布で求めた80%検出力の目安は補正後13組で27.3・32.9、12組で8.5・9.8。小差には不十分。週をまたぐ履歴の重なり、機種・稼働差が残る。比較26日すべてイベント登録あり、曜日とイベント内容を分離できない。
- 独立結果を保存後にClaudeの同日朝の節と `../outputs/nagamachi-weekday-nextday-20261218/` の12/17までの版を照合。日別件数が一致。Claudeは選出10台未満の9/9・10・16・17を外し12/16を残した。そろえると13日143/537対12日158/545、日平均差+2.37・上乗せ差+2.65、日単位の並べ替え20万回でp=0.327・0.343を再現（原記録は符号が逆）。少数日、週の対応、合算と日平均の重みの違いで数値が変わる。結論は一致。参考のプラス率は独立検定の対象外。
- 成果物はリポジトリ外 `../outputs/nagamachi-weekday-nextday-astra-20261218/` の報告.md・日別CSV・JSON・スクリプト。リポジトリ内はこの記録のみ。文書除外のためアプリ試験・ビルド・公開なし。手法の出典は [対応比較](https://www.itl.nist.gov/div898/handbook/prc/section3/prc311.htm)・[多重比較](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html)・[検出力](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/power.t.test.html)。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 未来の営業日を渡さず再計算 | 済 | Python 3.14.6 で `replay.py`、29日の照合・分母の検算、`daily.csv` |
| 独立集計後にClaudeと照合 | 済 | `stats_week.py` → `independent.json`（SHA256先頭 66d8e7de7dfd）→ `compare.py`、29日×6項目で相違0件、`comparison.json` |
| 当時の入力・運用候補の一致、将来の再現性 | 未確認 | 後からの修正・追加の影響は不明。今回の探索を前向き検証の判定に転用しない |
- **同日 Claude による Codex（Astra）の結果の確かめ**（`2d5b165`）：件数は174項目すべて一致し、結論（差は確かめられない）も同じ。「差の向きが逆」というのは引き算の順番の違い（Claude は水→木−木→金、Codex は木→金−水→木）で、中身は同じ。Codex の主分析（13週を組にした t 検定、+9.05pt）は、候補が各2台しかない 9/16・9/17 の週（0/2 対 2/2）に大きく引っぱられている。この週を外した12週の +1.47pt（p=0.56）が実態に近い。
  - 2人とも出していなかった見方：同じ週の水→木と木→金を組にして上乗せの大小だけを数える（符号検定）と、候補10台以上の12週のうち10週で木→金が上（両側 p=0.039）。ただし、データを見たあとに選んだ検定で、2人あわせて6通り以上比べている。外れた2週（9/23・10/7）は −20・−16pt と大きく、差の大きさで見る検定はどれも p≈0.3。**探索の結果で、結論は変えない。** 「木→金のほうが候補の上乗せが良い」を確かめるなら、計画を固定して、これからの週で1回だけ判定する（利用者が望んだとき）。
- **同日 前向き検証の計画を固定**（利用者「前向きの検証の計画を固定して」）：`NAGAMACHI_WEEKDAY_PLAN_20261218.md`。問いは「長町南で、木→金の候補の上乗せ（候補の的中率−候補以外の的中率、60点以上）が、同じ週の水→木より大きいか」。選ぶ水曜 2026-12-23〜2027-07-28（年末年始の 12/30 の週は除く）の、使える最初の20週で片側の符号検定（k≥15 で p<0.05、週の差の平均が正も条件）。判定は 2027-05-24以降かつ20週目の金曜の7日後以降に1回だけ（20週そろわなければ 2027-08-06以降に判定保留）。スクリプト `../outputs/nagamachi-weekday-forward-20261218/review.py`（期日前・2回目は拒む。試験 `test_review.py` 6件 OK。全文と sha256 を計画に写した）。過去の週（10/14・10/15）で、探索の集計と同じ上乗せになることを確かめた。`AGENTS.md` の予定と `DATA_END_RULE_20261217.md` の表に足した。12/23 以降の週の結果は見ていない。
- **同日 ほかの検証との切り分け**（利用者「今までの検証に影響あるようならこれは独立で検証して」）：本番は変えないので、影響は「判定のときにほかの検証の評価日前の成績を見る」ことだけ。重なったのは2つ：①30日のハナハナ（長町南を含む、判定 2027-07-08・延長 10-08）の対象日 4/30（金）・6/30・7/30 → **30日を含む週を使わない** ②入れ替え直後の機種 N1（判定 3/29・延長 5/24）→ **N1 の判定（延長を含む）が済むまで流さない**（スクリプトが N1 の結果ファイルを見て拒む）。これで最短の判定日は 2027-05-31（20週目は 5/19 の週）。イベントの範囲（2/15 判定）は先に済む、日次学習は自動の判定で避けられない（物差しも別）、ほかは店が違う。計画に表で書き、`review.py`・`test_review.py`（7件 OK）を直して全文と sha256 を写し直した。対象の週（12/23〜）はまだ始まっていない。

### 2026-12-18 幸町 2025/12/20（土）の出玉のまとめ（Claude、分析だけ）

- 依頼：利用者「その日同じイベントが明日あるから、出玉などまとめてみて」（明日 2026-12-19 に同じイベント）。PC の DB（幸町は 2026-08-01〜）には無く、手元の長期の台別データ（`html_converter/data/normal_analysis`・`other_analysis` の saiwaichou、元はすでに保存済みのアナスロ HTML `downloaded_htmls/saiwaichou/2025-12-20-saiwaichou-*.html`）だけを読んだ。サイトには接続していない。DB には入れていない。
- 店全体（560台）：グラフがプラスで終わった台 52.5%、平均 6,449G。388日の中でどちらも1位（全日の中央値 32.1%・2,277G、土曜55日の中央値 34.2%・3,212G）。毎月20日でも、ほかに高いのは 2026-06-20（土）42.1%・5,291G くらい。
- ノーマル157台の推定差枚（`anaslo_net_model.json` の機種ごとの式 a·BB+b·RB+c·G。アイムEX-TP はネオアイム、キング・スター・スマート沖スロ スターハナハナはホウオウ天翔の式で代用）：合計 約+11万枚・平均 約+700枚。式の符号とグラフの終わりの向きは 148/157 で一致、ただしスマート沖スロ スターハナハナは 15/19 で、式が多めに出ている。差枚はアナスロに無いので、どれも推定。
- AT・その他403台は差枚を出せないので、グラフの向きだけ（プラス211・マイナス178）。
- 1日だけの記述で、末尾・島の偏りは偶然でも出る程度。採点・候補には使わない。

## 2026-12-18 夕方 共有カレンダーの🌈の集計（アンケートの要望）は保留（Claude）

- 12/17 夜の洗い出しの提案③（アンケートの🌈の要望：機種ごとの回数・曜日の傾向・日付と末尾の相関を、件数と「参考・採点外」を添えて出す）について、利用者「進めて」→ 着手前の確認（「末尾」の意味、出す画面）の途中で、利用者「そのアンケートいつきたやつなの？」。回答は 2026-10-12 の1件だけ（iPhone・毎日）で、11/1 に🌈の表へ並べ方を足すなど見づらさへの対応は一部済み、と答えた → 利用者「保留にする」。
- コードは変えていない。再開するときは、まず「末尾」の意味（日付の末尾と台番号の末尾の一致か、日付の末尾ごとか）と出す画面（共有カレンダー・閲覧ページ・PC・Android）を利用者に確かめる。
- 共有カレンダーの洗い出しの提案は、①月間差枚の内訳＝公開済み（12/18 朝）、②段階的に読む＝急がない（12/18、開くまで約2〜3秒）、③🌈の集計＝保留（この節）。

## 2026-12-18 夜 幸町 12/12（土）の設定が無かったと思われる台の一覧（Claude、分析のみ）

- 依頼：利用者「12/12の幸町で設定がなかったと思われる台一覧とデータを見やすいようにまとめて。コピペできるようにファイルにもして」。基準 `73033bc`。
- 入力：PC の `database/data/database.sqlite3` を読み取り専用で開き、scratchpad へ写して使った（`Store(recording=False)`）。幸町 12/12 は532台（ジャグラー・ハナハナの確率表のある機種140台、それ以外392台）。対象サイト・日次学習DB（`outcomes`・`decisions`）は開いていない。設定ファイルに 12/12 の幸町のイベントの記録は無かった。
- 判定：ジャグラー・ハナハナは `setting_estimate.SPECS`（メーカーの設定別 BB・RB 確率）に BB・RB・G を当てはめ、各設定を同じ重みで始めたときの「設定4以上の確率」（ニューキングは4・V）を出した（`estimate_setting` と同じ尤度）。A＝10%未満 8台、B＝10〜25%かつ3,000G以上 25台。3,000G未満で25%未満の7台は外した。ノーマル以外は設定を推定できないので、参考に「点数（`core.scored_rows`、v12/v13）30点未満・3,000G以上」80台を別に並べた。差枚は `core.rack_net`（グラフからの推定、?は要確認）。
- 出力（リポジトリ外・実データなので push しない）：`../outputs/saiwaichou-20261212-low/幸町_2026-12-12_設定なしと思われる台.txt`（貼り付け用）・`.csv`（表計算用、UTF-8 BOM 付き）。
- 注意：1日・1台ずつの判定で、確率は「各設定が同じ割合で入っている」と仮定したときの値（店の実際の配分は分からない）。採点・候補・前向き検証の条件は変えていない。
- **同日 作り直し**（利用者「見づらい。やり直して」）：確率の数字・残る設定の範囲・参考の AT 80台をやめ、機種ごと・台番号の順に「◎ほぼ設定なし（10%未満）／○たぶん設定なし（10〜25%・3,000G以上）」の印と G・BB・RB・合算・差枚だけにした。判定の基準と台（33台）は同じ。ファイルは `幸町_12-12_設定なし_貼り付け用.txt`・`_表.csv`・`_見る用.html`（スマホ向けの表）。前の2ファイルはごみ箱へ移した。
- **同日 ノーマル以外を追加**（利用者「ノーマルはこれで良いけど他の台もまとめて」）：ノーマル以外（AT・バラエティ）は設定別の確率が無いので、アプリの点数（`core.scored_rows`）で、3,000G以上かつ点数20点未満を◎（33台）、20〜29点を○（47台）、計80台を機種ごと・台番号の順に足した（G・BB・RB・差枚・点数）。点数が低い＝その日の結果が悪かった台で、設定が低いとは限らない、とファイルに書いた。500G以下の7台は採点なし。同じ3ファイルにノーマルの後ろへ足した（ノーマルの部分は変えていない）。

### 2026-12-19 Codex：12/18 長町南の欠測と他店舗分の公開確認

- 利用者の報告では、12/18 の長町南は元サイトでデータが更新されず取り込めなかった。幸町など他店舗は取り込めたため、利用者は取得済みの分をそのまま公開するよう指示した。
- Google Drive の閲覧用の日別一覧と参照先の12/18パーツを直接確認した。メルヘン系は12/19 00:45 JSTに幸町532台・ベガス名掛丁256台を反映済み。P-STATIONは00:31に269台を反映済み。両方とも処理待ち・入力失敗は0件。長町南の最新日は12/17で、12/18の長町南は欠測のまま。他店分は既存の同期で閲覧用データまで届いていたため、再同期やWebの再公開は行わなかった。
- 今回は長町南1日分の欠測として記録。元サイトを再確認しておらず、公開終了かどうかは未確認。終了時の扱いは `DATA_END_RULE_20261217.md` に従う。

## 2026-12-21 Codex クラウド　閲覧ページの日別更新と共有カレンダーの5件

利用者「ぜんぶ修正して」。基準 database-ci/main 525b170（正本9533484を含む、送信前も両mainの追加0）。引渡しは imakurudev-eng/database の cloud/20261221-viewer-calendar。PC・Androidアプリの画面、採点、学習条件、取得処理に変更なし。欠測案内は共有カレンダーの店舗比較に限定した。

|要件|結果|証拠|
|---|---|---|
|読み足し中の無反応|済|viewer_main.dart で更新を無効化し説明を変更。重なる接続設定とファイル読み込みも無効化。viewer_window_home_test.dart で停止と復帰を確認|
|平均差枚|済|share_viewer/app.mjs・data.mjs の末尾順位と表示、イベント比較、ひとことを roundHalfAway に統一。−100.5と−100を別順位にした。node tool/test_share_viewer.mjs 50件合格|
|最新日の違い|済|app.mjs・index.html で比較対象の最新日の記録がない店に日付を明示。元の日と値は維持し、HTML勝率のみの日も記録あり。stage_share_viewer.py の出力で test_share_viewer*browser.mjs 7本合格。insights は320/393/1280px|
|更新時のメモリ|済|viewer_data.dart・viewer_main.dart で生の行を1日ずつ変換、重複統合と除外数は従来通り。calendar_day_net.dart・viewer_window.dart で差枚表と索引の行変換を共用。下記の条件で保存結果一致|
|365日|済|flutter test --no-pub test/viewer_window_test.dart test/viewer_window_home_test.dart test/calendar_day_net_test.dart 17件合格。365日から直近31日延べ3103台を全期間計算と照合。推移3091件は窓で足り、12件は読み足し判定。365日全日の差枚、除外数・台キー・回転数も照合|

変更したDart7ファイルは flutter analyze --no-pub --no-fatal-infos 指摘0。手動更新試験の最初の失敗は説明部品をボタンにキャストしていたため、更新アイコンを持つボタンを検査するよう修正。店舗比較の旧文字列の期待に新しい案内を追加。閲覧ページはビルドのキャッシュ再利用を避け --dart-define=CHECK_REV=20261221 で再ビルド、stage_viewer.py 後の test_viewer_window_browser.mjs 合格。

メモリは Linux Chromium、tool/measure_viewer_update_peak.mjs の測定用コピーで Windows プロセス計測を省き、WINDOW=1 SCENARIOS=changed1、180日×730台、1日更新。初回は他試験と重なり更新後15秒打ち切りで370.6→387MiB。差枚表作成完了を保証できず、単独で変更前後を順に各1回、driveDoneAt があり localStorage の database-viewer-day-net が入るまで待ち直した。JSヒープ最大559.1→389.9MiB。保存差枚表の文字列17,897文字と外枠の書出時刻一致、ページエラーなし。実機や繰り返し測定での効果は未確認。

全体ゲート・CI・実Drive・iPhone Safariは未確認。main反映、Web公開、Googleスクリプト変更、APK作成なし。PC側で取り込み時に最新と統合し全体確認後、閲覧・共有を各stage経由で公開する。

### 2026-12-21 Codex 追記　全4画面への最新日案内とWeb公開

利用者が画面確認に「PC・Android・iPhone閲覧ページ・共有カレンダーの全部」と回答し、「終わったら公開していいからね」と指定。前節の未公開と対象範囲を更新。前節 34d4dc2（database-ci/main 525b170 を含む）から同じ cloud/20261221-viewer-calendar に製品 148e21f、試験だけ c9cba03。ソースmainへの統合はPC側で行う。両mainは再取得し作業中の追加なし。

|要件|結果|証拠|
|---|---|---|
|PC・Android・iPhoneの店舗差|済|database/event_calendar.py、database_android/lib/event_calendar_page.dart・main.dart・viewer_main.dart・pscube_import_page.dart。各カレンダーで記録がある店同士を比較。店舗選択の下で最新日と遅れている店の最終日を案内。予定だけの日や別データベースの店は比べない。閲覧版は差枚表でも補う。PC仮DBで12/18と12/17の表示をTkで確認、test_event_calendar.py 33件、event_calendar_test.dart 32件合格。実機は未確認|
|全体確認|済（2本のみ再試験）|CHECK_JS_JOBS=2 CHECK_BUILD_WORK=/workspace/scratch/gate4 bash database_android/tool/check_before_build.sh。PC 1666件中1スキップ、UTC 33件、Flutter 1007件、解析info34件のみ。両stage成功、JS初回110/112。本体変更なしで次の2本が単独合格。初回の全体出力自体は失敗で、全体の再実行なし|
|閲覧ページ公開|済|[e0d659a 配信成功](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/50733366964)（前版1da0fa0）。本体・NOTICES・改行差2件の計4ファイル|
|共有カレンダー公開|済|[0afca65 配信成功](https://github.com/keyanbaitian6-cell/database-share/actions/runs/50733369559)（前版1077cc3）。版81db8a19f962、9ファイル。店舗比較の欠測、平均差枚と順位も公開|
|PC導入・Android実機|未確認|PCの作業コピーに未統合。APK未更新（利用者の指示待ち）。同期・スクリプト変更なし|

失敗の内訳。2タブの test_viewer_drive_hold_browser はタブAの表示待ちで60秒切れ。過去の drive_halt 残留とは違う箇所で、単独で中断なし・印の消去も通った。test_viewer_replacement_browser は固定2200px移動後に一覧の見出しが出ず単独でも時間切れ。両版とも330pxずつ動かすと見出しが出ることを調べ、試験だけを見出しを探しながら送る方式へ変更。期待文言・操作は維持。AGENTS.md の落ちた項目のみの例外を適用。同じゲートの viewer/ を VIEWER_WEB_ROOT に指定し database_android で node --test tool/test_viewer_drive_hold_browser.mjs と node --test tool/test_viewer_replacement_browser.mjs を単独実行、各1本合格（後者はメルヘン・P-STATION 320/393/768px）。

公開先 keyanbaitian6-cell/database-viewer と database-share はゲートの各stageと diff -rq --exclude=.git 一致。公開URLで変更した13ファイルのSHA-256が全件一致。ソースのCIは未実行。今後PCで取り込む際は両mainを確認し、前節とこの節を含む同一ブランチを統合する。

## 2026-12-22 0時台 Claude（Opus 5.5）：幸町5窓の取り込みでサイトの保護ページに転送された（分析・操作のみ、コード変更なし）

- 依頼：利用者「メルヘンの幸町だけを、上下、10機種目から、17機種目から、28機種目から。と五パターン取り込み開始して」（12/21分）。一括取り込みは上・下・10機種目からにしか対応していない（`BULK_DIRECTION_LABELS`）ため、上・下・10は `meruhen_bulk.BulkLauncher` で、17・28は普通の取り込み窓2つを開いて日付12/21・開始ボタンを押した（0:15〜0:18）。同時にベガス名掛丁の一括3窓も動いていた。
- 経過：幸町は 0:29:21 の保存（184/200台）を最後に止まった。窓は「一覧の表を検出できません（機種合計 BB 0・台の行なし）」「グラフを検出できません」「対象ページ待ち」。0:52 に5窓を閉じて開き直すと、すぐ「機種一覧へ進めませんでした」で止まり、`meruhen-browser.log` の href は `https://meruhenworld.pt.teramoba2.com/saiwaichou/protection_redirect`。
- 判断：サイト側の保護（アクセス集中によるものと推測。サイトは理由を出さないので未確認）。すり抜けない。0:56 に幸町の窓をすべて閉じた。残りは Lゴッドイーターリザレクション 1/9台・SマイジャグラーⅥ 11/19台（12/21分）。
- 次に気をつけること：1店に5窓（17・28機種目からの普通の窓を足した形）は、ふだんの一括（1店3窓）よりアクセスが多い。保護ページに転送されたら、窓をすべて閉じて時間を置く。残りは時間を置いてから1窓で取り込む（利用者の判断待ち）。
- 同じ夜の別件：12/21 23:47 に全窓の WebView2 の GPU プロセスが一斉に落ちた（`process_failed GpuProcessExited`）。ベガス名掛丁・上が `cookies_permission`（Cookie を有効にしての案内、ボタン無し）で止まり、窓を閉じて1窓だけ開き直して進んだ。名掛丁 12/21 は 256/256台で完了。

## 2026-12-22 夜 Antigravity：P-STATION（20円スロット）の取り込み元・台番リンクを台データオンライン（101200）へ対応（未送信・未公開・Google同期未貼替）

- 依頼：利用者「`https://daidata.goraggio.com/101200` サイトセブンが閲覧できなくなったのでピーステーションはここからになります。スマホからのアクセスでとりこめるようにおねがいします」。基準 `3a8f0b8`。
- 方針（利用者と合意済み）：
  1. PC版アプリ（`database/`）からサイトセブンと同じ Android スマホの名乗り（User-Agent・Client Hints・タッチ操作）で WebView2 ブラウザ窓を開き、表示済み DOM と遅延読み込みの SVG グラフを自動取り込みする（独自 HTTP 通信・URL 推測なし）。初回利用規約（`/101200/accept`）は利用者が確認用ブラウザ窓で同意済み（Cookie は `database/data/daidata-webview` に独立保持）。
  2. 全画面（PC・Google同期 `pscube_cloud_sync.gs`・閲覧ページ `database-viewer`・共有カレンダー `database-share`・Android ソース `database_android`）へ反映し、P-STATION の台番リンクもサイトセブンから台データオンライン（`https://daidata.goraggio.com/101200/detail?unit=<台番>&target_date=<営業日>`、機種コード不要で全308台対応・当日〜7日前の8日分）へ切り替える。
  3. グラフ縦軸ラベルがホール設定で非表示・動的縮尺のため、差枚は `net_medals: null`（根拠のない推定差枚は付けない）。採点・翌日候補・日次学習・前向き検証は BB・RB・AT/ART・G数・MY・SVGグラフ（終点・維持）で従来どおり動作する。
- 主な変更：
  - PC 新規：`database/daidata_import.py`・`database/daidata_session.py`・`database/daidata_browser.py`・`database/daidata_samples.py`・`database/assets/daidata_capture.js`・`database/assets/daidata_overlay.js`・`database/assets/daidata_waiting.js`
  - PC 既存：`database/app.py`（ホーム画面ボタン「台データオンラインを開く（P-STATION・スマホ）」）・`database/pscube_import.py`（`source_site='daidata'` 検証・マージ・23:30確定前後上書き規則・同SVGハッシュ簡略曲線保護）・`database/pscube_report.py`・`database/pscube_health.py`・`database/pscube_validation_export.py`・`database/forward_validation.py`・`database/daily_learning_runtime.py`（`daidata-staging/<day>-low.json` 連携）
  - Android / 閲覧ページ：`database_android/lib/pscube_viewer_data.dart`・`pscube_store.dart`・`capture_health.dart`・`rack_site_link.dart`・`daily_learning_page.dart`・`viewer_main.dart`・`pscube_validation_page.dart`
  - Web / Google同期 / 共有カレンダー：`database_android/web/pscube/data.mjs`・`web/capture_health.mjs`・`tool/pscube_cloud_sync_runtime.js`・`tool/viewer_history_adapters.js`・`tool/pscube_cloud_sync.gs`（再生成、LF SHA-256 先頭12文字 `5061e894f49a`）・`tool/meruhen_cloud_sync.gs`（共通生成部追従、`7de2055ad27c`）・`share_viewer/capture_health.mjs`・`share_viewer/daily_learning.mjs`
  - 試験新規・更新：`database/tests/test_daidata_browser.py`・`test_daidata_import.py`・`test_daidata_session.py`・`smoke_daidata_session.py`、`database_android/test/fixtures/daidata_backup.json`、`database_android/test/daidata_import_test.dart`・`rack_site_link_test.dart`・`daily_learning_page_test.dart`・`pscube_validation_page_test.dart`、`database_android/tool/test_daidata_import.mjs`・`test_daidata_capture_browser.mjs`・`test_daily_learning.mjs`・`test_event_candidates.mjs`・`test_pscube_browser.mjs`
- 未実施・確認待ち（利用者の指示待ち）：
  - **GitHub 送信（`python tools/push_ci.py`）**：未送信（後半月のため送信先は `database-ci`）
  - **閲覧ページ（`database-viewer`）・共有カレンダー（`database-share`）の公開**：未公開
  - **Google スクリプト（`pscube_cloud_sync.gs`）の貼り替え**：未貼替（**貼り替えが必要**。`GOOGLE_SCRIPTS.md` 準拠・設定の引き継ぎ必須）
  - **Android APK**：未更新（利用者の指示待ち）
  - **PC アプリ**：`database/start.cmd` で起動し直してから、実サイトでの初回自動取り込みを確認する。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 保存済み実画面HTML（6ページ）の読み取り・SVG解析・検証 | 済 | ローカル保存HTMLに対し `daidata_capture.js` → `daidata_import.py` 全6ページ（一覧62機種・マイジャグV・ゴージャグ3の31台）通過 |
| PC・Android・Web・Google同期の `daidata` 検証・マージ規則統一 | 済 | `test_daidata_import.py`（6件）・`test_daidata_session.py`（5件）・`test_daidata_browser.py`（6件）・`daidata_import_test.dart`（4件）・`test_daidata_import.mjs`（4件）すべて通過 |
| 実 WebView2 での31台リスト・遅延SVGグラフ・共通カード枠動作 | 済 | `database/tests/smoke_daidata_session.py`（localhost模擬、`ok: true`, `list_rows: 31`, `parsed_graphs: 31`） |
| Playwright での一覧バッジ・カード操作・遅延読込検証 | 済 | `database_android/tool/test_daidata_capture_browser.mjs` 通過 |
| 閲覧ページ・共有カレンダーの P-STATION 台番リンク切替 | 済 | `rack_site_link_test.dart`・`daily_learning_page_test.dart`・`test_daily_learning.mjs`・`test_event_candidates.mjs` 通過 |
| 全体回帰ゲート（PC・Flutter・静的解析・Webビルド・JS全114本） | 済 | `check_before_build.sh`（`C:\w\cbw-daidata2`）**ALL PASSED**（PC 1,682件・UTC 32件・Flutter 1,008件・analyze 0エラー・JS 114ファイル） |
| 実サイトでの通し自動取り込み・Google同期反映・iPhone表示 | 未確認 | PC再起動・Google同期貼替・Web公開後に利用者環境で確認 |

## 2026-12-22 夜：Googleスクリプトの貼り替え（P-STATION自動同期・メルヘン用、Claude）

- 依頼：利用者「GOOGLE_SCRIPTS.md の手順に従って Apps Script の貼り替え」。貼った版はコミット `97317ce`（P-STATION の取り込み元・台番リンクを台データオンライン(101200)へ対応）。
- 手順：Chrome の「dev」（`Profile 1`）で `script.google.com/u/1/home` を開き、各プロジェクトの `コード.gs` を `Set-Clipboard`（UTF-8）→ ctrl+a → ctrl+v で貼り、ctrl+s で保存（「ドライブに保存しました」を確認）。開き直してハッシュを再確認。デプロイ・トリガーは作っていない・更新していない（どちらもトリガー実行のみのため保存まで）。後片付けとしてクリップボードを空にし、開いたタブを閉じた。設定行は 12/17 版（`6cae1e1`）から手で変えられておらず、リポジトリの版をそのまま貼った（設定の値はここに書かない）。

| 要件 | 結果 | 証拠（改行をそろえた SHA-256 先頭12文字） |
|---|---|---|
| P-STATION自動同期のApps Script：貼る前が 12/17 版 | 済 | エディタ `880325ad9d6a` ＝ `git show 6cae1e1:database_android/tool/pscube_cloud_sync.gs` |
| 同：貼った後・保存して開き直した後が `97317ce` 版 | 済 | 貼付直後・開き直し後とも `5061e894f49a` ＝ 手元ファイル |
| メルヘン用：貼る前が 12/17 版 | 済 | エディタ `028a90952257` ＝ `git show 6cae1e1:database_android/tool/meruhen_cloud_sync.gs` |
| 同：貼った後・保存して開き直した後が `97317ce` 版 | 済 | 貼付直後・開き直し後とも `7de2055ad27c` ＝ 手元ファイル |
| `viewer_drive_script.gs`・`viewer_drive_script_readonly.gs` | 対象外 | 今回変更なし（利用者の指定） |
| 次のトリガー実行で同期が正常に動くか | 未確認 | 実行ログ・閲覧ページの反映は次の同期後に確かめる |

### 2026-12-22 夜 追記（Antigravity）：`97317ce` の GitHub 送信・CI 成功・閲覧ページ／共有カレンダー公開と配信確認

- **GitHub 送信・CI**：`python tools/push_ci.py` で `keyanbaitian6-cell/database-ci` の `main` へ送信（`3a8f0b8..97317ce`）。Regression checks（実行 ID `51048292728`）は **success**（14m7s）。
- **閲覧ページ公開（`keyanbaitian6-cell/database-viewer`）**：`e0d659a..a11eedf`（4ファイル：`assets/NOTICES`・`capture_health.mjs`・`main.dart.js`・`pscube/data.mjs`）。`stage_viewer.py` の出力は全体ゲート（`C:\w\cbw-daidata2\viewer`）と `diff -rq` で全ファイル一致。Pages 実行 `51056290914` **success**（51s）。配信URLで `main.dart.js`（`487001f3b921`）・`pscube/data.mjs`（`6239c0bf5482`）・`capture_health.mjs`（`f1ff1a475dd1`）の SHA-256 一致、および `assets/database_seed.json`・`assets/assets/database_seed.json` の HTTP 404 を確認。
- **共有カレンダー公開（`keyanbaitian6-cell/database-share`）**：`0afca65..f5d3228`（10ファイル、版 `43543ea0b418`）。`stage_share_viewer.py` の出力は全体ゲート（`C:\w\cbw-daidata2\share`）と `diff -rq` で全ファイル一致。Pages 実行 `51056351882` **success**（46s）。配信URLで `daily_learning.mjs?v=43543ea0b418`（`6afbbce514e4`）・`capture_health.mjs?v=43543ea0b418`（`3e96f4147459`）・`sw.js`（`6f62c68d7a42`）の SHA-256 一致を確認。
- **元に戻す手順**：`database-viewer` は `git revert a11eedf`、`database-share` は `git revert f5d3228`、本体は `git revert 97317ce`（Google スクリプトは 12/17 版へ戻す）。
- **残る確認（未確認）**：①PCアプリを `database/start.cmd` で再起動して実サイトでの初回自動取り込み確認 ②次の Google トリガー同期・iPhone 実機での表示と台番リンク確認 ③Android APK は未更新（利用者の指示待ち）。

## 2026-12-22 夜〜 Claude：台データオンライン取り込みの点検・修正、グラフからの差枚推定（基準 `b6cc2da`）

- 依頼：①「本番取り込みを初めて実行する前に、最新実装（`97317ce`）の独立レビュー・安全点検を」（報告のみ）→ ②「差枚もちゃんと導き出せるかどうか検討しつつ修正公開までよろしく」→ ③「試しに一回アクセスするのはありだよ。認証画面来たら教えて」→ ④「どうやって取り込んで行くかは決めてるの？今までと同じような形？」（サイトセブンと同じ形と回答）。

### 点検で見つけ、直したもの

| 指摘 | 直し方 | 再発防止の試験 |
|---|---|---|
| **P0** 当日の台一覧の「グラフ表示」は `hist_num=`（空）で送られ、`source_url` が拒否→`navigation_blocked` で最初の機種で止まる（保存済み実画面で再現） | 空は「無し（当日）」と同じに正規化（`daidata_import.source_url`・`daidata_capture.js` の `clean`） | `test_today_tab_sends_empty_hist_num`、`test_daidata_capture_browser.mjs` の4 |
| P1 中身が空のグラフを、読み込み直し・上限を通さず「グラフ不明」で保存（全台でも通る） | 空は「まだ出ていない」とみなし、読み直し3回→`skip_graph` の上限へ。形が違って読めない台も上限（未保存の台の半分）を超えたら保存せず停止（`_check_unknown_graphs`） | `test_many_unreadable_graphs_are_not_saved`、同ブラウザ試験の5 |
| P1 自動中に店舗トップ・貸玉一覧への移動を通し、カードの無い画面で無言で止まる | 自動中に通すのは機種一覧・台一覧・グラフだけ。サイトの転送は `site_redirect` で3分後に再開 | `test_auto_allows_only_capture_pages` |
| P1 `OperationCanceled`（別の移動に置き換わっただけ）で停止 | 止めない（サイトセブンと同じ。90秒の見張りは残す） | `test_canceled_navigation_continues_and_denied_access_never_resumes` |
| P1 日付を切り替えても変わらないと、同じページを開き続ける | 同じ機種・日で2回続いたら停止 | `test_date_switch_that_does_not_take_effect_stops` |
| P1 HTTP 403・429 でも3分後に自動で再開 | `access_denied` とし、自動で再開しない（`CAPTURE_APP_DEVELOPMENT.md` の方針） | 上の canceled/denied の試験 |
| P2 SVG の中の `graph-uuid-…` が毎回変わり、同じグラフか分からない | そろえてからハッシュ | `test_svg_hash_ignores_ids_that_change_on_every_view` |
| P2 「データのない台」がサイトセブンと二重に数えられる・鍵が別ファイル | 台番号で重複を除く。鍵は `site777-low.lock` に統一 | `test_absent_racks_from_both_sites_are_counted_once` |
| P2 イベント別候補が `daidata-staging`（500G未満の控え）と開いている窓を見ない | 両方を読む。保存名とサイト表記が違っても出典URLの `model` で同じ機種に数える | `test_event_candidates_read_low_racks_and_open_windows` |
| P2 その他 | 日別の枠が無いとき週間のSVGを読む抜け道を外す、間隔を読み込み完了から数える、止めた直後の続きの移動も止める、控えを書けなくても取り込みは続ける、`skip_graph` は自動中のグラフ画面・未取得の台だけ、保存処理中は再開しない | 既存＋上の試験 |

### 差枚の推定（新規 `database/daidata_net.py`、方式名 `daidata-graph-v1`）

- 縦軸の数字は出ないが、目盛りの付け方は決まっている。日別：その日の振れの最大が 1000(k-1)〜1000k 枚なら 500(k+1) 枚を90px（アナスロと同じ）。7日間（同じ応答の中に入っている。追加のアクセスなし）：最大の振れを1,000枚単位で切り上げた 1000n 枚を180px。
- 2つの縮尺の比 (k+1)/n と「谷から山までは最大持ち玉を超えない」で段 k を絞り、残りはアナスロと同じモデル（`anaslo_net_model.json`）で選ぶ。1つに決めきれない台は `sure=False`（画面の「※」）。ジャグラー・ハナハナ以外は確かな台だけに付ける。7日間のグラフ・目盛り線の位置・対象日の列のどれかを確かめられなければ付けない。`net_medals` は今までどおり null。
- 検証1（保存済みデータ、P’s CUBE の本当の差枚とアナスロのグラフ、2026年の40日・5,688台日。7日間のグラフは本当の差枚から合成。モデルは同じ期間で作ったものなので評価はやや甘い。終点がゼロ線から8px未満の台は除く）：確かな台は ノーマル 2,664/2,668・AT等 2,019/2,021 が50枚以内、符号違い0。※の台（ノーマルのみ210）は156が50枚以内＝**※は約4台に1台が段の選び違い**。AT等の784/2,805は付けない。
- 検証2（実サイト、12/19 ゴーゴージャグラー3の31台、サイトセブンの推定差枚と比較）：推定は30台に付き、うち「確か」が25台、「※」が5台（1571 は付けず）。大きく違う台（例：1311 は +578 対 −599、BB 8 対 7）は、サイトセブンのグラフが23:33時点で最後の当たりを含まないため。曲線は途中まで同じ値で重なる。BB・RB・G数からの見込みとのずれ（標準化したRMS）は台データオンライン 0.85・サイトセブン 1.95（段の選択にも同じ見込みを使うので、台データオンライン側はやや有利な比較）。**縮尺の選び違いとみられるのは「※」の2台（1286：−917、候補 −1,222／1307：−356、候補 −533）**。「確か」の25台に選び違いは見つからなかった。1機種・1日・31台だけの確認。
- 検証に使ったスクリプトと実画面の読み取り結果は、リポジトリ外 `../outputs/daidata-net-20261222/`（`val.py`＝検証1、`cmp3.py`＋`trial2.json`＝検証2）。
- 通した層：PC（`pscube_import`・`pscube_report`・`store_pattern`・`event_candidates`）、Dart（`pscube_viewer_data`・`calendar_day_page`・`daily_net_page`・`shared_widgets`）、`web/pscube/data.mjs`、`share_viewer/`、`pscube_cloud_sync.gs`（再生成。`PSCUBE_CLOUD_RULES='2026-12-22-daidata-net'`）。`meruhen_cloud_sync.gs` は変更なし。

### 実サイトへのお試しアクセス（3回、2026-12-22 21:42 と、利用者「原因を突き止めるまでアクセスしても大丈夫です」のあと2回）

- 開いたのは毎回同じ1ページ（12/19・ゴーゴージャグラー3の31台のグラフ）。取り込みブラウザの Cookie を使い、規約・認証・403 の画面は出なかった。本番DBへは書いていない。窓は自動で閉じた。
- 1回目：表は31台読めたが、グラフは最初の2台だけで3台目（1288）が12秒待っても出ず止まった。2回目（アプリと同じ起動設定）・3回目（1回目と同じ、設定なし）は、どちらも約4秒で31台そろった。応答はすべて HTTP 200、1件 0.15〜0.24 秒。
- サイトの仕組み（ページのコードで確認）：グラフは画面の600px手前まで来た台だけ、同時3件で読み込む。スクロールしないと出ない（利用者の指摘どおり）。失敗した台をサイトは自分で取り直さない。取り込み部品は台ごとに画面の中央へ送って順に出しており、2・3回目でそのとおり動いた。
- **1回目に止まった直接の原因は特定できていない**（再現しなかった。起動設定の有無ではない）。同じ止まり方を合成ページで作り、途中保存→読み込み直し1回→残りだけ取得、と進むこと、ずっと出ない台は3回でその台だけグラフなしになることを `test_daidata_stall_browser.mjs`（新規）で確認。止まったときの記録（`graph_wait`）に、サイトの失敗表示・読み込み中か・画面上の位置を足した。
- 表の比較（12/19 のサイトセブン 23:33 取得）：BB・RB は27台で一致し、違う4台は1回の差。G数は31台とも台データオンラインの方が多い（最終更新後のため）。

### Googleスクリプトの貼り替え（P-STATION自動同期の1本、利用者「今のうちにスクリプト張り替えてもらってもよろしいですか？」）

- 貼る前 `5061e894f49a`（＝`97317ce` 版）→ 貼った後・保存して開き直した後とも `0bf944a3992f`（手元の再生成版。改行をそろえた SHA-256 先頭12文字）。`PSCUBE_HISTORY_VIEWER = true`、`PSCUBE_CLOUD_RULES = '2026-12-22-daidata-net'`。時間で動くトリガーのプロジェクトなので、デプロイは更新していない。クリップボードは空にし、タブは閉じた。
- 他の3本（メルヘン用・自分用閲覧・読み取り専用）は中身が変わっていないので貼り替え不要。次のトリガー実行が正常かは未確認。

### 確認の表（コミット `105bab1`）

| 要件 | 結果 | 証拠 |
|---|---|---|
| P0・P1の5件と主なP2の修正、再発防止の試験 | 済 | 上の表。PC `test_daidata_*.py` 26件、`test_daidata_import.mjs`・`test_daidata_capture_browser.mjs`・`test_daidata_stall_browser.mjs` |
| 差枚の推定が PC・閲覧ページ・共有カレンダー・Google同期で同じ値 | 済（試験） | `test_net_estimate_from_day_and_week_graphs`・`test_daidata_import.mjs`・`daidata_import_test.dart` |
| 全体ゲート | 済 | `check_before_build.sh`（`C:\w\cbw-dd1`）**ALL PASSED**（PC 1,691件・UTC 32件・Flutter 1,009件・JS 115本） |
| 実 WebView2（合成ページ） | 済 | `smoke_daidata_session.py`（31台・推定差枚も照合） |
| 実サイトのページの読み取り | 一部済 | お試し3回（1機種・1日）。**機種一覧からの通し自動取り込みは未確認** |
| 23:30以降・当日・AT機の実サイト | 未確認 | 本番取り込みで確かめる |
| 次のGoogle自動同期・iPhoneの表示 | 未確認 | 本番取り込みのあとに確かめる |
| Android APK | 未更新 | 利用者の指示待ち。古いアプリは推定差枚付きの台データオンラインの記録を読めない |

- 本番の初回は、前日分を1日・1窓で、窓を最小化せずに流す。「グラフ不明」の台数を見る。規約の画面が出たら利用者が同意する。「アクセスを断った」で止まったら窓を閉じて時間を置く。PCアプリは `start.cmd` で起動し直してから。

### 送信・公開の結果（2026-12-22 夜、ソース `105bab1`・記録 `641aa82`）

- **GitHub**：`python tools/push_ci.py` で `database-ci` へ `b6cc2da..641aa82`。CI は [51066755434](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51066755434)（結果は下に追記。この記録を書いた時点では実行中）。
- **閲覧ページ（`keyanbaitian6-cell/database-viewer`）**：`a11eedf..ad6a708`（`main.dart.js`・`pscube/data.mjs` の2ファイル）。`stage_viewer.py` の出力は全体ゲート（`C:\w\cbw-dd1\viewer`）と `diff -rq` で一致。Pages `51066914606` 成功。配信中の2ファイルは公開物と SHA-256 一致（`6831ae6c42d2`・`a89fa8453e5f`、改行をそろえて比較）。
- **共有カレンダー（`keyanbaitian6-cell/database-share`）**：`f5d3228..fc003d4`（9ファイル、版 `209f0a77da16`）。ゲートの `share` と一致。Pages `51066927255` 成功。配信中の `app.mjs`・`data.mjs`・`index.html`・`sw.js`・`event_candidates.mjs` は公開物と SHA-256 一致。
- **元に戻す手順**：`database-viewer` は `git revert ad6a708`、`database-share` は `git revert fc003d4`、本体は `git revert 105bab1`。Google スクリプトは `97317ce` 版（`5061e894f49a`）へ貼り戻す。ただし推定差枚付きの記録を取り込んだあとに戻すと、古い版はその記録を読めない。
- 未確認：利用者のiPhoneでの表示、次のGoogle自動同期、機種一覧からの通しの自動取り込み。Android APK は未更新（利用者の指示待ち）。

### 台データオンラインの初めての本番取り込みと、複数窓の試し（2026-12-22 22:25〜22:30、12/21分）

- 依頼：利用者「昨日の分試しに全部取り込んでみて」「別窓開いて下から取り込むをやってみて。何窓くらいまでいけるかも試したい」「順調なの確認できたら追加窓で10機種目からね」。
- 上の CI [51066755434](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51066755434) は **success**（Linux・Windows・full の3つとも）。
- 方法：実際の取り込み窓（`daidata_browser.py`、ソース `7e641e8`）を Claude が開き、カードの開始と同じ設定（12/21、上から→下から→10機種目から）で動かした。規約・認証の画面は出なかった。先に本番DBの控えを取った（リポジトリ外 `../outputs/daidata-first-run-20261222/pscube-before.sqlite3`）。
- **結果：3窓目を足して約1分半後の 22:30:21、1窓目が HTTP 429（アクセスが多すぎる）で断られた。** 1窓目は設計どおり自動再開なしで止まり、残り2窓もすぐ閉じた。その後サイトへは接続していない。**12/21 は途中まで（168台）。**

| 時刻 | 開いていた窓 | ページの読み込み | グラフを保存した台 |
|---|---|---|---|
| 22:25 | 1 | 7 | 8 |
| 22:26 | 1 | 9 | 52 |
| 22:27 | 1→2 | 15 | 35 |
| 22:28 | 2→3 | 19 | 42 |
| 22:29 | 3 | 30 | 23 |
| 22:30 | 3（22:30:21 に429） | 15 | 8 |

- 429 までの応答は94回すべて200、応答時間は中央値約0.6秒のままで、断られる前ぶれは無かった。**サイトの上限の数え方（1分あたりか、累計か、窓の数か）は分からない。** 3窓でページの読み込みが1窓のときの約3〜4倍になった直後だったことだけが事実。1窓・2窓なら最後まで通る、とは確かめていない（1窓だけは約2分、2窓は約2分）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 機種一覧から続けて取り込む | 済（途中まで） | 22機種・168台、グラフ不明0台 |
| 既存の記録を壊さない | 済 | 控えと比べて前からある47,247件の変化0件、`integrity_check` ok、47,415件に |
| 差枚 | 済（168台） | 確か121・※13・付けない34（AT機など）。モデルのある131台で、BB・RB・G数からの見込みとのずれ（標準化したRMS）1.02、3を超えたのは1台。段の選択に同じ見込みを使うので、やや有利な確かめ方 |
| 429 で止まる・再開しない | 済（実サイト） | ログ `auto_off`・`access_denied`・`status 429` |
| 複数窓の分担とバックアップの引き渡し | 済 | 先に閉じた2窓は `backup_deferred`、最後の窓で `backup_after_close ok` |
| 12/21 を最後まで | **未了** | 時間を置いて1窓で続ける（サイトに残る8日以内。保存済みの台は取り直さない） |

- **次に続けるとき**：AIは利用者の了解なしに再開しない。1窓だけで行い、また429ならその日はやめる。PC・スマホ・AIのブラウザで台データオンラインのページを開いたままにしない。回線を変えて避けない。
- 見つけた点（同じ夜に `d674545` で修正、下の節）：広告の通信を止めた記録（`document_blocked`）が約4分で2,300行を超え、診断ログ（1MB×2）が数分で入れ替わる。長く流すと止まった理由の前後が残らない恐れがある。

### 台データオンライン 12/21 の残りを1窓で完了・済んだ機種を開かない・1機種の読み込みを3回から2回に（2026-12-22 22:42〜23:10、Claude）

- 依頼：利用者「とりあえずその修正点を治して」（ログの件）「試験通ったら12/21の残りを1窓で続けて」「対象の日付で取り込んだ機種については読み込まないような処理にしてね」「取り込んでデータから日次学習へは問題ないかも検討しておいて」「テラモバなどでの過去の過ちや修正改善点などを今回のにも活かして」。
- コミット：`d674545`（ログ。CI [51072548105](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51072548105) は Linux・Windows・full とも success）、`1ba5db5`（済んだ機種・対象日の直接表示。この記録と一緒に送る）。
- **ログ**：止めた広告などの部品を1件ずつ書かず、ページごとの数（`loaded` の `blocked`）だけ残す（`site777_browser.py`、サイトセブンと共通）。
- **済んだ機種**：機種一覧に台数が無いので「そろった」を判断できず、続きから始めると済んだ機種も開き直していた。確定した日の台一覧を開いたときに台番号を `daidata-staging/日付-racks.json` に控え、全台が保存済み・対象外の機種は開かない。控えは一度開いた機種にだけ付くので、**直す前の版で取った 12/21 をもう一度始めると、各機種を1回ずつ開く**（完了済みなので始めなくてよい）。
- **読み込みの回数**：1機種で「当日の一覧→対象日の一覧→グラフ」の3回だったのを、2機種目から対象日の一覧を直接開いて2回に（約3分の2。間隔3〜5秒は変えない）。日付の番号が0時にずれたら、今までどおり日付を切り替えてから読む。**今回の取り込みは直す前の版で動いたので、実サイトでは未確認。**

| 要件 | 結果 | 証拠 |
|---|---|---|
| 12/21 を最後まで | 済 | 22:57:56 完了、窓は自分で閉じバックアップ ok。1窓で151回の読み込みがすべて200。255台・52機種を保存、500G未満かデータなしの対象外40台、グラフ不明0 |
| 既存の記録を壊さない | 済 | 控えと比べて前からある47,247件の変化0、`integrity_check` ok、47,502件に |
| 差枚 | 済 | 確か169・※13・付けない73。見込みとのずれが大きい6台を見た。LBﾀｺｽﾛ の2台（z 約30）は MY 4,114・3,091 に対し差枚 4,000・2,978 でグラフと MY は合い、見込みの式の側がこの機種に合っていないと見ている（推定） |
| 済んだ機種を開かない・未確定の日は控えない | 済（試験） | `test_machines_already_taken_are_not_opened_again_when_the_index_has_no_counts`・`test_racks_of_an_unfinished_day_are_not_remembered` |
| 対象日を直接開く・0時のずれ | 済（試験） | `test_next_machine_is_opened_on_the_target_day_directly`、`test_daidata_capture_browser.mjs` 4b、実WebView2の合成ページ `smoke_daidata_session.py` ok |
| PC全試験 | 済 | `TZ=JST-9` で1,695件 OK（JSは `test_daidata_*.mjs` 8件 OK）。全体ゲートは流していない（ビルド・公開なし） |
| 直した版を実サイトで | **未確認** | 次の取り込みで、1機種2回になっているかをログ `navigate` で見る |

- **過去の失敗との照合**（コードを読んで確かめた）：
  - 入っている：グラフが出ない台はグラフなしで進む（枠は未保存台数の半分）／3分後の再開は5回まで・読み込み直しの回数は戻さない／実際に動く `reload_page` を使う／最小化中は待って知らせる／「一度離して戻す」／DBの使用中は待つ／データのない台を飛ばす／カードを入れる前の準備待ち（`wait_until_ready`）／最後の窓でだけバックアップ／前向き検証の自動保存（`forward_validation.finished`・`decide` が台データオンラインを受け付ける）。
  - 今回直した：保存済みの機種を開き直す、1機種の読み込みが多い、ログがあふれる。`CAPTURE_APP_DEVELOPMENT.md` に4行足した。
  - 窓の数：昨夜のメルヘン幸町（5窓で保護ページ）と今日の3窓の429は、どちらも窓を増やしたとき。画面では制限していない。2窓で最後まで通るかは未確認。
  - 入っていない：ブラウザの異常終了（`ProcessFailed`）の記録。メルヘンの窓にだけある（サイトセブンにも無い）。
- 自動取り込み中は、広告に加えてサイト自身の一部の部品（表の並べ替え・見た目）も止めている。取り込みには支障が出ていない。この動きは変えていない。
- **日次学習への影響（調べただけ。`outcomes`・`decisions` は開いていない。コードは変えていない）**：
  - 問題なし：正解の符号、従来の点数（終点の符号・終点÷最高・当たり・MY）はグラフの縮尺に左右されない。途中までの日は、台数が直近7日の中央値の90%未満なら予測を固定しない。前向き検証 v1・v2 はグラフを使わない。
  - **注意**：盲検の学習版（`daily_learning_blind.py`、P-STATIONで採用中）は、`net_medals` が無いとグラフ終点の高さ（画素）を成績の大きさに使う。平均は台データオンライン約60px（12/21の168台）、サイトセブン約21pxで約3倍、縮尺も台ごとに違う。成績が大きめに読まれ、同じ日の台の順位も一部ずれうる。予測の成績が実際に悪くなるかは確かめていない。
  - 案（未着手・**利用者の決定待ち**）：学習へ渡す所（`daily_learning_runtime._blind_row`）で、推定差枚から共通の縮尺へそろえる。方式の版が変わり、採用の判定に関わる。推定差枚の無い台の扱いも決める必要がある。
- 閲覧ページ・共有カレンダーの見え方を変える変更は無い（再公開は不要）。12/21 の255台が閲覧用データへ届いたかは未確認。APKは未更新（利用者の指示待ち）。

### 日次学習：台データオンラインのグラフの縮尺をそろえた（P-STATIONの学習版。2026-12-22 23:10〜23:27、Claude）

- 依頼：上の節の「案（利用者の決定待ち）」に、利用者「サイトセブンはもう使えないからよろしく」。
- 変更：`database/daily_learning_daidata.py`（新規）。盲検モデルへ渡す直前（`daily_learning_runtime._blind_row`）で、台データオンラインの行のグラフの高さをサイトセブンの縮尺（1px≒52枚）へ直した写しを作る。モデル本体・記録・画面・推定差枚・従来候補・ほかの店は変えない。
  - 縮尺は、推定差枚のある台はその段。無い台は、グラフの形・最大持ち玉・大当たり回数・G数（1Gの減りは2枚まで。段の下限のほうを優先）からいちばんありそうな段。
  - プラス／マイナスと判定不能は変えない。
- **方式の版**：P-STATIONだけ `+daidata-scale-20261222` を付けた。版が変わると28日ごとの切り戻しの監視が前の日数を捨てる（14日未満だと「戻さない」と記録して終わる）ため、台データオンラインの行が無かった対象日（12/21まで）は同じ方式として数える（`counted_method`）。12/22 以降に古い版で保存した日は別の方式のまま。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 高さがサイトセブン並みになる | 済 | 12/21の255台：終点の高さの平均 61.6→22.9、中央値 62.0→14.7。サイトセブン12月の4,917台は 20.7・14.5 |
| プラス／マイナスを変えない | 済 | 同じ255台で変化0台（判定不能2台も同じ） |
| 推定差枚の無い台の段 | 済（目安） | 差枚の確かな161台で値を隠して選び直すと、128台で一致、残りも0.6〜1.5倍。1日分だけの確認で、無い台（AT機が多い）で同じ割合になるとは言えない |
| 予測が動く | 済 | 本番DBの写しで12/22分を計算（保存しない）。従来候補は同じ、学習版の候補38枠中7枠が別の台 |
| 監視の日数を捨てない | 済 | `test_monitoring_keeps_the_days_before_the_first_daidata_row` |
| PC全試験 | 済 | `TZ=JST-9` 1,701件 OK。その途中で入力ファイルの指紋の一覧に新しいファイルを1行足し、関係する55件を流し直して OK |
| 当たりやすくなるか | **未確認** | 成績は見ていない。縮尺の食い違いを直しただけで、精度の改善は主張しない |

- **12/22のP-STATIONの予測は保存されていない**（22:58 に「前日データが不足しています」）。原因は、PCアプリが 18:55 起動の古いコードで、台データオンラインの500G未満の控え（40台）を済みに数えないこと（`97317ce` は 20:37）。今のコードで同じデータを確かめると「不足なし」、控えを数えないと同じ理由で止まった。**PCアプリを開き直せば直る。** 開き直すまでは、この縮尺の直しも効かない。利用者のアプリは止めていない。
- 画面の文言・表示の形は変えていないので、閲覧ページ・共有カレンダーの公開は不要。APKは未更新（利用者の指示待ち）。

### CI の失敗（`0f7127f`、Windows だけ）の原因と直し（2026-12-22 23:28、Claude）

- [51077902337](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51077902337)：Linux・full は success、Windows は1,695件中1件失敗（`test_daidata_browser` の `test_valid_pstation_sample_is_saved_and_page_change_is_rejected`）。その送信で変えた取り込みのコードとは別の所。
- 原因（コードとログからの判断。手元の Python 3.14 で4万回試しても再現しない。CI は 3.12）：資料控えの印（`daidata-samples.enabled`）を作った直後に、Windows の時計の刻みの違いで印の時刻がわずかに未来に見え、「無効」と判定された。たまたま出る失敗で、利用者の取り込みには関係しない（開発用の控え）。
- 直し：2秒までの未来は有効とみなす（`daidata_samples.py`、同じ書き方の `site777_samples.py` も）。0.02秒・1秒先は有効、60秒先は無効の試験を足し、直す前の条件で失敗することを確かめた。関係する11件 OK（サイトセブンの全試験156件も OK）。PC全試験は、この小さな差分の後は流し直していない（直前の1,701件は OK）。

### 台データオンライン 12/22・12/20 の取り込み、12/23の予測から5機種が抜けた件の直し、404で止まる件の直し（2026-12-22 23:35〜12-23 01:30、Claude）

- 依頼：利用者「開き直して」「お願いします」（12/22分の取り込み。実際は利用者が0:46に窓を開いていたので、AIは窓を足していない）「終わったら日次学習の予測も確認して」「両方お願いします」（①P-STATIONの同じ機種を、名前が違っても1つの機種として読む。保存済みのデータは書き換えない　②12/20分を1窓で取り込む）。
- PCアプリは利用者の依頼で 12/22 23:35 に開き直した。その後 12/23 0:46 に利用者側で起動したものが動いている。
- **12/22のP-STATIONの予測は保存されないままで確定**（締切23:30を過ぎた）。12/21の予測は4店とも無い。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 12/22 を最後まで（利用者の窓） | 済 | 1:05:31 完了。1窓で124回の読み込みがすべて200。259台・55機種、対象外36台、グラフ不明0、バックアップ ok。差枚 確か157・※16・なし86 |
| 12/20 を最後まで（AIの1窓） | 済 | 1:28:47 完了。273台・59機種、対象外22台、グラフ不明0。差枚 確か188・※12・なし73。前からある47,761件の変化0、`integrity_check` ok、48,034件に |
| 1機種2回・済んだ機種を開かない（前の節の未確認） | 済 | 実サイトの `loaded` の数（12/22は57機種ほどで124回）と `machines_skipped` 9機種 |
| 12/23のP-STATIONの予測 | 済（枠が少ない） | 1:06 保存、14機種・38台。前向き検証 v1・v2 も12/23分を保存済み（v2 は独自の名寄せでマイジャグラーVI 30台が対象に入っている） |
| 名前が変わった機種の枠が戻る | 済 | 本番DBを読むだけで計算（保存なし）：対象12/23は15枠→20枠（戦国乙女5・青春ブタ野郎・北斗・ヴァルヴレイヴ2・モンキーターンV が戻り、マイジャグラーVIは3日分でなく10日分で選ぶ）。対象12/20は22枠・63台で前とまったく同じ |
| 404の機種を飛ばして続ける | 済 | 実サイトで 1:16:00 に1回だけ404→5秒後に一覧へ戻り、次の機種から最後まで |
| PC全試験 | 済 | `TZ=JST-9` 1,706件 OK。全体ゲートは流していない（ビルド・公開なし） |
| 長町南・幸町・名掛丁の12/23の予測 | **未確認** | 1:29 の時点で取り込み中（352・457・227台）。窓が閉じたあとに保存される |

- **枠が抜けた原因**：台データオンラインの機種名は P’s CUBE の書き方で、サイトセブンの間（11/4〜12/19）の書き方と13機種で違う（12/22は71台）。学習の計算には 11/12 の名寄せ表（`daily_learning_names.py`）が効いていたが、その前の「候補の枠」（`baseline_groups` → `daily_learning_pscube.mjs`）は保存した名前のまま数えるので、「3日以上の記録」が無い機種として枠ごと消えた。12/22 夜の「日次学習への影響」の検討で見落としていた。12/20の予測にあって12/23に無いほかの3機種（吉宗・ゴジラ対エヴァ2・ミリオンゴッド）は、台番号の前の機種が替わっているので台の移動とみている。
- **直し**：`daily_learning_runtime.one_name`。Node の計算へ渡す写しで、台データオンラインの行だけ名寄せ表の名前にそろえる。予測に残す機種名・台、保存データ、画面の名前は変えない。方式の版に `+daidata-names-20261223` を足し、対象日 12/21 までは同じ方式として数える（`counted_method`）。12/23の予測1日だけは途中の版なので、前後どちらとも混ぜない。
- **画面の翌日候補（PC・Android・閲覧ページ）は変えていない**（11/12 の利用者の決定「候補の一覧・画面の名前は変えない」のまま）。名前が変わった機種は 12/20〜の記録だけで選ぶので、しばらく材料が少ない。
- **404 の原因**：12/21に入った機種（Lバジリスク甲賀忍法帖IV）の12/20のページはサイトに無い。止まって3分後に同じページを開き直すだけなので、過去の日を取ると先へ進めなかった。直し（`daidata_session._skip_missing`・`_return_if_due`、`daidata_browser.py`）：過去の日の機種ページが404のときだけ、その機種を「この日のページが無い機種」と数え、3〜5秒おいて機種一覧へ1回戻って次へ進む。続けて5機種を超えたら今までどおり止める。403・429・ほかの失敗・当日の一覧の404は今までどおり止める。完了の文に機種名を出す。
- 途中の失敗：AIが実行手順（`../outputs/daidata-first-run-20261222/run_day.py`）の書き換えで変数を1つ消し、1回目は一覧を開いただけで始まらなかった。2回目は上の404で止まったので、自動の再開の前に自分の窓を閉じた（保存済みの台は残り、3回目はそれを飛ばした）。
- **次の手順**：①動いているPCアプリは古いコードを読み込み済み。12/24の予測（12/23分の取り込みのあと）より前に、取り込みが終わってから1回開き直す。取り込み窓は開くたびに新しいコードで動く。②長町南・幸町・名掛丁の12/23の予測が保存されたかを見る。
- 閲覧ページ・共有カレンダーの公開は不要（見え方を変えていない）。APKは未更新（利用者の指示待ち）。`outcomes`・`decisions` は開いていない。

## 2026-12-23 06:35 Claude：止まったメルヘンの窓とPCアプリを閉じ、アプリだけ開き直した

- 依頼：利用者「一回閉じて開きなおして」「取り込み窓は開かなくていい」。
- メルヘン3店の12/22分は 1:17 ごろから保存が止まっていた（1:16:21〜1:17:10 が最後）。長町南・幸町の6窓のうち5窓は「人間認証待ち」、長町南・下は「取り込み中」の表示のまま。ほぼ同時に止まった原因は未確認。AIの待ち処理が時間切れで終わるまで気づかず、1:29 に「取り込み中」と誤って報告した（保存時刻を見ていなかった）。
- 6:31 PCアプリ、続けて取り込み窓8つを通常の方法で閉じ、6:32:21 に `start.cmd` でアプリだけ開き直した。`9c12426` の名前の直しは 12/24 の予測から効く。6:33:52 にアプリから開いた取り込み窓が1つあるが、AIは開いていない（触っていない）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 12/23の予測：長町南 | 済 | `run.log` 06:32:45「固定保存しました」。12/22分は352台（ふだん356台。無い4台 506・509・681・692 は1台だけの機種） |
| 12/23の予測：P-STATION | 済 | 1:06 保存（名前の直しの前の版、14機種） |
| 12/23の予測：幸町・名掛丁 | 未保存 | 12/22分が457台（479台以上で保存）・227台（231台以上で保存）。12/23 23:30 より前に続きを取り込めば保存される |

## 2026-12-23 06:50 Claude：台データオンラインの取り込み窓で、開いた直後の広告も読み込まない

- 依頼：利用者「台データオンラインひらくとすぐ広告でてくるけど、これをブロックすることって可能？」→ 案を伝えて「OK」。
- 原因：自動取り込みがONの間は対象ページ以外を全部止めていたが、OFFの間（窓を開いた直後・止まったあと）は何も止めていなかった。
- 変更（`database/daidata_session.py`）：`AD_HOSTS`（広告の配信元）と `is_ad()`。`_document_allowed` は、OFFの間も広告の配信元だけは通さない。ONの間の動きは同じ。jQuery・表の並べ替え・字体・アクセス解析・サイト自身は止めない。サイトセブン・メルヘン・P’s CUBE の窓は変えていない。
- 新しい広告が出たら：`../outputs/daidata-first-run-20261222/ad_probe.py`（窓を1回開いて通信先だけを数えて閉じる）で配信元を見て `AD_HOSTS` に足す。サイトへのアクセスは1回増える。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 開いた直後の広告が出ない | 済 | 実サイトの一覧を直す前・後に1回ずつ：広告の枠 複数→0、止めた通信4件（flux-cdn・geniee 2・doubleclick）で、その先の約50の配信元は呼ばれない |
| 一覧・取り込みカード・取り込み状況の表示は同じ | 済 | 同じ確認でリンク76・カードあり・「済 3/3」などの表示が同じ |
| 自動取り込みの動きは同じ | 済（試験） | `test_ads_are_not_loaded_even_before_auto_starts` を追加。PC全試験 1,707件 OK |
| 機種・グラフのページで直した版の取り込み | 未確認 | 次の取り込みで見る |

## 2026-12-23 朝 Claude：台データオンラインの広告を止める／設定付きパチンコ「SAO」の記録（P-STATION・幸町）と共有カレンダー（公開済み）

- 依頼：①台データオンラインを開くと出る広告を止める（`cf4b358`、実サイトで確認済み）②パチンコ1機種（eソードアート・オンライン ファントムMJ6、12/21 導入、4円）のグラフ・大当り回数・差玉を保存し、共有カレンダーに「SAO」の項目で出す ③同じ画面にノーマルタイプのような推定設定（設定差の表は利用者の画像：初当り 1/229・225・219・208・189、LT突入率 50.0・50.8・52.2・54.4・57.5%、出玉率 97.5・100.1・107.2・114.9・133.3%、設定1・2・4・5・6）④幸町でも同じ機種。
- 利用者と決めた範囲：スロットの差枚・勝率・翌日候補・日次学習には混ぜない。出すのは共有カレンダーだけ（閲覧ページ・Android・PCの一覧には出さない）。P-STATION はスロットの自動取り込みが終わったら続けて1ページ取る。
- 保存：`database/sao.py`（`data/sao.sqlite3`、店・日・台ごと1行。保存のたびに `sao-records.json` を書いて同期フォルダへ）。今までの「パチンコの記録」（`pachinko.sqlite3`、決めた末尾だけ）とも別。
- P-STATION：`daidata_sao.py`・`assets/daidata_sao*.js`。差玉は日別と週間のグラフの比・最大持ち玉で目盛りの段を絞った幅つきの値（`sao-graph-v1`）。日がたまるほど狭くなるので、保存のたびに全日を計算し直す。
- 幸町：`meruhen_sao.py`。今までの取り込み窓の「表」「グラフ」の取り込みのまま、機種名がこの機種のときだけ全台を順に開き、終わったら次のまだの日の台一覧へ進む（「取り込む日」は「指定なし」にする。日を固定すると、別の日のページは今までどおり保存を断る）。
  - 縦軸の上端は 1,000・2,000〜20,000（2,000刻み）・40,000〜（20,000刻み）。最大持玉 ÷ 線の上り幅でほぼ決まる。根拠は10〜11月に取り込んだ幸町の4円パチンコのグラフ88枚（差玉が1つに決まる57・幅26）。残る段は通常時1回転に減る玉 3.5〜18玉（1つに決まった43台の実際は 4.1〜13.4）で絞る。
  - 総回転数は電サポ中の回転も含む。当り履歴は新しい10回分だけ（12/21 の308番台のグラフと並びを照合）。推定設定の分母は「履歴の回転数の合計＋今のスタート」、回数は履歴の件数。初当りが11回以上の日はその10回分の推定で、画面にもそう書く。
- 推定設定（`share_viewer/sao.mjs` `saoSetting`）：初当り確率だけの二項分布の割合で、合う順に2つ。注記の決まりはノーマルタイプと同じ。1日分では設定ごとの差が小さく、ほとんど絞り込めない。LT突入率・出玉率は表の値を載せるだけ。
- 保護ページ（`protection_redirect`）は利用規約の同意画面で、同意を押すと「認証中…」になり Cloudflare の確認が出る（取り込みカードの裏に隠れる）。今回、同意は利用者の許可を得て Claude が押し、Cloudflare の確認は利用者が済ませた。Cloudflare の確認は AI がしない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| P-STATION 12/21・12/22 の各4台 | 済 | 実サイトで3ページ。12/21 はサイトの表示と一致 |
| 幸町 12/21・12/22 の各3台（306〜308） | 済 | 12/21 の大当り合計124回がサイトの機種合算と一致。12/22 は別の窓1つで5ページ（`../outputs/meruhen-sao-20261223/capture_day.py`） |
| 共有カレンダーに同じ値 | 済 | 公開済みの `sao.mjs` に同期フォルダの `sao-records.json` を通して確認。公開先で `test_share_viewer_browser` PASS（320/393/1280px） |
| スロットの表示・記録が変わらない | 済 | 下の全試験。幸町の保存が本体DB・`pachinko.sqlite3` を作らない試験あり |
| 全体ゲート | 済（注あり） | ALL PASSED（124項目、`C:\w\gate-sao.log`）。途中で幸町の分（`a300de0`）を足したので、PC試験の全体 1,730件を `a300de0` で流し直して OK |
| 本当の差玉との照合 | 未確認 | サイトに数字が無い |
| スロット完了後にSAOを自動で取る動き | 未確認 | 作り物の試験だけ。次の P-STATION の取り込みで見る |
| P-STATION の累計スタートが電サポ中の回転を含むか | 済：含まない（同日に4台の履歴で確認。下の「点検と名掛丁の追加」） | 画面の注意書きは外した |

- 公開：共有カレンダー `database-share` `12d0363`（版 `f96664ec41b9`、元 `a300de0`）。閲覧ページは表示の変更なし・未公開。APKは未更新（利用者の指示待ち）。
- Google：「読み取り専用スクリプト」をバージョン29に更新（`fabdb744fec4` → `ebd07b9332e4`、同じデプロイ）。`?file=sao` で応答することを確認。自分用のスクリプトは変えていない。
- 12/23 の日次学習の予測：P-STATION・長町南は保存済み。幸町（457台、479台以上必要）・名掛丁（227台、231台以上必要）は朝の時点で未保存。

### 2026-12-23 朝 Claude：取り込みカードに「幸町のSAOを開く」ボタン（PCの取り込み窓だけ、未送信）

- 依頼：利用者「幸町のsaoを、開く。ボタンを追加して」。メルヘンの取り込み窓のカード（店を開くボタンの並び）に足した。押すと、まだ取り終えていない一番古い日のSAOの台一覧を開く（全部済んでいれば確定したいちばん新しい日）。取り込み日は「指定なし」に戻し、「表だけ取り込む」は外す。自動取り込みがONのとき・保存中は理由を出して開かない。取り込みは今までどおり自動取り込みのONで始める。
- 変更：`meruhen_sao.open_url`・`_Bridge.open_sao`・カードのJS（`browser_import.py`）。
- 試験：`test_meruhen_sao`（11件）と取り込みカードに関わるPC試験、カードの画面試験9本 OK。実サイトでボタンを押す確認はまだ。すでに開いている窓には出ない（開き直すと出る）。
- 小さな変更なので、次のコードの送信と一緒に送る（CIの分数の節約）。

### 2026-12-23 朝 Claude：SAOの点検と直し／名掛丁の追加／共有カレンダーに3店舗の表示項目（基準 `597ccaf`）

- 依頼（利用者）：「あと修正や改善点ないか検討して」→ 3点の直しを承認／「名掛丁もデータ追加候補にいれて、3店舗別にまとめる」／「SAOの3店舗別のデータは共有カレンダーに表示項目をつくってそこで表示」／「名掛丁に入ったのは12/21です」／「名掛丁のSAOの台一覧を開いたので取り込んで」／「SAOも終わったら窓を自動で閉じるようにして」／「ゲート通ったら公開と送信まで進めて」。
- 控え（`sao.py`、`c3afef5`）：全項目の `sao-backup.json` を `data` と同期フォルダの両方に書く。本体に無い記録が控え・前の書き出しに残っているときは、どちらも上書きせず一言を出す（サイトから取り直せるのは約1週間分だけのため）。**戻し方**：`database` フォルダで `.venv/Scripts/python.exe sao.py restore data`。
- 幸町の推定設定：初当りが履歴（新しい10回分）より多い日は「総回転数 − 1.2×連チャン回数」を通常時の回転の概算にして、その日の全部の初当りを使う（それまでは10回分だけ）。
- P-STATION の初当りの確かめ（利用者「ピーステの初当たり明らかにおかしいね」）：許可を得て308・310・321・322番台のページを1回ずつ開き、当り履歴103/107回と突き合わせた。履歴の回転の合計＋今のスタート≒累計スタートなので、**累計スタートは通常時の回転だけ**。「残り保留の当りを初当りに数えている」という Claude の仮説は外れ。107回は設定6の期待約105・設定1約87（4台×2日の少ない回数で、店の設定を示すものではない）。店の実際の差玉との照合は未確認。
- 名掛丁（ベガス名掛丁、`vegasnakakecho`）：幸町と同じ系列のサイトなので `meruhen_sao.py` をそのまま使い、店を分けて保存する。幸町との違いは2つ。
  - 台一覧が10列（スタート・前日最終スタート・初当り・最大持玉などが混ざる）。`TABLE_EXTRACT_BODY` が、パチンコの4つの見出しを名前で探して列を選ぶ（列の数がずれた行・見出しの重なりがあれば使わない）。
  - グラフに縦軸の数字（16,000 … −16,000）が出る。ページの文字から上下の揃った数字を読み（`axis_top`）、差玉を幅なしで決める。幸町のページには出ないので今までの計算のまま。
  - URLの区分の値（`kind_code`、今回は `P`）が時間で変わる店なので、カードに「SAOを開く」ボタンは付けない。利用者がSAOの台一覧を開き、「取り込む日」を「指定なし」にして自動取り込みをONにする。日を固定すると次の日の一覧で止まる。
- 終わりの動き：取り込む日が無くなったら自動取り込みをOFFにし、スロットと同じく知らせを残して**窓を閉じる**。スロットの一括取り込みの窓（`_bulk`）では止めるだけ（スロットの完了と取り違えないため）。手動の取り込みでは閉じない。
- 共有カレンダー：トップの「最新営業日の店舗比較」の下に「SAO（設定付きパチンコ）3店舗」の欄（`saoSection`）。どの店を選んでいても出る。店ごとの一番新しい日とこれまでの差玉・台数・初当り確率、「詳細を見る」で台ごとの画面。画面の中でも3店舗を切り替えられる。店どうしは足し合わせない。店全体の推定設定は、台ごとに設定が違い誤解を招くので出さない。店ごとの「SAO」ボタンはこの欄に置き換えた。記録が1つも無ければ欄ごと出さない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 名掛丁 12/21・12/22 の各6台（274〜279） | 済 | 実サイトで自動取り込み（一覧2＋台12ページ）。12/21 の大当り・総回転数は一覧の画面と6台とも一致、合計258回も一致。12/20 以前へは戻らない |
| 名掛丁の差玉 | 済 | 縦軸の数字で決定。幅つきだった277番（12/21、−40,000±8,000→−32,000）・274番（12/22、−9,960）は1ページずつ開き直した |
| 終わったら自動取り込みがOFF | 済 | 名掛丁の実サイトで確認 |
| 終わったら窓が閉じる | 未確認（試験だけ） | `test_auto_capture_stops_when_nothing_is_left`。次のSAOの取り込みで見る |
| 控え | 済 | 26台分が `data` と同期フォルダにある（12/23 8:34） |
| 「幸町のSAOを開く」ボタン・スロット完了後のP-STATIONのSAO | 未確認 | 次の取り込みで見る |
| 本当の差玉との照合 | 未確認 | サイトに数字が無い |
| 全体ゲート | 済（注あり） | `2deca5f` で124項目中123項目 OK（`C:\w\gate-sao3.log`、作業フォルダー `C:\w\sao3`）。落ちたのは `test_daidata_import` の「生成する同期スクリプトと保存済みの .gs が一致」1件（下の注） |
| ゲートの後の差分（`3f75a85`・`461b201`・`9428098`：表の読み取り・縦軸・窓を閉じる） | 済 | `9428098` で PC全試験 1,739件 OK、落ちた `test_daidata_import` を含むJS・画面試験14本 OK。`share_viewer` はゲートの後に変えていない |
| 共有カレンダーの公開 | 済 | `database-share` `b562db5`（版 `f29ab2aece2f`、元 `9428098`）。公開先の21ファイルが一致、公開先で `test_share_viewer_browser` PASS（320/393/1280px）、公開先の `sao.mjs` に同期フォルダの記録を通して3店舗の値を確認 |

- 注（`test_daidata_import`）：Windowsで新しく checkout した作業フォルダーだと、`pscube_cloud_sync.gs` が全行 CRLF になり、生成側は一部だけ LF にそろえるので、改行の形だけで必ず落ちる（改行をそろえると122,423文字で一致）。生成元の2ファイルは `f8cc7f8` から変わっていない。本体のフォルダーでは通る。試験は変えていない。直すなら、生成側と比べる側の改行をそろえる（未着手）。
- 名掛丁の最初の取り込みは、直した読み取りの窓を `../outputs/meruhen-sao-20261223/open_list.py`（台一覧のURLから始まるいつもの窓）で開いて行った。
- 閲覧ページは表示の変更なし・未公開。Googleスクリプトの貼り替えなし。APKは未更新（利用者の指示待ち）。

### 2026-12-23 昼 Claude：SAOの傾向の学習（ローテーションなど。スロットとは別）（基準 `16f5f02`）

依頼（利用者）：「各店舗のsaoのパチンコについて、ローテーションなどの傾向がないかスロットとは別に学習していってください」。

- 決めごと・式・模擬の結果・限界は `SAO_PATTERN_PLAN_20261223.md`（12/23 の記録を見る前に固定）。8つの傾向（いつも強い台・据え置き・入れ替え・順送り2方向・へこみ台上げ・曜日・日付の末尾）を店ごとに調べ、証拠が480倍を超えたら「確認」と出す。
- 部品：`share_viewer/sao_patterns.mjs`（計算だけ。ほかを読まない）、`share_viewer/sao.mjs`（`saoLearning`・`saoLearningHtml`）。共有カレンダーのSAOの日の画面の、台の一覧の下に「傾向の学習」（8つの証拠の強さ）と「日ごと・台ごと」（初当り確率と差玉、新しい14日）を出す。
- 計算はページの中で、`?file=sao` の記録から毎回最初の日からやり直す。PC側の保存・同期ファイル・Googleスクリプトは変えていない。スロットの日次学習・採点・候補・記録DBには触っていない。
- 使うのは確定した記録の初当り確率だけ。差玉は「前の日にマイナスだったか」にだけ使う。12/21・12/22 は規則の前に見ているので証拠に数えない。
- 公開するファイルが1つ増えた（`sao_patterns.mjs`）。`stage_share_viewer.py`・`sw.js`・画面試験・Android入口の試験の一覧をそろえた。
- 採らなかった案：差玉の順位で学ぶ（釘・運の影響が大きい）、線を下げて早く「確認」にする（模擬の誤りは0〜1%と余裕があるが、5%以下の保証が無くなる）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 傾向が無い店で誤って「確認」にならない（3店・8つ合わせて5%以下） | 済（模擬） | `simulate_sao_patterns.mjs`、6通り×600回×2種の回転数で 0.0〜1.0% |
| 傾向がある店で何日かかるか | 済（模擬） | 1台2,700回転で「いつも強い台」50〜60日、「順送り」76〜98日で半数が確認。くじ引きのような「入れ替え」・数日の「据え置き」は180日でもほとんど確認できない |
| 証拠の計算が正しい | 済 | `test_sao_patterns.mjs` 7件。全部の道すじを1つずつ足した別の計算と一致、順送りの向き、台の入れ替わり、営業中の記録を使わない |
| 画面 | 済 | `test_share_viewer_browser.mjs`（320/393/1280px）。名掛丁6台の実際の記録で320pxもはみ出しなし |
| 実データの傾向 | 未確認 | 12/23 の記録から数え始める（まだ0日） |
| 全体ゲート | 済 | `0bef4de`、本体フォルダーで `check_before_build.sh`、125項目すべて OK・ALL PASSED（`C:\w\gate-saolearn.log`） |
| 共有カレンダーの公開 | 済（利用者「はい、公開と送信までお願いします」） | `database-share` `6c9e0f1`（版 `ea967cbab100`、元 `1c9bb2b`）。ゲートのステージと完全に同じ。公開先の全ファイル一致、公開先で `test_share_viewer_browser` PASS（320/393/1280px）、実際の記録で3店舗とも「これから数え始めます」（12/22まで） |
| GitHubへの送信 | この記録のコミットまでを `database-ci` へ1回で送る | 送信後のCIの結果は未確認。上の2タブの試験がまた落ちることがある |

- 閲覧ページは表示の変更なし。Googleスクリプトの貼り替えは不要。APKは未更新（利用者の指示待ち）。

#### CIの結果（`16f5f02`、[51203087686](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51203087686)）：失敗（`full` の1件だけ）

- `pc`（ubuntu・windows）は成功。`full` で落ちたのは `test_viewer_drive_hold_browser` の1件（205行目「両タブ完了後もdrive_haltなし」）。`f8cc7f8`〜`16f5f02` は閲覧ページのソース（`database_android/web`・`lib`）を変えていない。同じ試験は手元のゲート（`2deca5f`・`0bef4de`）では OK。再実行はしていない。
- 考えられる原因（小さな例では再現、CIで起きたのが同じ順かは未確認）：`web/storage_report.mjs` の `phaseStarted` は、ロックの一覧を取ってから localStorage の記録を読む。別のタブが更新を終えて記録を消し、ロックを手放した直後に、こちらのタブにまだ消える前の記録が見えていると、終わった更新を「途中で終わった」と数えて `drive_halt`（起動時の自動更新を6時間止める印）を付ける。12/17 に直した「一覧のあとに始まった実行」とは逆の、「一覧の直前に終わった実行」のすき間。2つのタブが同時に記録を読んで書くと、消した記録が書き戻されることもありうる（こちらは再現していない）。
- 影響は、閲覧ページを2つのタブで同時に開いたときだけ。印が付いても手動の更新は使える。直しは下の「閲覧ページの2タブ同時更新の数え違い」（`9258d36`）で行った。

#### CIの結果（`c4a356f`、[51237945526](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51237945526)）：成功（`full`・`pc` 2つ）

### 2026-12-23 Claude：閲覧ページの2タブ同時更新の数え違い（基準 `c4a356f`、直し `9258d36`）

依頼（利用者）：CI `51203087686` の失敗を受けた「次は、この閲覧ページのすき間を直しましょうか？」に「はい」。

- 原因：ほかのタブが書いた localStorage は少し遅れて届く。診断の1項目（`database-viewer-diag`）に全部の実行を入れて読んで書いていたため、①終わった実行がまだ残って見え、ロックはもう無いので「途中で終わった」と数える、②古い一覧の書き戻しで、終わった実行が復活する・数えた回数や止める印が消える、の2つが起きていた。本物の Chromium の2ページで再現した（直す前、600回中41〜44回を途中と数え、最後まで終わった回数も454〜459回しか残らない）。CI の失敗が同じ順で起きたかは確かめられていない。
- 直し（`database_android/web/storage_report.mjs`）：実行ごとの項目 `database-viewer-run:<識別>` に分けた（書くのは始めたページだけ。終わり・途中と数えたときに消す）。`log.runs`・`log.running` は写しとして残し、試験・計測の道具の読み方は変えていない。終わったあと1秒待って読み直し、書き戻しで消えていたら1回だけ数え直す（3回まで）。ロックはその確認のあとに手放す。二重に数えないよう、数えた実行の識別を60秒控える（`log.done`）。
- 保った仕様：本当に閉じた・落ちた更新は数えて6時間止める、Web Locks の無いブラウザーと前の版の記録は今までどおり数える、手動の更新はいつでも使える。
- 試験の変更：「終わった実行のロックは手放す」は、終わった直後はまだ持ち、約1秒後に手放すことを確かめる形に変えた（待ち方だけ。最後に0件になる条件は同じ）。
- 残る限界：公開後も、前の版のまま開きっぱなしのタブは古い書き方を続ける（読み込み直すまで）。iPhoneのSafariの2タブでは確かめていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 直す前に落ち、直したあとに通る試験 | 済 | `test_viewer_storage_report.mjs` に3件。直す前は3件とも失敗（本物の2タブの試験は300回中36回を数え違え）、直したあとは全23件合格 |
| 本当に途中で終わった更新は数えて止める | 済 | 同じ試験の既存分と「別のタブの書き戻しで消えても、本当に途中で終わった印は残る」 |
| 2タブの重ね続け | 済 | 直したあと、3通りの速さ×3回ずつで、途中と数えた0回・終わった回数の抜け0回 |
| 2タブの画面試験を10回 | 済 | ゲートの閲覧ページで `test_viewer_drive_hold_browser.mjs` 10回すべて PASS（3本同時に分けて流した。1本ずつの連続ではない） |
| 全体ゲート | 済 | `9258d36`、`check_before_build.sh`、125項目 OK・ALL PASSED（`C:\w\gate-tabs.log`） |
| 閲覧ページの公開 | 済（利用者「はい」） | `database-viewer` [`47408f3`](https://github.com/keyanbaitian6-cell/database-viewer/commit/47408f3)（source `9258d36`）。公開中（`ad6a708`）との差は `storage_report.mjs` の1ファイルだけ、`stage_viewer.py` の出力はゲートの閲覧ページと `diff -r` で同じ。Pages [51243392332](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/51243392332) 成功、配信の58ファイルすべて SHA-256 一致 |
| 公開先での動き | 済（PCの Chromium） | メルヘン版と P’s CUBE版を同時に開いて区切りを100回ずつ：途中と数えた0回、止める印なし、実行中の印の残り0、ページのエラー0 |
| 利用者のiPhone | 未確認 | 公開後に Safari の2タブでは試していない |
| GitHubへの送信 | この記録のコミットまでを `database-ci` へ1回で送る | 送信後のCIの結果は未確認 |

- 画面の見た目・数字の変更なし。共有カレンダー・PC・Googleスクリプトは変えていない。APKは未更新（利用者の指示待ち）。
- 元に戻す手順：`database-viewer` は `git revert 47408f3`、本体は `git revert 9258d36`。残った `database-viewer-run:` の項目は前の版では使われないだけで、害はない。

### 2026-12-23 Claude（Opus 5.6）：database全体の点検と、修正用の依頼文5本（基準 `e329845`）

依頼（利用者）：「Opusがverupしたので、database全体的に修正点や改善点がないか洗い出してください。その後修正するためのコピペ用プロンプトを作成してください」。点検と文書だけで、コード・公開ページ・DB・Googleスクリプト・同期フォルダは変えていない。

指摘21件の場所・根拠・直し方と、貼り付け用の依頼文5本は [`DATABASE_REVIEW_20261223.md`](DATABASE_REVIEW_20261223.md) にある。同じ作業フォルダを使うので、1から順に1つずつ進める。

**急ぐもの**

- 指摘1：Codex（クラウド）が12/21に直して公開した5件（閲覧 `e0d659a`・共有 `0afca65`、source `148e21f`）が、12/22 20:42の公開（閲覧 `a11eedf`・共有 `f5d3228`、source `97317ce`）で消えた。元の `cloud/20261221-viewer-calendar`（`ced2d9f`）が main に取り込まれていないため。上の「2026-12-22 夜 追記」の `e0d659a..a11eedf`・`0afca65..f5d3228` がその置き換え。
- 指摘3・4：イベント学習の答え合わせ用の予測が、対象日の前日分がそろう前に固定される。途中のデータで固定された未採点の3行（対象 12/22 の幸町の段階3と `sw:juggler_day5_zoro`、対象 12/23 の幸町の段階3）は、12/28 23:30以降の実行で採点に入る。対象 12/11 の長町南・幸町の段階3も足りないデータで固定され、こちらは採点済み（結果は見ていない）。

**公開するときの注意（依頼文1の自動の確認が入るまで）**：公開先の最新コミットの文にある `source ○○` を、`git merge-base --is-ancestor ○○ HEAD` で確かめる。含まれないときは、main に無い直しを消してしまうので公開しない。今の公開中の版（閲覧 `47408f3`・共有 `6c9e0f1`）は含まれる。

**過去の記録の訂正**

- 12/17昼の「過去の点検（12/2・12/3・12/13）の『未対応』は、どれも利用者の判断で現状維持と決まったもの」は、12/13の6・7・9・10・11・12・14・15には当てはまらない。直しも、見送りの判断の記録も無い。今回の指摘8・7・13・19・20・6・9・17として入れ直した。
- 同じ節の「今の同期フォルダに `.tmp` が1つも無く、直しが効いている」は、直下だけの確認だった。`backups` の中に10個・約528MBある（うち8個は12/5以前の日付）。

**12/17の約束（DNSにつないでいるプログラム）の結果**：`ports.log` の `dns_tcp_top` に、12/19〜12/23の毎日、取り込み窓の `msedgewebview2.exe` が出た（合計429行、3秒間に最大64本、12/22 19:22）。決めてあったとおり案1に進める（依頼文4の1）。12/18 0:41のポート不足（UDP）は、WebView2 の DNS の接続が0本のときに起きているので、案1だけで無くなるとは限らない。

**CI [51243664898](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51243664898)（`e329845`）の失敗**：`pc` 2つは成功。`full` の `test_viewer_shared_calendar_browser` 1件が、3回目の入力「先の日イベ」のあと「保存」が押せずに時間切れ。12/17の49842694757、12/22の51082150077と同じ場所。この試験だけが共通部品 `browser_event_input.mjs` を使っていない。CIで文字が届かない理由は未確認。再実行はしていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 消えた5件の確認 | 済 | 公開ファイルの文字の数の比較（報告書の指摘1の表）。`34d4dc2`・`148e21f`・`c9cba03`・`ced2d9f` はどれも HEAD に含まれない |
| 取り込めるか | 済（写しで試しただけ） | `git merge-tree` でぶつかるのは `AI_COLLABORATION.md` だけ。合流後の写しで PC `test_event_calendar` 33件・`test_share_viewer.mjs` 50件・Flutter 4ファイル49件合格 |
| CIの失敗の直し方 | 済（写しで試しただけ） | `enterEventName` に替えた写しの画面試験が3回とも PASS（`9258d36` のゲートの閲覧ページ） |
| 指摘5〜10・13の再現 | 済（架空データ） | 一時フォルダの小さなDB。条件と結果は報告書の各指摘 |
| 予測が固定された時点のデータ | 済 | `event-learning/state.sqlite3` の保存時刻と各台の保存時刻（読み取り専用）。`rule_outcomes`・`model_outcomes` は鍵の有無と件数だけ。`daily-learning` の `outcomes`・`decisions` は開いていない |
| 報告書の参照先 | 済 | 書いたコミット・ファイル・行番号が実在することを確かめた |
| PC全試験・全体ゲート | していない | コードを変えていないため |
| 公開・スクリプト貼り替え・APK | していない | 点検だけ |
| 実機・対象サイト・評価日前の成績 | 見ていない | 決まりどおり |

- 利用者に決めてもらうこと（急がない）：「設置ちょうど3台の機種」の3日合計を台番号で追うか機種で追うか、PCアプリを閉じるときに変化が無ければ書き出しを省くか。
- 次の手順：利用者が依頼文1から順に貼る。済んだものは、冒頭の「いま生きている引き継ぎ」から消す。

## 2026-12-23 午後 Claude（Opus 5.6）：点検の依頼文1〜5の直し

- 依頼：利用者「全部claudeがすすめていいよ」（`DATABASE_REVIEW_20261223.md` の依頼文1〜5）。基準 `e654c01`。
- 作業は、本体の作業フォルダ（依頼文1）と、別の作業フォルダ `C:\w\evfix`（依頼文2〜5）で行い、main へ取り込んだ。

**依頼文1：消えた直しを戻す**（`4cf11cf`・`e2df9d3`）
- `cloud/20261221-viewer-calendar` を main へ取り込んだ。ぶつかったのはこのファイルだけで、両方の記録を残した。
- 公開前の確認を足した（`database_android/tool/published_source.py`）。公開先の最新コミット文の `source <番号>` が、いま公開しようとしている履歴に含まれていなければ止まる。`stage_viewer.py`・`stage_share_viewer.py`・`publish_share.yml` のすべてに効く。
- `push_ci.py` は、まだ取り込んでいない `cloud/*` のブランチがあれば知らせる（止めない）。
- 不安定だった `test_viewer_shared_calendar_browser.mjs` は、イベント名の入力を共通の部品に替えた。

**依頼文2：イベント学習**（`32c98f5`）
- 予測を固定するのは、いま日次学習が予測する日だけ、その店の前日分がそろったときだけにした（日次学習と同じ `ready()`）。2日先は画面に出すだけ。答え合わせも、対象日の分がそろうまで保留する。
- 予測に版 `fixed-v2` と入力日を付けた。前の版の予測・採点は消さずに残し、採点・ルール重み・比較には使わない。**ルール重みは、新しい版の答え合わせが3回たまるまで 1.0 に戻る。**
- 機種の拾い方・イベント名のそろえ方・隣の台の判定を `database/event_rules.py` に1つだけ置き、候補側と学習側で共用した。
- 物理3連は番号の続いた台だけを数える（P-STATION は末尾4・9の欠番だけまたぐ）。期待値は、全部の並べ方を数えた値と一致する試験を付けた。
- 日別集計は、機種名・プラス判定・規則の版が変わったら作り直す。候補の履歴は、追記に失敗したら次の回でやり直す。

**依頼文3：書き出しと一時ファイル**（`e1a83e6`）
- 共有のイベント履歴を合わせた結果が今と同じなら、本体DBに書かない。
- 起動時の片付けの対象に、`backups` の中と `.checking-` の付く名前を加えた。
- `database共有/backups` の一時ファイル10個（527,690,546バイト）は、名前と大きさを報告書の表と照合してから、Windowsのごみ箱へ移した（フォルダ `backup-tmp-20261223`）。

**依頼文4：取り込み窓と保存**（`489db92`）
- 取り込み窓のブラウザは Windows の DNS を使う（`AsyncDns` を切る。12/17に決めた案1）。メルヘンの窓には、これだけを別に渡す（`use_system_dns`）。取り込みの間隔と回数は変えていない。
- P-STATIONのイベントは、読むところから書くところまでを1つの取引にした。バックアップの読み込みも、同じ条件で別の日の分が消えることを再現したので、同じく直した。
- 前向き検証のiPhone用の書き出し先は、同期フォルダのドライブ文字に合わせる。計画・予測・成績には触っていない。
- 一括取り込みの台帳は、読むだけなら書き込みの鍵を取らない。サイトセブンと台データオンラインの窓にも、ブラウザ部品が落ちた記録（`process_failed`）を足した。

**依頼文5：残り**（`32a283d`）
- 指摘18：落ちていたのは PC の `test_daidata_import.py` ではなく `database_android/tool/test_daidata_import.mjs`。原因は、生成側の部品も CRLF になることだった。生成物を必ず LF にそろえ、`.gitattributes` に `*.gs text eol=lf` を足した。`.gs` の中身は変えていない。
- 指摘19：**次にGoogleスクリプトを貼り替えるときに一緒に直す。** `meruhen_cloud_sync.gs`・`viewer_history_adapters.js` の時刻の比較がミリ秒までなので、削除の印と同じミリ秒に入った記録を捨てる。
- 指摘20：架空のデータで再現した。Driveから届いた内容の記録が0台で、書き出し時刻が端末より新しいと、端末に覚えていた台が0台になる（`ViewerData._mergeRecords` の `freshDays.isEmpty`）。直し方の案は、このとき端末の記録を残すこと。まだ直していない（利用者の返事待ち）。
- 指摘21（`AGENTS.md` の文）と片付けの候補は、案と一覧を利用者に見せて返事を待つ。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 12/21の直し5件が公開ページに戻る | 済 | 閲覧 `0ce9c5c`・共有 `4826350`（`ve0c2c47e82e5`）、どちらも source `e2df9d3`。Pages は両方 success。配信中の全ファイル（閲覧57・共有23）のハッシュが、送った中身と一致。中身はゲートの stage と一致 |
| 公開の上書きが起きる前に止まる | 済 | `test_published_source.py` 5件 |
| 前日分がそろうまで予測を固定しない | 済 | `test_event_learning_fixed.py` 12件（直す前のコードでは12件とも落ちる） |
| 共有の履歴があっても、変化が無ければ書き出しを省く | 済（試験） | `test_output_coalesce.py`（success→unchanged→unchanged、変えると success） |
| 取り込み窓が Windows の DNS を使う | 済（模擬） | `smoke_capture_dns.py`（実 WebView2・localhost。自前の DNS の仕事：直す前13回、サイトセブン／台データの指定0回、メルヘンの指定0回） |
| 同時に保存した別の日のイベントが消えない | 済 | `test_pscube_event_lock.py` 4件（うち3件は直す前に落ちる） |
| PCの全試験（直した版） | 済 | `32a283d` で 1,769件 OK（3つに分けて同時に流した：595・489・685件） |
| 全体ゲート | 済（依頼文1の分） | `e2df9d3` で ALL PASSED（`C:\w\gate-rv1.log`）。依頼文2〜5の差分には、PCの全試験と、改行に関係するJSの試験4本（`test_daidata_import`・`test_pscube_cloud_sync`・`test_viewer_parts`・`test_event_history_shared`）を流した。公開物は変わらない |
| 実際の取り込みでの DNS の本数・`unchanged` | 未確認 | 次の取り込みのあとに `ports.log`・`output-runs.jsonl` を見る |

- **PCアプリは `database/start.cmd` で開き直すまで、今回の直しが効かない。** イベント学習は 12/28 23:30 までに開き直す（途中データで固定された前の版の3行の採点が始まる前）。
- Android の APK は未更新（利用者の指示待ち）。Googleスクリプトの貼り替えは不要。
- 実 WebView2 の模擬ページでは、`smoke_site777_session`・`smoke_daidata_session`・`smoke_auto_capture`（メルヘン）が、新しい指定で最後まで通った。`smoke_browser_lifecycle` は `database-viewer.json` が無くて落ちるが、直す前の `e2df9d3` でも同じところで落ちる（今回の直しが原因ではない。同じ日の夜に直した。下の「2026-12-23 夜」）。

## 2026-12-23 夕方 Claude（Opus 5.6）：利用者が選んだ4件の直しと片付け、CIの失敗の直し

- 依頼：利用者「決めて欲しいことは選択形式で掲示してくれると助かります」。選択形式で聞き、次のとおり決まった。**今後も、利用者に決めてもらうことは選択形式で出す。**
  - 指摘20（Driveから台が0件の内容が届くと端末の台が消える）：直して公開。
  - `AGENTS.md` に台データオンラインの決まりを足す：見せた文で足す。
  - PCアプリを閉じるときの書き出し：前回から変わっていなければ省く。
  - 「設置ちょうど3台」の3日合計：計算はそのまま、文を「同じ台番号の3日合計」にする。
  - 片付け：`C:\w` の古い作業の写し、`database` 内の試験フォルダ3つ、中身が main にあるブランチ3つ、済んだ予約（2027/1/5 9:00）。
- 前の送信（`3a75501`）のCI（run 51256280775）は、pc の2つが成功、full が1件で失敗した（`test_viewer_drive_hold_browser`）。原因は試験の待ち方。12/17に最後の照合 B6（`answer`）を足したのに、B5（`variety`）の終わりで待っていて、その間のすき間で抜けていた。閲覧ページの不具合ではない。

**直したこと**
- 閲覧ページ（`viewer_data.dart` の `_mergeRecords`）：届いた台が0件で、端末に台があれば、端末の台を残して「Googleドライブから届いた台が0件だったので、前の内容を表示しています。」と出す。イベント・🌈・取得状況は、届いた分も合わせる。日別読み込みの端末は、もとから日別キャッシュが古い日を残すので当たらない（`fetchViewerParts` を読んで確認）。
- PCアプリを閉じるとき（`output_worker.py`・`app.py`・`core.py`）：本体DBの写しの指紋・日付・同期フォルダが前回の書き出しと同じなら書かない。手動の更新や🌈とまとまったとき、前回が失敗と記録されているとき、共有フォルダのファイルが欠けているときは書く。PCアプリの全期間の書き出しも指紋を残すようにしたので、そのあと変化が無ければ、取り込み窓を閉じたときの書き出しも省く。
- `event_candidates.py`：文だけを変えた。並べ方・数え方は変えていない。
- 試験（`test_viewer_drive_hold_browser.mjs`・`test_viewer_refresh_lifecycle_browser.mjs`）：最後の照合 `answer` まで待つ。照合の一覧（`storage_report.mjs` の `OPTIONAL`）の最後が変わったら、待ち方も直すよう試験が知らせる。

**片付け**（フォルダはWindowsのごみ箱。戻せる）
- `C:\w` の、12/16より前から使っていない612個・7.7GBを `w-old-20261223` にまとめて移した。gitの写し7つに、未送信のコミットと中身の変更が無いことを確かめた。
- **残したもの**：`C:\w\hist.sqlite`・`hist2.sqlite`（12/10・12/11、合わせて約340MB）。ブラウザの閲覧履歴の写しで、利用者に見せた説明に入っていなかったため。表の名前と件数だけを見て、中身は読んでいない。
- `database/tmp-auto-smoke-qrtofmaa`・`tmpplgab5v7`・`tmpv9cc6060`、作業用フォルダ `wt-meruhen-peer-completion`・`wt-meruhen-stalled-windows`。
- 消したブランチ（戻すなら `git branch <名前> <番号>`）：`dl-archive` `b06b639`、`fix/meruhen-peer-completion` `3d467bf`、`fix/meruhen-stalled-windows` `ea57fa1`。どれも同じ差分が main にある（`git cherry` で確認）。
- Claude の予約 `viewer-day-store-stage-b-deadline` を消した。12/28・2027-02-03 のグラフの確認の予約は残っている。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 0件が届いても端末の台が残る | 済 | `viewer_data_test.dart` に5件（直す前は、架空のデータで残った台が0） |
| 変わっていなければ、閉じるときに書かない。変わっていれば書く | 済（試験） | `test_output_coalesce.py` の `CloseAppTests` 7件、`test_output_worker.py` 1件。本物のDBの写し（読み取り専用）2回の指紋が一致 |
| CIで落ちた試験が直る | 済（手元） | 待ち終わりの直後に1.2秒おき、答え合わせを遅らせた写しでは、前の試験はCIと同じ `answer` で落ち、直した試験は通った |
| 全体ゲート | 済 | ALL PASSED（`C:\w\gate-rv2.log`、PC 459秒・Flutter 353秒・JS/画面 407秒）。`2293d2a` で始め、JSの段の前に試験2本の直し `fca95ab` を入れたので、JSは `fca95ab` の中身で流れた |
| 閲覧ページの公開 | 済 | 閲覧 `d1c4769`（source `fca95ab`）。Pages は success、配信中の57ファイルのハッシュが一致。中身はゲートの stage と一致 |
| 実際にPCアプリを閉じたときの時間 | 未確認 | 次に閉じたあと、`output-runs.jsonl` の「PCアプリを閉じるとき」が `unchanged` かを見る |

- 共有カレンダーは変わらないので公開していない（3日合計の文は、PCが書き出す候補のファイルに入る。PCアプリを開き直して候補を作り直したあとに変わる）。
- Android の APK は未更新（利用者の指示待ち）。Android のアプリの同じ処理には触っていない。
- **CI：`42a7f00` で成功**（pc の Ubuntu・Windows、full の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51261854702 ）。前の `3a75501` で落ちた `test_viewer_drive_hold_browser` も通った。
- 残していた `C:\w\hist.sqlite`・`hist2.sqlite` は、利用者の了解でごみ箱へ移した（2026-12-23 夕方）。返事待ちは無い。

## 2026-12-23 夜 Claude（Opus 5.6）：実WebView2の確認 `smoke_browser_lifecycle.py` が落ちるのを直した

- 依頼：利用者「お願いします」（「このプログラムが止まる原因を調べて、直しましょうか？」への返事）。基準 `bd16617`。
- **原因**：アプリの不具合ではなく、確認用プログラムが古かった。12/7 の `08781a3`（洗い出し#8）から、単独の取り込み窓は、保存を1回も始めずに閉じたら書き出さない。この確認は保存をしないまま窓を閉じ、書き出したファイルを読もうとしていた。最後に直したのは 12/4 で、CIでも全体ゲートでも流れない（`test_*.py` ではない）ので、気づかれなかった。
- **直したこと**（`database/tests/smoke_browser_lifecycle.py` だけ。アプリの動きは変えていない）：窓を2つ、別々のプロセスで開いて閉じる。
  - 保存した窓：保存の処理が終わらないうちに窓を閉じる。終わりを待ってから、その台も入れて書き出すかを見る。保存の処理の起動・数え方は本物（`_Bridge._spawn`）で、起動するプログラムだけをこの確認のファイルに替えている。
  - 何も保存しなかった窓：同期フォルダに何も書かず、窓の記録に `backup_skipped`（`no_saves`）が残るかを見る。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 最後まで通る | 済 | `database/.venv/Scripts/python.exe tests/smoke_browser_lifecycle.py`（`database` で実行）を2回、どちらも2つの PASS・約9秒。ローカルの空ページ・一時DB・一時同期先だけで、対象サイトは開かない |
| 不具合を見つけられる | 済 | `browser_import.py` の写しを壊した3通り（保存の終わりを待たない／いつも書き出す／書き出さない）で、どれも失敗した |

- PCの全試験・全体ゲートは流していない（変えたのは、どちらでも流れないこの確認用プログラムだけ）。公開・APK・Googleスクリプトは関係しない。
- 取り込み窓を閉じるときの動きや、閉じたあとの書き出しを変えたら、この確認も手で流す。
- **CI：`8568170` で成功**（pc の Ubuntu・Windows、full の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51291248087 ）。

## 2026-12-23 夜 Claude（クラウド）：クラウドで見つけた11件の直し（`cloud/20261223-cloud-fixes`、main へは未取り込み）

- 依頼：利用者「全部claudeがなおしていいんだよ」（クラウドでの点検の報告11件への返事）。選ぶところ3つ（5・6・9）は、報告で勧めた案で進めた。
- 基準：`database-ci` の main `f4c5e0a`（正本の main `9533484` をすべて含む。push の直前にも確かめた）。
- 環境：Linux のクラウド。実データ・対象サイト・Windows・実機は使っていない。**Flutter が無いので、Dart の試験は流していない。**

**直したこと**
1. 長町南・幸町・名掛丁のイベント（`core.py`）：読む前に書き込み権を取る。2つの画面が同時に保存すると、片方の日が消えた。P-STATION は点検の指摘13で直っていて、こちらが残っていた。共有ファイルに変わりが無いときは、今までどおり書き込み権を取らない。
2. 日ごとの勝率まとめ（`html-day-summary.json`）：書き出しは一時フォルダの写しから作るので、本体DBの隣にあるまとめが閲覧用に毎回入っていなかった。写しに持たせ、まとめだけを作り直したときも書き出す。まとめのファイルがあるPCでは、次の1回は必ず全部書く。
3. SAO：P-STATION の0回転の台を、グラフが無くても取り終えたとみなす（回転数の項目名が店で違った）。
4. 公開元の照合（`published_source.py`）：公開コミットの要約に古いコミットや日付があると、元のコミットと取り違えた。件名の最後の括弧を先に見る。`publish_share.yml` に任意の入力 `published_source` を足した（ふだんは空）。
5. まとめて削除（PC・Android）：「両店舗のこの日すべて」はベガス名掛丁も消す。動きは変えず、「全店舗のこの日すべて：長町南・幸町・ベガス名掛丁」と出す。
6. SAOの控え（`sao.py`）：共有カレンダー用の `sao-records.json` だけが壊れたときは、控えが読めれば作り直す。控えが壊れたときは今までどおり何も上書きせず、壊れたファイルの場所と名前、直し方を出す。
7. SAOの状態（`daidata_session.py`）：記録を読めずに止まったのに「取り込み済みです」と出ていた。取り込んでいないと出す。
8. イベント履歴（`event_history.dart`）：「保存名の対応」の一覧と、顔文字の読み上げの名前が半角カナのままだった。表示だけ全角にし、保存する名前は変えない。
9. 共有カレンダーのSAO（`share_viewer/app.mjs`）：0件で届いても、端末に保存した分を残す。
10. 途中ファイルの片付け（`file_io.py`・`app.py`）：確かめている途中のバックアップ（`.….json.checking`）と、`%TEMP%` に残ったDBの写しのフォルダ（`database-output-`・`database-snapshot-`・`database-daily-read-`）を、1日を過ぎたものだけ片付ける。中に写し以外のファイルがあるもの・リンクには触らない。
11. 更新状況の見出し：「長町南・幸町」を「長町南・幸町・ベガス名掛丁」にした。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 1 同時に保存しても両方の日が残る | 済 | `test_meruhen_event_lock.py` 3件（新規。直す前は2件失敗） |
| 2 まとめが閲覧用に入る。変わらなければ書かない | 済 | `test_output_coalesce.py` 1件（取り込み窓の書き出しと、PCアプリの書き出しの両方） |
| 3・6・7 SAO | 済 | `test_sao.py` 5件（どれも直す前は失敗） |
| 4 公開元 | 済（試験） | `test_published_source.py` 2件。ワークフローは動かしていない |
| 5・11 店の名前（PC） | 済 | `test_database.py`（名掛丁の行と画面の文を足した）・`test_backup_output_status.py` 1件 |
| 9 共有カレンダー | 済 | `test_share_viewer_browser.mjs` に10件→0件→エラー→4件の順の確認（直す前は欄が消えて失敗）。320/393/1280px も通った |
| 10 片付け | 済（Linux） | `test_file_io_cleanup.py` 5件。実際の `%TEMP%` は使わない |
| 5・8 Android と閲覧ページ | **試験は書いたが未実行** | `bulk_delete_test.dart`・`event_history_test.dart` |
| PCの全試験 | 済（Linux） | 1,794件、失敗0・飛ばし1（3つに分けて同時に流した。`test_output_coalesce.py` は、試験の引数を直したあとに流し直した） |
| JS試験 | 済 | Flutter のビルドが要らない87本が成功。ビルドが要る30本は未実行 |

**PC側で確かめること**
- Windows の PC 全試験、Flutter の試験と `dart format`、ビルドが要る JS 30本＝全体ゲート。
- PCアプリは開き直すまで直しが効かない。開き直したあとに、同期フォルダの `database-viewer.json` に `day_summaries` が入るか（入れば、共有カレンダーの台データが無い古い日に「何台中何台プラス」が出る）。
- `%TEMP%` の1日より古い写しのフォルダが片付き、画面に「DBの写しを…片付けました」と出るか。
- P-STATION の実サイトで、0回転の台のグラフがどう出るか（試験は作り物）。
- 9 は共有カレンダーの公開、8 は閲覧ページの公開で反映する。5 と 8 の Android は、次の APK まで変わらない（APK は利用者の指示があるときだけ）。

**取り込み手順**（`AGENTS.md` の「クラウド作業の引き渡し」）
1. `git status` で別の作業が混ざっていないことを確かめ、`git fetch origin cloud/20261223-cloud-fixes`（origin は正本 `imakurudev-eng/database`）。
2. 最新の main へ `git merge --ff-only FETCH_HEAD`。main が進んでいれば `git merge FETCH_HEAD`。
3. 上の未確認の試験を流し、結果をここに足す。
4. `python tools/push_ci.py` で1回で送る。そのあと `git push origin --delete cloud/20261223-cloud-fixes`。

- **次に Google スクリプトを貼り替えるとき、一緒に直すもの**（今回は触っていない）：`viewer_drive_script_readonly.gs` は、SAOのファイルが16MBを超えると0件を返す。エラーを返すほうがよい。

### PC側の結果（2026-12-24 1:02〜、Claude Opus 5.6、このPC）

- 取り込み：`database-ci` の main `f4c5e0a`（正本の main `9533484` を含む）から `b8b28f0` へ早送り。作業ツリーに別の作業は無かった。コードは直し足していない。
- `dart format`：6ファイルのうち、違いは `event_history.dart` の959行だけ。今回変わった行ではないので触っていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 5・8 の Flutter の試験 | 済 | `bulk_delete_test.dart`・`event_history_test.dart` 22件（足した試験を含む。試験も画面も直さずに通った） |
| 全体ゲート（`b8b28f0`、`CHECK_JS_JOBS=2`、`TZ=JST-9`） | **ALL PASSED** | 工程8つとJS 117本が成功、失敗0・未実行0。PC 1,794件（Windows、飛ばしなし）・UTCのイベント33件・Flutter 1,018件。静的解析は参考の指摘34件のみ。1:04〜1:31。記録 `C:\w\gate-cloud1223.log`・`C:\w\cbw-cloud1223` |
| 2 `day_summaries` | 済（あることだけ） | 同期フォルダの `database-viewer.json`（12/24 1:27 の書き出し）に `day_summaries` がある。共有カレンダーでの見え方は未確認 |
| 10 `%TEMP%` の片付け | 一部 | 1日より古い写しのフォルダは0個。開く前に古いものがあったか・画面に「片付けました」と出たかは見ていない。12/23 12:27 の `database-snapshot-` が1つ残り、まだ1日たっていない（12/24 12:28 以降に片付く見込み） |
| 3 P-STATION の0回転の台（実サイト） | 未確認 | 12/24 1:22 に SAO 4台を保存（グラフ4）。0回転の台があったかは見ていない |

- PCアプリは、取り込みの43秒後（1:03）に利用者が `b8b28f0` で開いた。ゲートの間も、利用者の取り込み窓が同時に動いていた。
- **12/23 分の取り込み中に見えたこと（原因は調べていない）**：メルヘンの一括で3窓が `/cookies_permission` の人間認証待ちになった（1:08・1:13・1:17）。「長町南・下」は1:13から1:25まで「ON・ページ切り替え待ち」のまま動かなかった。利用者の指示で6窓を×と同じ方法で閉じ、1:31 に一括取り込みのボタンで6窓を開き直して、保存が再開した。ベガス名掛丁の単独の窓も、1:27〜1:31 に同じ「ON・ページ切り替え待ち」の画面のままだった。

### 送ったあとの結果（2026-12-24 朝、Claude Opus 5.6、このPC）

| 要件 | 結果 | 証拠 |
|---|---|---|
| CI（`54bf19d`、`database-ci`） | 成功 | full・pc ubuntu・pc windows の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51383098121 |
| 使い終わったブランチ | 削除済み | 正本の `cloud/20261223-cloud-fixes` と `database-ci` の `claude/lucid-thompson-yt0u7m`（どちらも main に含まれることを確かめてから） |
| 12/23 分の取り込み | 表は全店済み、グラフは長町南の12台が残り | 長町南 356台（残り：L/押忍番長番付/PA7 7台・L戦国乙女5L8 5台）、幸町 532台・ベガス名掛丁 256台（残り0）、P-STATION は 1:22 に完了 |
| 12/24 の日次学習 | 4店とも保存済み | P-STATION 1:23（候補60台）、長町南（67台）・幸町（122台）・ベガス名掛丁（43台）は 8:00。`run.log` は 8:00:56 に終了、`errors.log` の12/24の行は0件。イベント別候補は 8:01:23。成績の表（`outcomes`・`decisions`）は開いていない |

- **長町南の12台**：一括の3窓を 1:31 に開き直したあと、1:34 に `/nagamachiminami/protection_redirect`（利用規約の同意→人間確認）で止まり、朝まで進まなかった。利用者がグラフの取り込みを頼んだが、人間確認はAIではできないため取れていない。
- **日次学習が朝まで待っていた理由**：メルヘンの取り込み窓が4つ開いたままだった。単独の窓（1:05 に開き、直後に `navigation_failed`、その後は記録なし）があると `meruhen_held` はメルヘンの3店を全部待つ。長町南の一括3窓は長町南を待たせる。保存する画面が開いている間は待つ、という決まりどおりの動きで、不具合ではない。利用者の了解を得て 7:59:59 に4窓を×と同じ方法で閉じると、9秒後に学習が始まった。
- 長町南の 12/24 の予測は、12台のグラフが無いまま固定した（利用者に伝えたうえで決定）。あとで12台のグラフを取っても、12/24 の予測は変わらない。

### 閲覧ページと共有カレンダーの公開（2026-12-24 8:35〜、Claude Opus 5.6、利用者「閲覧ページと共有カレンダーを公開して」）

| 要件 | 結果 | 証拠 |
|---|---|---|
| 閲覧ページ（イベント履歴の機種名を全角で出す） | 公開済み | `database-viewer` [`c1091d7`](https://github.com/keyanbaitian6-cell/database-viewer/commit/c1091d7)（source `e666aae`）。前の版 `d1c4769` との差は `main.dart.js` だけ。Pages [51464989756](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/51464989756) 成功 |
| 共有カレンダー（SAO が0件で返っても、前に保存した分を残す） | 公開済み | `database-share` [`ea03124`](https://github.com/keyanbaitian6-cell/database-share/commit/ea03124)（source `e666aae`、版 `94a5546671e3`）。前の版 `4826350` との中身の差は `app.mjs` の SAO の1か所と版の文字。Pages [51464980866](https://github.com/keyanbaitian6-cell/database-share/actions/runs/51464980866) 成功 |
| 試験した物と同じか | 済 | 今のコードから組み立て直し、全体ゲート（`b8b28f0`）の `viewer`・`share` と `diff -rq` で一致。`b8b28f0` から後の変更は .md だけ |
| 記録・接続先の混入 | なし | `stage_viewer.py`・`stage_share_viewer.py`（記録の文字列90種、共有はスクリプトIDも） |
| 配信の中身 | 済 | 公開URLの全ファイルが公開コミットと一致（閲覧ページ57・共有カレンダー23） |
| 公開URLで開くか | 済（PCの Chromium、記録なしの最初の画面だけ） | 閲覧ページのメルヘン版・P’s CUBE版、共有カレンダーの通常・Android入口の4つで、ページのエラー0・読み込みの失敗0 |
| 利用者のiPhone・実データでの表示 | 未確認 | 全角の機種名、SAO 0件のときの残り方、`day_summaries` の見え方 |

- 元に戻す手順：公開先で `git revert c1091d7`・`git revert ea03124`。
- Git Bash で閲覧ページを組み立てるときは `MSYS_NO_PATHCONV=1` が要る（付けないと `--base-href` が書き換わり、組み立てが止まる）。

### 長町南の残り12台のグラフ（2026-12-24 8:52〜8:57、Claude Opus 5.6、利用者「長町南の窓を1つだけ開いて、残り12台取り込んで」）

- **結果：12台とも取り込み済み。** 12/23 分は長町南 356台・幸町 532台・ベガス名掛丁 256台で、グラフの残りはどれも0台（保存済みDBを読んで確認、8:57:24）。窓は 8:57:11 に閉じ、8:57:30 に同期フォルダへ書き出し済み。上の「長町南の12台が残り」はこれで済み。12/24 の予測は 8:00 に固定済みで、変わっていない。
- 手順：「メルヘンワールドを取り込む」で1窓だけ開く → 取り込む日を 12/23 → 「上から取り込む」→「1000円46枚スロット」→ 利用規約の画面。「同意する」は利用者の指示でAIが押した。人間認証のチェックは押していない（AIは押さない）。そのあと利用者側で先へ進み、残りは自動で取れた。
- **見つけたこと**：「同意する」を押すと「認証中…」になり、右下に Cloudflare の「私はロボットではありません」が出る。アプリの操作パネル（倍率1.75）がその上に重なり、見えない（利用者の指摘で確認）。パネルを「−」で3段小さくすると見えた。昨夜の「認証待ち」の窓が進まなかった原因がこれかは確かめていない。→ 同日に直した（次の節）。
- パネルの倍率は、終わったあと `data/browser_layout.json` で元の1.75に戻した。

### 取り込みパネルが認証のチェックを隠さないようにした（2026-12-24 9:00〜、Claude Opus 5.6、利用者「パネルが認証のチェックを隠さないように直して」）

- 対象：PCのメルヘンの取り込み窓（長町南・幸町・ベガス名掛丁、単独と一括）。12/22 の記録にも「取り込みカードの裏に隠れる」とあり、少なくとも2回目。
- 原因：パネルは窓の下端まで高さを使う。サイトは規約の画面の右下（端から約10px）に 300×65 の Cloudflare のチェックを出すので、倍率1.75のパネルがちょうど重なる。
- 直し：規約の画面（URLの道が `/protection_redirect`）で、窓の下86pxをあける。（訂正：初めは `/cookies_permission` にも同じ指定をしていたが、この画面は `is_allowed_url` の対象外でパネル自体を入れず、働かなかった。次の次の節の直しで外した）手で動かしても、「＋」で大きくしても、その範囲には入らない。よけた位置は保存しないので、次の画面では元の位置と大きさに戻る。入りきらないボタンはパネルの中をスクロールすると出る。
  - `database/assets/capture_card.js`：位置を決める共通の処理に `bottomSpace`（既定0）。サイトセブン・台データオンラインの窓は渡していないので変わらない。
  - `database/browser_import.py`：上の2つの画面で86を渡す。`database/auto_capture.py`：高さの上限からも引く。「－」「＋」のあとに高さを決め直す（前の倍率のままで、ふつうの画面でも大きくすると窓の下へはみ出していた）。
- 認証のチェックはAIもアプリも押さない。見えるようにしただけ。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 規約の画面でチェックが隠れない | 済（偽のページ） | 新しい `test_meruhen_auth_check_visible_browser.mjs`。直す前は「カードの下端946がチェックの上端875を隠している」で失敗、直したあと合格。昨夜の窓の大きさ・小さい窓・下へ動かしたカードの3通りで（試験には Cookieの案内 も入れてあるが、実際の窓ではパネルが出ない）、大きくした場合と右下へ動かした場合も見る |
| ふつうの画面は今までどおり | 済 | 2画面×窓3種×置き方4種の24通りで、直す前と位置・大きさが同じ |
| 関係する画面試験 | 済 | `browser_import`・`capture_card`・`auto_capture` を使う16本が合格 |
| PCの全試験 | 済 | `python -m unittest discover -s tests`（Windows、`TZ=JST-9`）1,794件 OK・飛ばしなし、7分25秒 |
| CI（`97d5a33`、`database-ci`） | 成功 | full・pc ubuntu・pc windows の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51471583119 |
| 実サイトの規約の画面 | 未確認 | 確かめるためだけに開いていない。次に認証が出たときに見る |

- 取り込み窓は開くたびに今のコードを読むので、PCアプリの開き直しは要らない。全体ゲートは流していない（APK・Web公開のビルドは無く、閲覧ページ・共有カレンダー・Android・Googleスクリプトは変えていない）。

### 改善点の検討：認証待ちと、待たされる学習（2026-12-24 9:26〜、Claude Opus 5.6、利用者「あとは改善点がないかを検討して」）

- 読んだもの：`data/logs/meruhen-browser.log`（12/7〜12/24、認証待ち42回。途中の窓を含む）、`data/daily-learning/run.log`、コード。成績の表（`outcomes`・`decisions`）は開いていない。サイトには触れていない。コードは変えていない。
- 認証待ちの場所：規約の画面21回（抜けて取り込みに進んだ5・閉じた16）、`/cookies_permission` 17回（進んだ1・閉じた16）、ほか4回。閉じて30分以内に同じ窓を開き直したのは、規約2回・Cookie 6回・ほか1回で、すべて取り込みに進んだ（開き直しの効果かは、比べる相手が無いので言えない）。
- 5時間以上の認証待ちは4晩・のべ14窓（12/8・12/18・12/23・12/24）。メルヘン側の学習の保存は、窓が閉じた直後の 6:39・20:57・6:32〜6:43・8:00 だった。

| 案 | 中身 | 状態 |
|---|---|---|
| 1 | 表もグラフも残り0の店は、取り込み窓が開いていても学習を始める（残りがある店は今までどおり待つ）。12/24 は幸町・ベガス名掛丁が残り0で待っていた。12/11 の決定（`meruhen_held`、案A）を変えるので、利用者の決定が要る | 実装済み（次の節） |
| 2 | 待ちの文を画面ごとに分ける。規約の画面は「機種一覧へ進めませんでした」としか出ない。`/cookies_permission` は「済ませてください」と出るが、12/22 の記録では押すボタンが無い | 実装済み（次の節） |
| 3 | どの窓が学習を待たせているかを本体の画面に出す。5分の知らせ（`AuthHold`）は一括の窓だけで、単独の窓は状態を書かない。12/24 は単独の窓が 1:05〜7:59 に開いたままで、3店を待たせた | 実装済み（次の節） |

- 勧めないこと：同意・認証を自動で押す、窓を自動で開き直す（サイトの保護に触れ、アクセスも増える）。

### 認証待ちの窓で学習を待たせない・待ちの案内・待たせている窓の表示（2026-12-24 9:40〜、Claude Opus 5.6、利用者「a」＝前の節の案1〜3をまとめて直す）

- 対象：PCアプリだけ。閲覧ページ・共有カレンダー・Android・Googleスクリプトは変えていない。予測の作り方・採点も変えていない。
- **1. 終わった店の学習を先に始める**（12/11 の決定〔`meruhen_held` 案A〕への追加）
  - 取り込み窓が機種一覧の全機種を照合し、表もグラフも残り0と確かめたら、店ごとに `data/capture-complete/店.json` に印を残す（一番新しい営業日の1つだけ）。新しい `database/capture_wait.py`。
  - 学習の側（`app.py` `open_sources`）は、印があり、今のDBを数え直しても残り0の店を、窓が開いていても待たない。印が無い・読めない・残りがある店は、今までどおり待つ。保存した行を数えるだけにしないのは、一覧の途中まで取った店を「残り0」と取り違えるため。
  - 印を残さないとき：営業日の23:00より前に取った表がある（窓が取り直すことがある）／表だけの取り込み／台情報の無い機種がある日／リンクの無い台が残った日。
  - 変えていないもの：イベント別候補と幸町のバラエティの週表は、今までどおり窓がすべて閉じるまで待つ。ただしイベント別候補は、3店とも残り0と確かめたら窓が開いていても動く。
- **2. 待ちの文**（`browser_import.check_page_message`・`auto_capture.py`）：規約の画面は「同意する」と右下の確認を、Cookieの案内は閉じて開き直すことを書く。押す・開き直すのは利用者で、アプリはしない。
- **3. 待たせている窓**：本体の「日次学習」の行に「待っている窓：メルヘン（01:05から）」を足す。10分以上新しい保存が無ければ、窓を確かめるか閉じるよう書く。1つだけ開いた窓も出る。5分の知らせ（`AuthHold`）の文も、新しい待ち方に合わせた。
- サイトへのアクセスは増えない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 終わった店だけ先に学習が始まる | 済（試験） | `tests/test_capture_wait.py`。12/24 と同じ形（店の分からない窓が開いたまま、幸町・名掛丁は残り0、長町南は残りあり）で、前の待ち方では始まらず、新しい待ち方では2店が始まる |
| 取りかけの店・印の無い店・読めないときは待つ | 済（試験） | 同上 |
| 残りの数え方が実データで合う | 済 | このPCの本体DBを読むだけで確認。12/23 の3店はどれも残り0（合わせて0.09秒） |
| 待ちの文・待っている窓 | 済（試験） | 同上、`test_daily_status.py`、`test_meruhen_auth_check_visible_browser.mjs` |
| 関係する画面試験 | 済 | 16本が合格 |
| PCの全試験 | 済 | Windows、`TZ=JST-9`、全1,816件（足した22件を含む）OK。`discover` で読み込み、ファイルを3組（677・576・563件）に分けて同時に流し、2分51秒。初めに `tests.名前` で呼んだ回は、試験どうしの読み込みができず10件がエラー（呼び方の誤りで、コードの不具合ではない） |
| CI（`4b0e3cb`、`database-ci`） | 成功 | 利用者「はい」で 10:57 に送信。full（約14分）・pc ubuntu（約2分）・pc windows（約7分）の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51487098589 |
| 実際の夜の動き | 未確認 | 次に取り込み窓が残った夜に、`run.log` の保存時刻と `data/capture-complete/` を見る |

- **PCアプリを開き直すと効く**（1・3は本体、2と印は次に開く取り込み窓から）。全体ゲートは流していない（APK・Web公開のビルドは無い）。

### 2026-12-24 夜 Claude（クラウド）：差枚の無い日の表示・スマホの「戻る」・まとめのコピー（利用者「他に改善点やこれを追加したほうがいいなどあれば検討、追加、公開まで」）

- 基準：`100b57dd`（`database-ci` の main。正本の main `9533484` を含む）。送り先：正本の `cloud/20261224-share-calendar-no-net`（同じ中身を `database-ci` の `claude/lucid-thompson-yt0u7m` にも置いた）。main への直接 push・PR・GAS貼り替え・APK/EXE作成はしていない。
- 環境：クラウドのLinux。実データ・対象サイト・Windows・実機なし。架空データで再現した。手元に Flutter は無く、Dart の確認は公開用ワークフローの全体ゲートで行う。成績の表は開いていない。

| | 直した・足したこと | 直す前 | 出る画面 |
|---|---|---|---|
| 1 | 差枚もグラフも1台も無い日は、勝ち負けを数えない | 大当たり0回の台が1台あるだけで「1台中0台プラス、勝率0%」と、マス・月間勝率・ひとことに出た | 共有カレンダー・PC・閲覧ページ・Android |
| 2 | 差枚も勝率も出せない日は、平均回転数と回転数TOP50を出す | マスが空で「記録なし」と同じ見た目。店舗比較は、82台の記録があるのに「記録なし」 | 共有カレンダーだけ |
| 3 | 端末の「戻る」で、開いた画面を1つずつ戻す | 台の画面まで開いて「戻る」を1回押すと、カレンダーごと閉じた | 共有カレンダーだけ |
| 4 | 末尾別の「平均G」、見出しの日付、「○台プラス」が途中で切れない・折れない。カレンダーの上に店名を出す | 393pxで「平均G 4333.…」「2026-12-／23」「台プラ／ス」 | 共有カレンダーだけ |
| 5 | 「この日のまとめをコピー」を足した | なし | 共有カレンダーだけ |

- 1・2のきっかけ：店のサイトの差枚・グラフの表示は、業界の自主規制で 12/26 から控えることになっている（`DATA_END_RULE_20261217.md`）。実際に消えるかは分からない。取り込みは変えていない（「先回りして作らない」の決定どおり）。変えたのは、消えた日に間違った数字を出さないことだけ。長町南 10/7（推定差枚を出さない日）も、共有カレンダーでは平均回転数が出るようになる。
- 4の末尾別の行は、差枚の分かる件数を、記録の件数と違うときだけ出す形に変えた。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 1を直す前は落ち、直した後は通る | 済 | `test_share_viewer.mjs`（足した2件が前は不合格）、`test_win_rate.py`（前は `(None, 0, 1, 0)`、後は `(None, 0, 0, 0)`） |
| 2〜5を直す前は落ち、直した後は通る | 済 | `test_share_viewer_back_browser.mjs`（新規、320/393px）。「戻る」の処理だけを外した写しでも不合格 |
| PCの全試験 | 済 | 1,818件 OK・飛ばし1（Linux、`TZ=Asia/Tokyo`、3組に分けて同時に） |
| ビルドの要らないJS試験 | 済 | 89本すべて合格（共有カレンダー関係26本は、公開用に組み立てた形で） |
| 見た目 | 済 | 320・360・393・1280pxを画面写真で確認。横のはみ出しなし |
| Dart（1の直しと `win_rate_test.dart`）・Flutterのビルドが要る試験 | 済 | 手元では流していない。公開用ワークフロー [51607499595](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51607499595) の全体ゲート（Flutter 3.47.1 のビルド込み）が成功 |
| 実機のiPhone・Androidでの「戻る」とコピー | 未確認 | Chromiumだけで確認 |
| 共有カレンダーの公開（12/24 23:45〜23:59） | 済 | `database-share` [`75d1050d`](https://github.com/keyanbaitian6-cell/database-share/commit/75d1050d)（source `1007b446`、版 `9dfba633960e`）。配信の中身は、手元で組み立てた形と全ファイル一致 |

- **PC側へ渡すこと**
  1. 正本の `cloud/20261224-share-calendar-no-net` を main へ取り込む（main が進んでいなければ `--ff-only`）。共有カレンダーをこのブランチから公開したので、**取り込む前に main から公開し直さない**（今回の分が消える。`published_source.py` が止めるはず）。
  2. 閲覧ページ（iPhone）を公開する。変わるのは1だけ。
  3. PCアプリを開き直す（1のPCの分）。APKは利用者の指示があるまで作らない。
  4. 閲覧ページが端末に控えた差枚表（`calendar_day_net.dart`）は、次にデータを読み込むまで前の数え方の値が残る。差枚の無い日が出る前に公開すれば影響は無い。

### 2026-12-25 朝 Claude（クラウド）：共有カレンダーを1日ずつ読む（メモリ。利用者「メモリ処理も重くなってないか確認してね。クオリティを落とさないように気をつけて」「処理法についてはdeepsearchし、最適な方法で」）

- 基準：前の節の `1007b446`（公開中の共有カレンダーと同じ中身）。送り先は同じ `cloud/20261224-share-calendar-no-net`（`database-ci` の `claude/lucid-thompson-yt0u7m` にも同じ中身）。main への直接 push・PR・GAS貼り替え・APK/EXE作成はしていない。
- **結論**：前の節の直しで重くなってはいない。ただし前からの作りで、読む間だけメモリが約500〜1,000MBまで増えていた。1日ずつ読む作りに変え、読む間の最大を3〜8割、読み終えて持つ量を6割減らした。**画面・数え方・端末の保存の形・検査は変えていない。** 調べたこと・採らなかった方法・測り方は `SHARED_CALENDAR_MEMORY_20261225.md`、作りは `EVENT_CALENDAR.md`「読み方とメモリ」と `database_android/VIEWER_INCREMENTAL_SYNC.md`「共有カレンダーの先書き」。
- 変えたこと（`share_viewer/app.mjs`・`data.mjs`、`database_android/tool/viewer_parts_client.js`）
  1. 端末の保存分もGoogleの部品も1日ずつ照合して行に直し、画面で使う小さな記録（`dayRacks`）にしたら、元の本文と行を手放す（`loadViewerDays`・`syncViewerDays`）。
  2. 「最新を読む」では、変わっていない日は読み直さず、画面に出している記録を使い回す。
  3. 同じ文字（店・日・機種名など）は1つだけ持つ。表示に使わない項目は持ち続けない。
  4. 読む途中で端末の保存先との接続が切れたとき（iPhoneでほかのアプリへ移ったときなど）は、開き直して1回だけやり直す。

|場面（架空15.3万件、Linuxの Chromium、前→後）|時間|読む間の最大（描画プロセス）|画面が固まる最長|読み終えて持つ量|
|---|---:|---:|---:|---:|
|初めて読む（5回ずつの中央値）|4,216→3,212ms|964→498MB|348→92ms|45.5→18.6MB|
|開く（6回ずつ）|1,277→1,040ms|530→374MB|383→105ms|46.9→18.4MB|
|最新を読む（1日だけ変わる、6回ずつ）|1,668→98ms|1,011→176MB|432→0ms（50ms未満は0）|45.6→18.6MB|

- 初めて読むときの最大は 493〜599MB と幅があり、別に測った1回は604MBで、合格線の600MBをわずかに超えた。3つの場面の中では、ここがいちばん余裕が少ない。
- 遅いスマホを想定して、CPUを4分の1に落とした測定（3回ずつ）：開く 5.5→5.0秒（固まる最長 1.6→0.4秒）、最新を読む 7.7→0.3秒（2.1→0.07秒）。
- iPhoneのSafariと同じエンジン（JavaScriptCore。Linuxの bun で読み込みのコードだけを動かす。描画と通信は入らない。3回ずつ）の最大：初めて読む 642〜841→176〜205MB、開く 368〜461→136〜141MB、最新を読む 541〜573→81MB。持ち続ける量は 49→31MB。
- JavaScriptが使える上限を絞った試験（1回ずつ）：直した版は40MBでも3つの場面とも終わる。前の版は120MBで開けず、160MB・200MBでも初めて読むときと「最新を読む」で落ち、250MBで3つとも終わる。
- 前の節の直しだけの影響（`100b57dd`→`1007b446`）：共有カレンダーは6回ずつ測り、時間・最大・残りとも差は揺れの範囲（開く 2,599→2,470ms・589→545MB、最新を読む 3,243→3,275ms・901→956MB。上の表とは測り方が違うので、表とは比べない）。PCの日の一覧は 67.0→67.6ms（168回ずつ）、使う量は＋2KB。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 画面が変わらない | 済 | 架空15.3万件で、前と後の4,238画面（全店・全月・全日、機種・台、並べ替え、検索、末尾別、バラエティ、回っていない台、月別・年間、日次学習、「最新を読む」の後）の中身を比べて違い0 |
| 直す前は落ち、直した後は通る | 済 | `test_share_memory_browser.mjs`（新規、実ブラウザ・2万件。前の版は6項目で不合格）、`test_share_history_reread_browser.mjs`（全日のまとめ読みが1回→0回） |
| 返す内容・端末に残る内容が、まとめて読む版と同じ | 済 | `test_viewer_day_sync.mjs`（新規14件。途中の失敗、壊れた保存、別のタブ、保存できない、接続切れ、旧形式、前の版と交互に使う） |
| 画面の計算が同じ・項目の書き忘れを見つける | 済 | `test_share_day_racks.mjs`（新規4件） |
| 開け閉めや更新で増え続けない | 済 | 7つの画面を30回ずつ開け閉めして1回0.3〜2.9KB、要素・聞き手・履歴の段は増えない。「最新を読む」12回で 18.7→19.0MB（9回目から頭打ち） |
| ビルドの要らないJS試験 | 済 | 92本すべて合格（共有カレンダーは公開用に組み立てた形で）。ビルドが要る5本も、共有カレンダーの部分だけを写しで流して合格 |
| PCの試験 | 済 | 今回 Python は変えていない。共有ページや記録の文書を読む9本だけ流して合格 |
| Flutterのビルドが要る試験（今回 Dart は変えていない） | 済 | 公開用ワークフロー [51673410538](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51673410538) の全体ゲートが ALL PASSED |
| 共有カレンダーの公開（12/25 6:52〜7:08） | 済 | `database-share` [`7f0ec6f`](https://github.com/keyanbaitian6-cell/database-share/commit/7f0ec6f)（source `b5a88113`、版 `f895110f9040`）。公開先のコミットも配信中のURLも、24ファイルすべてが手元で試験した組み立てと一致 |
| 公開URLで動くか | 済（PCの Chromium、架空データ） | 初めて読む・開き直し（通信0）・最新を読む（変わった2部品だけ）・圏外で開き直し・コピーのボタン・「戻る」。ページのエラー0 |
| 実機のiPhone・Androidでのメモリと速さ | 未確認 | 上の2つのエンジンだけで確認 |

- **気をつけること**：全日分の本文や行を、長く待つ `async` 関数の変数に入れない（使い終えても掃除されない）。`meruhenRecords`・`pscubeRecords` に項目を足したら `dayRacks` の2つの一覧にも足す（足し忘れは試験で落ちる）。古いスクリプトの全文と、旧形式の保存からの移行の2つは、今までどおり全部を読んでから直すので、メモリは減っていない。
- 元に戻す手順：公開先で `git revert 7f0ec6f`（この節の分だけ）。端末の保存の形は変えていないので、前の版に戻しても保存した記録はそのまま読める。
- **PC側へ渡すこと**：前の節の1〜4と同じ（同じブランチに今回の分も入っている）。閲覧ページ（iPhone）の動きは今回は変わらない（`web/viewer_parts.mjs` に使っていない関数が増えるだけ）。

### 2026-12-25 カレンダーを上へ Claude（クラウド）：共有カレンダーの並び替え（利用者が見本の画像を見て選択）

- 基準：前の節の続き（`3f7ba82d`）。送り先は同じ `cloud/20261224-share-calendar-no-net`。変えたのは**共有カレンダーだけ**（`share_viewer/app.mjs`・`index.html`）。閲覧ページ・Android・PCは変えていない。main への直接 push・PR・GAS貼り替え・APK/EXE作成はしていない。
- **利用者の決定（12/25）**
  1. 差枚の無い日の平均回転数は、PC・閲覧ページ・Androidにはまだ出さない。12/26 以降に、店のサイトから差枚が本当に消えたのを見てから決める。
  2. メモリ3GBの古いiPhone向けに初回をさらに軽くする直しはしない。
  3. カレンダーを店のボタンのすぐ下へ移す。月間勝率・月間差枚の2つの数字だけは、カレンダーのすぐ上に1行で残す。
- 変えたこと：並び順（`EVENT_CALENDAR.md`「カレンダーを上へ」）。月間の集計・店舗比較などの中身と計算は同じ。店舗比較と「月別・年間の勝率」がカレンダーより下になったので、そこで店・月を変えたらカレンダーの見える位置へ戻す。

| 要件 | 結果 | 証拠 |
|---|---|---|
| カレンダーが最初の画面に入る | 済 | 架空15.3万件・幅393pxで、升目の上端が 1,452→440px。320・393・1280pxと4店で、横のはみ出しなし |
| 直す前は落ち、直した後は通る | 済 | `test_share_viewer_insights_browser.mjs`（並び順、1行と集計の値の一致、切り替え後の位置）、`test_share_viewer_back_browser.mjs`（月を押した後の位置）。「戻す動き」だけを外した写しでも不合格 |
| ビルドの要らないJS試験 | 済 | 92本すべて合格（共有カレンダーは公開用に組み立てた形、版 `853b2bdd55e4`） |
| Flutterのビルドが要る試験（今回 Dart は変えていない）・公開 | 公開用ワークフローで行う | 結果は `database-share` のコミットと、ワークフローの記録を見る |
| 実機のiPhone・Android | 未確認 | Safariの上下のバーの分だけ狭いので、カレンダーの下の1〜2段は最初の画面に入らない見込み |

- **PC側へ渡すこと**：前の2つの節と同じ（同じブランチに今回の分も入っている）。取り込む前に main から共有カレンダーを公開し直さない。

## 2026-12-25 朝 Claude：幸町・名掛丁のSAOを、スロットの完了後に続けて自動で取る（基準 `100b57d`）

- 依頼：利用者「23以降幸町と名掛丁のsaoパチンコ自動取り込みされてない。組み込んでなかったのか」→ 選択肢から「スロット完了後に自動で取る」を選択。
- 原因：自動で続けて取るのは P-STATION だけだった。幸町・名掛丁は、台一覧を開いて自動取り込みをONにしたときだけ取る作り（12/23 の設計のまま）。`sao.sqlite3` を読み取り専用で確かめ、両店とも 12/21・12/22 だけ、P-STATION は 12/21〜12/24 の4日あった。
- 動き（`meruhen_sao.Follow`、`browser_import._Bridge.start_follow`・`check_follow`・`close_when_finished`）：
  - 窓がその店のスロットの残り0を自分で確かめて終わったら、閉じる前に、確定した日のうちまだのSAOを古い日から取り、終わったら閉じる。1台分の窓・一括の窓の両方。
  - 同じ店で続けるのは1つの窓だけ（`data/meruhen-sao-<店>.lock`）。別窓の完了を受け取って閉じる窓、「表だけ」の窓、長町南の窓、まだの日が無いときは、今までどおりページを開かずに閉じる。
  - 台一覧のURLは、前に実際に開けたURLの日付だけを替える。名掛丁は区分の値（今回 `P`）を決めつけない。値が変わって開けなくなったら、利用者が台一覧を開いて1回取り込めば、次からそのURLを使う。「幸町のSAOを開く」ボタンも同じURLを使う。
  - 台情報の無い日（店休日など）は飛ばす。
  - スロットは終わっているので、SAOでは人を待たない：保存のエラーは画面を出さずに窓へ知らせ、5分進まない・接続が切れたときも、理由を `errors.log`（`sao.follow`）と完了の知らせに残して閉じる。そのあと60分は、同じ店のほかの窓は続けて取りにいかない（`data/meruhen-sao-follow.json`）。残りは次にスロットが終わったときに取る。
  - 続けて取っている間に利用者がOFFにしたら、窓は開いたまま残す。
  - 一括の窓は、スロットの完了（照合の証拠つき）を先に知らせるので、ほかの2窓は待たずに閉じる。親画面は「完了（続けてSAOを取り込み中）」。
- アクセスの増え方（利用者に見せて了解）：1日に幸町 約4ページ（一覧1＋3台）、名掛丁 約7ページ（一覧1＋6台）。初回は 12/23・12/24 の分も取るので合わせて約22ページ。間隔は窓の設定のまま。
- 変えていないもの：スロットの記録・採点・日次学習、P-STATION のSAO、差玉の計算、共有カレンダー、Googleスクリプト。閲覧ページは表示の変更なし。APKは未更新（利用者の指示待ち）。
- 実窓の試験 `smoke_meruhen_bulk.py` は、正午前に流すと期待する日が1日ずれて落ちていた（本番は 12/7 から正午前は前の営業日で開く）。期待日を本番と同じ決め方にした。

| 要件 | 結果 | 証拠 |
|---|---|---|
| スロット完了→SAO→窓が閉じる（1台分の窓） | 済（模擬サイト） | 新しい `tests/smoke_meruhen_sao_follow.py`（実 WebView2）。スロットの一覧へ戻らない・空の日を飛ばす・0回転の台を開かないことも確認 |
| 一括の窓でも同じ、完了の証拠が残る | 済（模擬サイト） | 同 `--bulk` |
| 台の数字が欠けても止まったままにならない | 済（模擬サイト） | 同 `--broken` |
| 1つの窓だけ・別窓の完了・表だけ・長町南・休む時間・OFF | 済 | `test_meruhen_sao.py` 24件（うち新しい10件） |
| 今までの一括取り込み | 済 | `smoke_meruhen_bulk.py` 12項目 |
| PC全試験 | 済 | 1,826件 OK（7つに分けて同時に実行）。そのあと変えたのは実窓の試験2本だけ |
| 取り込みカードの画面試験 | 済 | 11本 OK |
| 実サイトでの動き・名掛丁の `P` が今も使えるか | 済（12/25 11:30） | 下の「実サイトでの結果」 |
| 12/23・12/24 のSAO | 済（12/25 11:30） | 同上 |

- 気づいたこと（未調査）：12/24 のスロットは 12/23 より幸町が32台・名掛丁が18台少ない（1台だけの機種がまだ無い）。0:58〜1:00 に開いた窓がいくつか開いたまま。
- 注意：直しは、このあと新しく開く取り込み窓から効く（すでに開いている窓は前の動き）。親画面の「続けてSAOを取り込み中」の表示だけは、PCアプリの起動し直しが要る。

## 2026-12-25 昼 Claude（Opus 5.6、このPC）：共有カレンダーの4件を main へ取り込み、コミットのアドレスを公開用に替えた

- 依頼：利用者「取り込んで送って」「公開用アドレスで送って」。公開・APK・Googleスクリプト・PR・force push はしていない。成績の表は開いていない。
- 取り込み：正本の `cloud/20261224-share-calendar-no-net`（`fb050ca`、`100b57d` の上の4件）を、手元の main（SAOの自動取り込みの1件）へ merge。コードのぶつかりは無し。この記録は両方の節を残した。
- **コミットのアドレス**：11:21 に別のセッションが送ろうとして、GitHub の「メール非公開」の保護で断られた（そのセッションの連絡）。利用者の決定で、未送信の2件だけを GitHub の公開用アドレス（noreply）で作り直した。`fb1fc1f`→`c511970`、`52556f3`→`932ee9c`。中身・日時・コミット文は同じ。送信済みの履歴は変えていない。
- **このリポジトリの `user.email` は公開用アドレスにした（`git config --local`。同じリポジトリの作業ツリー全部に効く）。新しく複製した環境では、コミットの前に同じ設定をする。**
- 全体ゲートで1件落ちた：`test_share_viewer_back_browser.mjs`。Windows のクリップボードは改行を CRLF で返すが、試験は LF だけを正しいとしていた（この試験は Linux でしか流していなかった）。アプリは LF で書いていて、文の中身も正しい。試験の読み戻しで CRLF を LF にそろえた。確かめる中身は減らしていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 全体ゲート（`52556f3`＝`932ee9c` と同じ中身。11:21〜11:44、`CHECK_JS_JOBS=2`、`TZ=JST-9`） | 1件失敗（上の試験） | ほかは合格：PC 1,828件・UTCのイベント・Flutter 1,019件・組み立て・残りのJS。静的解析は参考の34件のみ。記録 `C:\w\gate-share1225.log`・`C:\w\cbw-share1225` |
| 落ちた1件の直し | 済 | AGENTS.md の例外（落ちた項目だけの流し直し）で、共有カレンダーの試験 `test_share_*.mjs` 19本を、ゲートで組み立てた形に対して流し直し、全部合格。変えたのはこの試験の2行だけ。記録 `C:\w\share1225-rerun` |
| `dart format` | 参考 | `win_rate_test.dart` の足された試験に改行位置だけの違い。動きに関係しないので触っていない |
| `%TEMP%` の片付け（12/23 の10） | 済 | 12/25 11:20 に、3種類の写しのフォルダは0個。12/23 12:27 の分も消えていた |
| CI（`1604e03`、`database-ci`） | 成功 | full・pc ubuntu・pc windows の3つ。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51711844210 |
| 使い終わったブランチ | 正本の `cloud/20261224-share-calendar-no-net` は削除済み | 先頭 `fb050ca` が送った main に含まれることを確かめてから。同じ中身の `database-ci` の `claude/lucid-thompson-yt0u7m` は、クラウドのセッションが使っているかもしれないので残した |

## 2026-12-25 昼 Claude：SAOの自動取り込み、実サイトでの結果（上の「2026-12-25 朝」の続き、コミットは `c511970`）

- 依頼：利用者「全店分のSAO足りなかった分とれてる？」。`sao.sqlite3`・`database.sqlite3` を読み取り専用で数えた（11:30）。サイトには接続していない。
- 結果：新しいコードで開いた窓（PCアプリの起動は 11:23）で、スロットの完了（印 `data/capture-complete/`：幸町 11:26:07、名掛丁 11:28:05）に続けて自動で取れた。

| 店 | 12/23 | 12/24 | 取得時刻 |
|---|---|---|---|
| 幸町 | 3台（306〜308） | 3台 | 11:26〜11:27 |
| 名掛丁 | 6台（274〜279） | 6台 | 11:28〜11:29 |
| P-STATION | 4台 | 4台 | 前から取れていた（12/24 1:22、12/25 1:11） |

- 今回の18台はすべてグラフと差玉あり、空の項目は無し。12/21・12/22 は3店とも前からそろっている。名掛丁は、前に開けたURLの日付だけを替える方法で開けた。
- 12/24 のスロットの不足は埋まった：幸町 532台・名掛丁 256台で、12/23 と同じ台数。朝の時点で止まっていた理由は調べていない。
- CI（`1604e03`＝`c511970` を含む、`database-ci`）：成功。full（約17分）・pc ubuntu（約2分）・pc windows（約8分）。https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51711844210
- 未確認：一括の窓での実サイトの動き（模擬サイトでは済）、失敗したときの実サイトでの動き、毎晩の通常の流れ（次の夜に `sao.sqlite3` を見る）。

## 2026-12-25 昼 Claude（Opus 5.6、このPC）：閲覧ページを公開した（差枚の無い日の「勝率0%」を出さない）

- 依頼：利用者「CIが成功したら閲覧ページを公開して」。CI（`1604e03`）の成功を見てから 12:04 に公開した。`1604e03` から後の変更は .md だけ。
- 変わる表示：差枚もグラフも1台も無い日は、勝ち負けを数えない（クラウドの「2026-12-24 夜」の1）。ほかの表示は変えていない。`viewer_parts.mjs` は共有カレンダー用の関数が増えただけで、閲覧ページは使っていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 公開 | 済 | `database-viewer` [`002924c`](https://github.com/keyanbaitian6-cell/database-viewer/commit/002924c)（source `972d1fc`）。前の版 `c1091d7` との差は `main.dart.js`・`viewer_parts.mjs` の2つ。Pages [51714125162](https://github.com/keyanbaitian6-cell/database-viewer/actions/runs/51714125162) 成功 |
| 試験した物と同じか | 済 | 今のコードから組み立て直し、全体ゲートの `C:\w\cbw-share1225\viewer` と `diff -rq` で一致 |
| 記録の混入 | なし | `stage_viewer.py`（記録の文字列90種） |
| 配信の中身 | 済 | 公開URLの57ファイルが公開コミットと一致 |
| 表示が変わったか | 済（PCの Chromium、架空データ） | 差枚もグラフも無い日（大当たり0回の台が2台）で、前の版はマスに「勝率0%」、日の画面に「2台中0台プラス（勝率0%）」。今の版は、組み立てた形でも公開URLでも出ない。差枚のある日の「+1,600」は前と同じ。画面写真 `C:\w\viewer1225` |
| 公開URLで開くか | 済（同上、記録なしの最初の画面） | メルヘン版・P’s CUBE版とも、ページのエラー0・読み込みの失敗0 |
| 利用者のiPhone・実データ | 未確認 | |

- 端末に控えたカレンダーの差枚表は、本体の目印が同じ間は使い続ける（`calendar_day_net.dart`）。前から端末にある「差枚の無い日」は、次にデータを読み込むまで前の「勝率0%」が残ることがある。
- 公開先の複製でも、コミットの前に `user.email` を公開用アドレスにした（GitHub の「メール非公開」の保護で断られないため）。次に公開先を複製するときも同じ。
- 元に戻す手順：公開先で `git revert 002924c`。

## 2026-12-25 12:36 Claude（Opus 5.6、このPC）：PCアプリを開いた（版 `04c6603`）

- 依頼：利用者「おねがい」（「PCアプリを開き直してよいですか？」への返事）。
- 開く前は、アプリも取り込み窓も動いていなかった（11:55:40 に通常の方法で閉じられていた）。12:36:43 に `database/start.cmd` をエクスプローラー経由で起動した（AIのアプリの終了や更新に巻き込まれないようにするため）。取り込み窓は開いていない。対象サイトには接続していない。
- **訂正**：前の節までの「PCアプリは開き直すまで直しが効かない」は誤り。11:23:46 に開かれた時点で版 `52556f3` で、PCのコードは今と同じだったので、そのときから効いていた（`data/daily-learning/run.log`）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 起動 | 済 | 窓「database」が応答。`run.log` 12:36:45「PCアプリを起動しました（版 04c6603）」。`errors.log` は 491行のまま増えていない（12:38 まで） |
| `day_summaries`（12/23 の2） | 済 | 同期フォルダの `database-viewer.json`（12/25 11:28 の書き出し）に 388日分（2025-09-15〜2026-10-15） |
| `%TEMP%` の片付け（12/23 の10） | 済 | 1日より古い写しは0個。12/25 11:23:38 に途中で終わった写し（171MB）が1つある。1日を過ぎたあとの起動で片付く |
| 差枚の無い日の「勝率0%」 | 済（出る日は無い） | 本体DBを読み取り専用で確認。メルヘン系3店の 8/1〜12/25・268店日のうち、差枚もグラフも無い日は2日（長町南 9/8・9/9）で、大当たり0回の台も無い。**直す前の数え方でも0%になる日は無かった。** 12/26 以降に差枚が消えた日への備え |
| 画面の見た目 | 未確認 | 窓が出て応答することまで。中は見ていない |

- **気づいたこと（直していない）**：アプリの帯「PCアプリのコードが新しくなりました」は、main の版が変わると、文書（.md）だけのコミットでも1分以内に出る（`app.py` `source_version`・`version_update_notice`）。12/20 からのコミット72件のうち34件が文書だけ。この記録のコミットでも出るが、開き直しは要らない。

## 2026-12-25 昼 Claude（Opus 5.6、このPC）：「当日の候補台がカレンダーから消えた？」を調べた（コードの変更なし、基準 `376c971`）

- 依頼：利用者「いえ、そのままでいいよ　あと当日の候補台がカレンダーから消えた？」。
- 前半は、すぐ上の節の帯「PCアプリのコードが新しくなりました」の件。**文書だけのコミットでも出る今の動きを、直さずそのままにすると利用者が決めた。**
- 後半の結論：**候補は消えていない。共有カレンダーで「日次学習・採用中の候補」のボタンが、画面の上のほうから、いちばん下の「月間の集計」の欄へ移っていた。** 12/25 朝の並び替え（`fb050ca`、11:09 に `bc8412b` で公開）による。利用者がどの画面を見て言ったかは、まだ聞いていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 共有カレンダー：ボタンの位置 | 下へ移っていた | 前の版 `7f0ec6f` と今の版 `bc8412b` を、同じ実データの写し・幅393pxの Chromium で開いて測った。上から185px → 幸町3,408px・長町南4,946px・P-STATION 3,590px・名掛丁1,737px。押すと 12/25 の候補が開く |
| 共有カレンダー：イベント別の注目候補「今日 12/25」 | 出ている | カレンダーのすぐ下。幸町は 2,005px → 928px で、前より上。長町南・P-STATION も出る。名掛丁は前の版でも出ない（今日・明日の候補が無い） |
| 閲覧ページ：イベントカレンダーの下の候補カード | 変わっていない | 公開の前（`c1091d7`）と後（`002924c`）を同じデータで開いた。幸町のカードの部分は画像が1点も違わない |
| PCアプリのイベントカレンダー | もともと候補を出さない | 候補は結果の欄の「日次学習・採用中の候補」ボタンから開く（`app.py`） |
| 候補のデータ | そろっている | `event-candidates.json` に 12/25・12/26 の各3店、`daily-learning.json` に 12/25 の4店 |
| 利用者の端末 | 未確認 | |

- 幸町・ベガス名掛丁の 12/25 の日次学習の候補が保存されたのは 11:20:41（1:21 は「取り込み中のため待機」、次の記録は 11:20 のアプリの起動）。それより前に開いた画面には、この2店の 12/25 の候補が無かった。
- 明日（12/26）の幸町のカードに台番が無いのは決まりどおり（イベントの無い土日は、学習の欄を出さない。`event_learning.is_strong_event_day`）。
- **直し方の案（共有カレンダーだけ。このあと利用者が案Aを選んだ。次の節）**：見本は `../outputs/share-candidate-button-20261225/候補ボタンの場所.png`（このPC）。
  - 案A（おすすめ）：店のボタンのすぐ下（上から269px）。開いてすぐ見える。カレンダーは48px下がる（439px → 487px）。
  - 案B：カレンダーのすぐ下、「今日」の候補カードの上（幸町で926px）。カレンダーの位置は変わらない。
  - そのまま。
- 直すときは、`share_viewer/app.mjs` の `data-daily-learning` のボタンの行を移し、並び順の試験（`test_share_viewer_insights_browser.mjs` の `order`。今はボタンが店舗比較の下にあることを確かめている）と、`EVENT_CALENDAR.md`「カレンダーを上へ」の並びも直す。
- 測るときの注意：写しを軽くするためにグラフの線（`graph_measurement.curve`）を外すと、推定差枚が大きくずれる（幸町の12月が +4,527,933枚になった）。線を残すと、PCの計算（+207,432枚）と一致した。

## 2026-12-25 昼 Claude（Opus 5.6、このPC）：共有カレンダーの候補のボタンを、店のボタンのすぐ下へ戻した（基準 `21bcac1`）

- 依頼：利用者「ボタンを店のボタンのすぐ下に移して公開して」（すぐ上の節の案A）。対象は共有カレンダーだけ。閲覧ページ・PC・Android は変えていない。
- 変更：`share_viewer/app.mjs` の「日次学習・採用中の候補」のボタンの行を、いちばん下の「月間の集計」の欄から、店のボタンのすぐ下へ移した。並びは、店のボタン → 候補のボタン → 月間の2つの数字 → カレンダー。ボタンの見た目・押したときの動き・ほかの並びは同じ。
- 公開中だった版（`bc8412b`）との違いは、版の文字を除くと `app.mjs` の5行だけ（ボタンの移動と、理由のコメント）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 開いてすぐボタンが見える | 済（PCの Chromium、12月の実データの写し） | ボタンの上端は 320px幅で282px・393px幅で269px・1280px幅で287px（前は393px幅の幸町で3,408px）。4店とも同じ位置で1つだけ、横のはみ出し0、ページのエラー0 |
| 押すと今日の候補が開く | 済（同上） | 4店とも、選んでいる店の「12月25日（金）」が開いた |
| 再発を捕まえる試験 | 済 | `test_share_viewer_insights_browser.mjs` の並び順を直し、「候補のボタンは1つだけ」「開いてすぐの画面に入る」を足した（320・393px）。前の版の組み立てでは落ち、直した版では通る |
| JSの試験 | 済 | `test_*.mjs` 122本すべて合格（画面試験を含む）。最初は1本（`test_review_extraction`）が落ちた。画面の直しとは関係なく、ゲートの準備（`dev_env.sh`）を読み込まずに流したため、`python` が Windows の空の案内プログラムを指していた。準備をして流すと19件 OK。ほかの120本は、通った数が前の全体ゲートと同じ |
| Pythonの試験 | 済 | `share_viewer` を読む5本、26件 OK |
| 全体ゲート | 手元では流していない（決まりの例外「全体ゲートのあとの小さな修正」）。CIで合格 | 直前の全体ゲートは 12/25 11:21〜11:44（落ちた1本は直して合格）。そのあと変わったコードは、試験1本と今回のボタンの移動だけ。**CIの full では、同じ `649d20b` の全体ゲートが ALL PASSED**（130項目 OK。PC・Flutter の全試験と、JSの122本を含む） |
| main への送信 | 済 | `649d20b` を `push_ci.py` で `database-ci` へ1回で送った（12/25 13:01）。CI [51721252793](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51721252793) は成功（full・pc ubuntu・pc windows の3つとも） |
| 共有カレンダーの公開 | 済（12/25 13:02） | `database-share` [`aae11f6`](https://github.com/keyanbaitian6-cell/database-share/commit/aae11f6)（source `649d20b`、版 `22bcc6fc8d19`）。Pages [51721303925](https://github.com/keyanbaitian6-cell/database-share/actions/runs/51721303925) 成功。公開URLの23ファイルが公開したコミットと一致。前の公開版と中身が違うのは `app.mjs` だけ |
| 公開URLでの表示 | 済（PCの Chromium、Google へはつながず手元の写し） | 320・393・1280px幅、4店とも、上の表と同じ位置に出て、押すと今日の候補が開く。ページのエラー0 |
| 利用者のiPhone | 済（利用者の報告） | 12/25 13:31「実機での確認もおわりね」。AIは画面を見ていない |

- 元に戻すとき：公開先で `git revert aae11f6`。
- 公開先の複製（`../outputs/publish-20261225/public-share`）も、コミットの前に `user.email` を公開用アドレスにした。
- JSの試験をゲートの外で流すときは、先に `source database_android/tool/dev_env.sh` を読み込む（`python` の場所が決まる）。
- 手元（Windows）の組み立ては改行が CRLF、公開先のコミットは LF なので、`diff -rq` では12ファイルが違うと出る。比べるときは改行をそろえる（今回は、そろえると全ファイル一致）。

## 2026-12-26 1:45 Claude（Opus 5.6、このPC）：ベガス名掛丁の 12/25 のグラフがサイトに出ない（コードの変更なし、未解決）

- 利用者が 1:17 から 12/25 分を取り込み。名掛丁だけ、表を保存したあと最初の台のグラフで止まった（「グラフを検出できません」）。1:19 の3窓も、利用者が 1:43 に開き直した「上」「下」の2窓も同じ。
- 利用者の報告：人間認証の画面ではなく、**「グラフの場所が空になってる」**。AIは画面を見ていない。
- 保存済みDB（1:45）：グラフあり／台数は、名掛丁 0/33（12/24 は 229/256）、長町南 242/356、幸町 468/532。長町南・幸町のグラフ無しは、すべて大当たり0回の台で前日と同じ。グラフが出ないのは名掛丁だけ。
- 原因は不明（一時的な不具合か、名掛丁がグラフの表示をやめたか）。前の日付（12/24）のグラフが今も出るかは未確認。
- 次：朝に名掛丁の窓を1つだけ開いて確かめる。まだ空なら、グラフの出ない店を表だけで進める直しを利用者に相談する（12/17 の約束「差枚・グラフが消えたかの確認」と同じ話。12/28 の予約を待たない）。それまで名掛丁の 12/25 は表も33台だけで、12/26 の日次学習の候補は出ない。
- 同じ夜、台データオンラインの窓が3つ開いていたので、利用者の依頼で2つ閉じた（1:22:55、決まりは1つ）。429・403 は無く、P-STATION は 1:29 に完了。
- 12/25 昼に途中の値で入った幸町の14台は、すべて閉店後に取り直された。

### 2026-12-26 1:52 追記（Claude）：名掛丁はスランプグラフと差玉の表示が、過去の日も含めて無くなっている

- 依頼：利用者「認証は終わってるから色々操作してみて」。名掛丁「下」の窓を AI が操作して直接確認した（自動取り込みは OFF にした。新しく開いたページは2つ：449番台の 12/23、448番台の 12/23。「グラフ表示」は1回押したが変化なし）。
- 台のページにあるのは、当り履歴（棒）・過去データ履歴・週間当りグラフだけ。**スランプグラフの欄（`svg.today`）が無く、「差玉」の数字も空**。BB・RB・回転数・最大持玉・当り履歴は出ている。
- **決め手：448番台 L攻殻機動隊の 12/23 は、保存済みDBにグラフがある（362G・RB1）のに、いま同じ日を開くと欄ごと無い。** 12/25 分だけの遅れではなく、名掛丁の表示が変わった。サイトの日付欄で選べるのは 12/25〜12/23 の3日だった。店が意図してやめたのか、一時的なのか、元に戻るかは不明（告知は確認していない）。
- 上の節の「グラフの出ない店を表だけで進める直し」は、**取り込み窓に「表だけ取り込む（グラフを省略）」が既にあり、直さなくても表は取れる**。サイトの日付欄が3日分なので、表は早めに取る。まだ始めていない（利用者の返事待ち）。
- 未決：グラフの無い店の差枚・翌日候補・日次学習・閲覧ページの扱い。長町南・幸町は 12/25 分まで出ている。

### 2026-12-26 6:43 追記（Claude）：名掛丁の 12/25 を表だけで取り込み済み（上の「まだ始めていない」はこれで済み）

- 依頼：利用者「いま表だけ取り込んで」「閉じて三箇所くらいでとりこんで」「画面を操作して進めて」。AI が取り込み窓を操作した。
- 結果（保存済みDBで確認、6:42）：**256台、台番・機種は 12/24 と一致、グラフは0台**（朝もサイトに出ていない）。0回転6台、大当たり0回26台。前日と全く同じ数値の台は無し。
- 経過：1:51 に「下」1窓で開始→62台・1:56 で「ON・ページ切り替え待ち」のまま停止。6:32 に一括ボタンで「上」「10機種目から」を足し、両方を「表だけ」に切り替えて 6:40 に256台。「下」は OFF→ON でも同じ表示で進まず、残りは2窓で取れたので閉じた。**「下」が一覧で止まった原因は未確認。**
- 12/26 の事前予測は4店とも固定保存済み（名掛丁 6:42:16。`run.log` で確認、中身は開いていない）。**名掛丁の分は、12/25 の差枚・グラフが無いまま作られている**（大当たり0回の26台以外は前日の符号が不明）。
- 「一括取り込み」で開く窓は毎回グラフありで始まる。名掛丁のグラフが戻るまでは、窓ごとに OFF→「表だけ取り込む」→向きのボタン、の切り替えが要る。
- 未決：名掛丁のグラフ無しが続くときの扱い（取り込みの初期設定、差枚・候補・閲覧ページの見せ方）。

## 2026-12-26 朝 Claude（Opus 5.6、このPC）：グラフが消えた店は自動で「表だけ」に切り替える（基準 `051eef0`）

- 依頼：利用者「お願い」（「今夜の取り込みまでに、この自動の切り替えを作りますか？」への返事）。途中で「また幸町の25日のsao抜けてる？」。
- 対象は PC のメルヘン取り込み窓だけ（`database/browser_import.py`・`auto_capture.py`）。Android・閲覧ページ・共有カレンダー・Googleスクリプトは変えていない。APKは未更新（利用者の指示待ち）。
- 動き：台の番号と数値（総回転数・最大持玉・当り履歴のどれか）が出ているのに、グラフの欄（`svg.today`）だけが無いページで20秒待つ。それでも無ければその台を飛ばし、次の台で確かめる。
  - その店・その日のグラフが1台も保存されていなければ、**2台**続いたところで、その窓を「表だけ取り込む」に切り替える（`GRAPHLESS_LIMIT`）。
  - すでにグラフのある日は**10台**続いたとき（`GRAPHLESS_LIMIT_WITH_GRAPHS`）。台の都合で1台だけ無いときに、店全体を表だけにしないため。グラフを1台でも読めたら数え直す。
  - 切り替えは `errors.log`（`meruhen.graphless`）と完了の知らせに残す。次に開く窓はグラフありで始まる（グラフが戻れば今までどおり取る）。
  - 数値の無いページ（読み込み途中・エラー・確認画面）・別の日・表に無い台・SAOの続きの取り込みでは切り替えず、今までどおり待つ。
- アクセスの増え方：グラフの無い店で、1窓あたり台のページ2つ（今までは1つで止まっていた）。
- 表だけに切り替わった窓は、今までの「表だけ」と同じく、終わったあとSAOを続けて取らない（名掛丁のSAOは、グラフが無い間は取れない）。
- 注意：名掛丁の実際のページでの見分けは未確認（12/26 に画面で見た項目の名前から条件を決めた。ページの文字そのものは残っていない）。条件に合わなければ、今までどおり待つだけ。今夜の取り込みで確かめる。

### 幸町の12/25のSAOが抜けている件

- `sao.sqlite3` に幸町の 12/25 は0件（12/21〜12/24 は3台ずつ）。名掛丁も 12/25 は0件（グラフが無く表だけで取ったため）。P-STATION は4台あり。
- 分かったこと：幸町のスロットは単独の窓で取り、12/26 1:42:35 に全機種の照合まで済んだ。同じころ窓が4つ閉じ、2つが 1:43:05 と 1:43:10 まで開いていた。WebView2 の履歴に、12/26 はSAOのページを開いた跡が無い。`errors.log` に `sao.follow` は無く、休みの印のファイルも無い。
- 原因は**特定できていない**。残った窓の1つがSAOの受け持ちで、ページが開く前に閉じられた可能性があるが、単独の窓は「SAOを始めたか」を記録していないので確かめられない。
- 直し：窓の記録（`meruhen-browser.log`）に `sao_follow`（start・not_started・url_refused・end・closed_midway）を残す。次に抜けたら、まずここを見る。
- 12/25 の分は、サイトに残っている間（約1週間）、次に幸町のスロットが最後まで終わったときに自動で取り直す対象（このPCの写しのデータで、次に開くのが 12/25 の台一覧になることを確認）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 2台続いたら表だけ・1台では変えない・同じ台は数えない・SAO等は待つ | 済 | 新しい `tests/test_meruhen_graphless.py` 7件 |
| ページの見分け・20秒待ち・あとからグラフが出たら取る | 済（模擬ページ） | 新しい `tool/test_meruhen_graph_missing_browser.mjs` |
| PC全試験 | 済 | 1,835件 OK。そのあと足したのはSAOの記録だけで、関係する `test_meruhen*`・`test_auto_capture`・`test_capture_wait` 計273件を流し直して OK |
| 取り込みカードなど関係するJSの試験 | 済 | 12本（`test_review_extraction.mjs` は `python` の場所を通して流し直し、19件 OK） |
| スロット完了→SAO→閉じる | 済（模擬サイト、実 WebView2） | `smoke_meruhen_sao_follow.py` OK |
| 全体ゲート・Flutter | 未実施 | Dart・公開物の変更なし、ビルドなし |
| 実サイト（名掛丁）での切り替え・幸町SAOの取り直し | 未確認 | 今夜の取り込みのあとに見る |

## 2026-12-26 朝 Claude（Opus 5.6、このPC）：SAOの抜けを、PCアプリが見張って取り直す（基準 `2901c59`）

- 依頼：利用者「不具合再発しない仕組みにしてからね」（幸町の12/25のSAOを取り直す前に）。PC だけの変更。サイトには接続していない。
- 調べたこと：単独の窓を4〜5枚同時に動かす模擬サイトの試験（実 WebView2）を作り、8回以上流した。毎回「1つがSAOを受け持ち、ほかはすぐ閉じる」になり、昨夜の記録（1:42:32〜35 に4つ閉じ、残った窓は 1:43:05・1:43:10 に閉じた）と形が合う。受け持ちが自分で止まる回は出なかった。**昨夜の窓が止まっていたのか、人が閉じたのかは、記録が無く今も断定できない。**
- 確かめた弱点：
  1. 受け持ちの1つが途中で消えると、ほかの窓はもう閉じているので、次の晩まで誰も取らない（模擬サイトで再現）。
  2. 窓を閉じても、書き出しが終わって処理が消えるまで受け持ちの鍵を持ったまま。その間に終わった窓は「誰かが取っている」と見て閉じる。
  3. 単独の窓は、移動と重なって失敗した操作の返事をいつまでも待つ作りで、止まったまま残り得た（一括の窓だけ前に直してあった）。
- 直し：
  - **見張り `database/sao_watch.py`**：PCアプリが1分ごとに保存済みのデータだけを見る。スロットのグラフを取った日でSAOが抜けていて、受け持ちの窓が無いことを2回続けて（約1分）見たら、SAOだけの窓（`browser_import.py … --store 店 --sao`）を1つ開く。同じ抜けで2回まで・60分空ける。取れない間は、取り込みの画面に赤い文で日付を出したままにする。回数は `data/meruhen-sao-watch.json`。
  - 閉じた窓は、書き出しの前に鍵を手放す。単独の窓も、操作の返事を4秒で打ち切る（一括の窓と同じ部品）。
  - SAOだけの窓は、入口の確認（人間認証など）を10分待ち、済まなければ理由を残して閉じる。認証は人が行う。
- アクセスの増え方：抜けたときだけ、入口1ページと、まだの日の台一覧・台（幸町は1日4ページほど）。抜けが無ければ0。
- 名掛丁の12/25は、グラフが無く表だけの日なので見張りの対象外（開かない）。P-STATION のSAOも対象外（台データオンラインの窓が別に取る）。
- 有効になるのは、PCアプリを起動し直してから。起動し直すと約2分後に、幸町の12/25を取る窓が1つ開く（このPCの実データで、開くのが幸町の12/25だけになることを、窓を開かずに確認）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 受け持ちが消えたあと、見張りが1つ開いて取り直す | 済（模擬サイト、実 WebView2） | 新しい `tests/smoke_meruhen_sao_windows.py --rescue` |
| 何枚も同時に終わっても抜けない | 済（同） | 同（`--rescue` なし） |
| 2回まで・60分空ける・開き直しても数え直さない・動いている間は開かない・確認の画面 | 済 | 新しい `tests/test_sao_watch.py` 10件 |
| 一括の窓の続きのSAO | 済（同） | `smoke_meruhen_sao_follow.py --bulk` |
| PC全試験 | 済 | 1,845件を4つに分けて実行し、落ちたのは `test_browser_cookies` の1件だけ（偽の webview に .NET が無く、全部の窓で使うようになった部品が動かない）。試験の側で部品を替え、関係する264件を流し直して OK |
| 全体ゲート・Flutter | 未実施 | Dart・公開物の変更なし、ビルドなし |
| 実サイトでの取り直し（幸町 12/25） | 未確認 | PCアプリの起動し直しのあと |

### 追記（2026-12-26 9:13）：実サイトで、見張りが幸町の12/25を取り直した

- 利用者が 9:08 にPCアプリを起動し直した。9:10:37 に見張りがSAOだけの窓を1つ開き、9:13:05 に自分で閉じた。`sao.sqlite3` の幸町 12/25 は 306・307・308番台の3台、すべてグラフあり・確定。幸町の抜けは0（AIが保存データと記録で確認）。上の表の「実サイトでの取り直し」は**済**。
- WebView2 の履歴では、9:10:41 に台一覧が `protection_redirect`（サイトの確認画面）へ移り、9:12:46 に台一覧へ戻って続きを取った。約2分の待ちはこの画面。AIは画面を操作しておらず、誰がどう済ませたかは記録に無い（画面そのものも見ていない）。
- 昨夜（1:42〜1:43）の履歴には台一覧も確認画面も無いので、昨夜の抜けはこの確認画面での待ちとは別と見られる。
- 起動し直したことで `2901c59`（グラフが無いときに表だけへ切り替え）も有効になった。名掛丁の実ページでの切り替えは未確認（次の取り込みで見る）。

## 2026-12-26 朝 Claude：名掛丁SAOの差玉グラフを、当り履歴から推定できるかの検討（分析だけ。コード・保存データは変えていない）

- 依頼：利用者「グラフがなくなったが、開いている274番台のスランプグラフをかけるか」。規則は利用者の指定：250発で18回転、確変は現状維持、出玉はそのまま足す、最大持ち玉（MY）と合うかも見る。
- 材料：名掛丁の台ページの「当り履歴」に、当りごとの時刻・スタート・出玉・種別（大当／確変）の表がある（今の取り込みは連チャン数と回転数だけを保存し、時刻・出玉・種別は捨てている）。274番台 12/25 を利用者の取り込み窓の画面から読んだ。
  - 読めたもの：26回分の時刻とスタート全部（合計2,920＋最終125＝総回転3,045と一致）。出玉は2〜8・15〜21番目だけ（ほかは操作パネルの下に隠れ、途中で窓が最小化されたため）。確変の行は、見えた行と 初当り13・最大連チャン12 から 8・11・15〜25番目に決まる。
- 結果：
  - **MY**：底（14番目の当りの直前 21:46）から25番目（22:15）までの出玉の合計は、サイトの「1セット最大出玉」13,480。計算のMYも13,480で、サイトのMY 13,500 と20玉差。確変の後の、次の大当までの回転も減らさない数え方だと 13,760〜13,950 で合わない。
  - ただし、このMYの区間には通常の回転が無いので、**MYの一致は「18回転」の裏付けにはならない**。
  - **18回転**：保存済みのグラフの差玉を、総回転・初当り・確変回数で回帰。名掛丁24台日（12/21〜24）で250玉あたり17.5回転（±2SEで16.8〜18.3）、幸町15台日で18.6回転（17.6〜19.8）。初当り280玉・確変中6回転/回と置いた。18は範囲内。1日あたりの残差は約2,500玉（出玉の実数が分からないことを含む）。
  - 274番台 12/25 の終わりの差玉：約 -23,760（11番目の確変を290と仮定。1,410なら約 -22,640。17.5〜18.6回転で約 -24,900〜-21,300）。MYが動くのは20玉ほどでも、差玉は回転率の仮定で千玉単位で動く。
- 未確認：12/23・12/24 は同じページに履歴の切り替えボタンがあり、保存済みの本物のグラフと直接重ねられるが、まだしていない。確変が終わったあとの、減らない回転の数。
- 計算：スクラッチの `rate.py`（回帰）・`r274.py`（線）。実装するなら、取り込みで 時刻・スタート・出玉・種別 を保存し、グラフが無い日だけ推定の線（「推定」と表示）にする。台のページを開く数は、グラフがあった頃と同じ（名掛丁は1日7ページ）。

## 2026-12-26 朝 Claude：名掛丁SAOの推定グラフ（当り履歴の保存・推定の線と差玉・共有カレンダーの表示）

- 依頼：利用者「名掛丁のsaoについては推定グラフを作る流れでいこう」「今まで取得してたグラフと同じような形状で作って共有カレンダーでもみられるようにしてね。そのため、SAOは履歴も取得するようにお願い」。基準 `069bc4c`。
- 完了の条件：グラフが無い日だけ推定にする／本物のグラフがあれば本物を使う／履歴の回数・回転・出玉がサイトの数字と合わなければ保存しない／開くページ数を増やさない／画面に「推定」と出す／スロット・幸町・P-STATIONのグラフと差玉は変えない。

**照合（12/23・12/24 の名掛丁12台日。本物のグラフと比較、サイトは台のページを13回＋幸町3回開いて読んだ）**

- 履歴の回転数の合計は12台日とも総回転数と一致。幸町9台日は、総回転数が確変中の回転の一部を数えず、28〜176回転少ない（当りの回数・初当り・累計出玉数は全部一致）。
- 1日の終わりの差玉のずれ（RMS）：250玉で **18回転なら約1,420玉、18.7回転なら約820玉**（18.7 が一番小さい。1台日を抜いた確かめで876玉）。最大のずれは約2,300玉（台ごとの実際は16.9〜19.3回転）。最大持ち玉のずれは10〜190玉。
- 利用者の指定は「250発で18回転」。**コードは18.7で計算している**（`sao_history.SPINS_PER_250`。1か所を替えて書き出し直せば過去の日も替わる）。下のとおり利用者が了承。
- 「確変」の当りのあと、次の「大当」までにも減らない回転があるとする案と、台ごとに最大持ち玉から回転率を決める案は、どちらも悪化したので使わない。
- 本物の横軸は 0〜370 が 7:42〜24:12、点は9:00から30分ごと。推定も同じ点で描く。

**変えたもの**

- `database/sao_history.py`（新規）：履歴の読み取りと突き合わせ、推定の線・差玉（幅は16.8〜19.5回転）・最大持ち玉。計算した最大持ち玉がサイトの数字から1,500玉より離れる台は、推定を出さない。
- `database/browser_import.py`・`auto_capture.py`：SAOの台のページで当り履歴の表（一覧表示）も読む。初めは9回分だけなので「続きを見る」を押す（サイトへの通信は起きないことを実ページで確認）。グラフが無いページは20秒待ってから履歴で保存する（名掛丁だけ。`meruhen_sao.HISTORY_STORES`）。手動の取り込みも同じ。
- 表だけで取った夜も、名掛丁は続けてSAOを取る。見張り（`sao_watch.py`）も、表だけの日の名掛丁を対象にする。1日のページ数は台一覧1＋6台で、グラフがあった頃と同じ。
- `database/sao.py`：履歴（`wins`）があれば取り終えたとみなす。本物のグラフを履歴だけの取り込みで消さない。書き出しは `estimate` という別の名前で渡す（公開中の古い共有カレンダーは「グラフなし」のままで、推定を本物として出さない）。
- `share_viewer/sao.mjs`・`index.html`：「推定」の字・注記。**傾向の学習の差玉（へこみ台上げの判定）には推定を使わない**（`SAO_PATTERN_PLAN_20261223.md` の材料を途中で変えないため）。幸町の通常時の回転数は、初当りが10回を超える日も履歴から正確に出るようになった（式は同じ）。
- P-STATION（台データオンライン）は変えていない。

**保存データ**：名掛丁 12/25 の6台を、控えてあったページの写しから保存した（サイトは開いていない）。推定差玉は 274 -22,060／275 +2,990／276 -35,480／277 -26,040／278 -12,860／279 +70,410、最大持ち玉のずれは10〜530玉。12/23〜25 のグラフのある21台日には、履歴だけを足した（ほかの項目は同じことを確認）。

**途中で見つけて直した誤り**：最初の版は、操作カードのボタン「幸町のSAO」の文字に反応し、スロットの台でも1台ごとに20秒待つ作りだった。画面試験が捕まえた。機種名の行だけを見るようにし、試験を足した。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 履歴の読み取り・突き合わせ、線の形、本物を優先、数が合わなければ保存しない | 済 | 新しい `tests/test_sao_history.py` 14件 |
| 実際の窓で、グラフの無い夜（表だけ → SAO → 続きを見る → 推定の書き出し） | 済（模擬サイト、実 WebView2） | `tests/smoke_meruhen_sao_follow.py --no-graph`（新しい） |
| 今までの流れ（グラフのある夜・一括の窓・数字の欠けたページ） | 済（同） | 同 `--bulk`・`--broken`。グラフのあるページは、当り履歴の表が無いと1台20秒待ってから履歴なしで保存する（実際のページには表があり待たない。模擬ページにも表を足した） |
| ページの見分け（スロットは待たない・別の日・幸町・続きが出ない） | 済 | `tool/test_meruhen_graph_missing_browser.mjs` |
| 共有カレンダーの表示（320・393・1280px） | 済 | `test_sao_share.mjs`・`test_share_viewer_browser.mjs`、12/24 の本物と 12/25 の推定を並べて目で確認 |
| 実サイトでの自動取り込み | 未確認 | PCアプリの起動し直しのあと、次の名掛丁の取り込みで見る |
| 全体ゲート | 済（ALL PASSED） | PC 1,860件・Flutter 1,019件・静的解析・閲覧ページと共有ページの組み立て・JS全試験。途中で変えたのは「推定」の字の大きさと注釈（共有ページの組み立てより前）、手で流す模擬試験だけ |

- 回転率：利用者が **18.7回転のまま** と決めた（2026-12-26、18回転との差を見せたうえで選択）。
- 公開：**共有カレンダーを公開した**（2026-12-26 10時台、利用者の了承。`database-share` `b227847`、版 `9c1ce0bc4abe`、元 `d4c95ca`）。全体ゲートで試験した一式と全ファイル同じ。配信された index・sao・sw・app の中身も同じで、普通の Chromium でエラーなく開くことを確認。利用者のリンクで開いた画面での表示は未確認。閲覧ページ・APKは変更なし。
- 同期フォルダの `sao-records.json` に、12/25 の6台の推定が入っていることを確認（10:09）。履歴の控え（`sao-backup.json`）は27台日分。
- PCアプリは起動し直すまで古い動きのまま。次の名掛丁の取り込みで、実ページでの自動の流れを見る。

## 2026-12-26 昼前 Claude：名掛丁SAOの推定グラフの見直し（検討だけ。コード・保存データは変えていない）

- 依頼：利用者「問題ないか検討してね」。対象 `d4c95ca`。CIは成功（run 51874935189）。このあと利用者の指示で、PCアプリと取り込み窓はすべて閉じてある。
- 問題なし：一括の窓×グラフ無しの組み合わせ（模擬サイト、実 WebView2。`smoke_meruhen_sao_follow.py --bulk --no-graph`）は、スロット → SAO全日 → 窓が閉じるまで通った。試験は最後の確認で落ちたが、表だけの夜には付かない照合の印（`checked_cutoff`）まで求めていた試験側の条件。
- **弱い所1（写しのデータで再現）**：履歴の数がサイトの数字と合わない台が1台あると、その台で毎回終わり、後ろの台（と、より新しい日）が取れない。一覧から始め直しても同じ台が最初に来るため。12/25 の274番を1回転だけずらすと、2回やっても取れた台は0。これまでの名掛丁18台日は全部合っている。サイトに履歴が残るのは4日分。
- **弱い所2（実ページの写しで再現）**：履歴の表が取り込む日と別の日を出していると、日付のボタン（`a.change_date`）を押さずに待ち、5分であきらめる。実ページで確かめたのは「1日前」の日を開いたときだけ（その日が選ばれていた）。当日（23:30〜24:00）・2日以上前を開いたときの初めの日付は未確認。
- 変わった点の注意：名掛丁は、利用者が自分で「表だけ取り込む」を選んだ夜も、続けてSAOの台のページ（6台）を開く。
- 未確認：実サイトでの自動の流れ、当りが0回の台のページ（保存済み65台日に例が無い）。
- 直すなら：読めない台は飛ばして残りを先に取り、最後に知らせる／別の日が出ていたら日付のボタンを押す（サイトへの通信は起きないことを確認済み）。→ 下の追記で直した。

### 追記（2026-12-26 10時台）：弱い所2つを直した（利用者「なおして」）

- **読めない台は飛ばす**（`meruhen_sao.Follow.unread`・`next_step(passed=…)`、`browser_import._auto_tick`・`_poll_advance`）：保存できない台・グラフも当り履歴も読めない台は飛ばして、残りの台と次の日を先に取る。終わりの知らせと `errors.log` に、台番号と理由を残す。残りがあるので「取り切れませんでした」とし、見張りの取り直し（2回まで・60分空ける）に任せる。幸町のSAOも同じ動き。
- **続けて3台読めなければ終える**（`UNREAD_LIMIT`）：サイトの作りが変わったときに、全部の台を開き続けないため。読めない夜に開く台のページは、今までの1ページから最大3ページになる。1台だけ読めない夜は、残りの台を普通に取る分だけ。
- **履歴の日付を合わせる**（`GRAPH_EXTRACT_BODY` の `readHits`）：表が別の日を出していたら、取り込む日のボタンを押す。押しても移動しないよう、リンクの動きは止めておく。
- 途中で見つけた弱点も直した：日付 → 続きを見る → 読む、で3回の確かめが要るので、間隔が長いと進んでいる途中で「読めない」と決めていた。押した直後は決めない（同じページで4回まで、`auto_capture.hitsMoving`）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 1台読めなくても、残りの台・次の日を取り、最後に知らせる | 済（模擬サイト、実 WebView2） | `smoke_meruhen_sao_follow.py --no-graph --one-bad --bulk`（新しい）、`test_meruhen_sao.py` に3件 |
| 続けて3台で終える | 済（同） | 同 `--broken`、`test_many_unreadable_racks_end_early` |
| 別の日が出ていても正しい日を読む・移動しない・途中で決めない | 済 | `test_meruhen_graph_missing_browser.mjs` に2つ、模擬サイト（初めに別の日を出す）、12/25 の実ページの写しで押すボタンを確認 |
| 実サイトでの動き | 未確認 | 次の名掛丁の取り込みで見る |
| PC全試験 | 済 | 1,863件。4つに分けて流し、最初は19ファイルが分け方の誤り（`tests` をパスに入れていない・`PYTHONUTF8=1` が無い）で動かず、直してその分を流し直して合格。分けて流すときは `PYTHONUTF8=1 PYTHONPATH=tests` と、`PATH` に `.venv/Scripts` を付ける |
| 取り込みカードを使うJS試験 | 済 | 13本（`test_review_extraction.mjs` など） |
| 全体ゲート・Flutter | 未実施 | Dart・公開物の変更なし、ビルド・公開なし |

- 閲覧ページ・共有カレンダーの公開は不要（表示は変えていない）。PCアプリは利用者の指示で閉じたままなので、次に開いたときから新しい版で動く。

## 2026-12-26 昼前 Claude：推定グラフの精度と、履歴の読み取りの確かめ直し（分析だけ。サイトは開いていない）

- 依頼：利用者「グラフの精度、履歴を全て問題なく開けるかも検討してる？」。材料は `sao.sqlite3` の、本物のグラフと当り履歴の両方がある21台日（名掛丁12・幸町9）。式は公開中のまま（18.7回転）。
- **名掛丁12台日**（12/23・24。18.7回転はこの12台日で決めたので、同じデータでの確かめ）：差玉のずれは真ん中の値で400玉、RMS 818玉、最大2,270玉（12/23 の275番。この台だけ実際が16.9回転）。その1台を抜いて率を決めても最大2,415玉。12台とも本物が推定の幅に入り、プラス・マイナスも一致。6台の日合計のずれは +770玉・-720玉。線の形の相関は0.970〜0.999。
- **幸町9台日**（12/23〜25。率を決めるのに使っていないデータ）：ずれは真ん中の値で730玉、RMS 1,310玉、最大2,780玉。平均で-933玉と低めに出る（幸町に一番合うのは19.2回転）。幅に入ったのは9台中8台、プラス・マイナスは9台とも一致。線の形の相関は0.961〜0.998。幸町は本物のグラフが出ているので、画面では推定を使っていない。
- 分かること：**回る率は店・台・日で変わる**。名掛丁の釘が変わると、推定は同じ向きにずれ続ける。グラフが無い間は、それを確かめる方法が無い（最大持ち玉は通常時の減りが少ない区間なので、率のずれを見つけにくい）。
- 履歴：27台日・1,113回の当りを全部読めた（1台8〜118回）。回数・初当り回数・累計出玉数は全部サイトの数字と一致し、名掛丁18台日は総回転数も一致。ただし読んだのは調べる用のプログラムで、開いたのはどれも前日のページ（12/23・24 は日付のボタンで切り替え）。
- 未確認：取り込み窓での実サイトの読み取り、当日・2日以上前のページを直接開いたとき、当り0回の台、119回以上の台。

## 2026-12-26 昼 Claude：推定グラフの精度を上げる方法の調査（分析だけ。コードは変えていない）

- 依頼：利用者「もっと精度上げる方法ないかdeepsearch」。Webの検索と、保存済みの21台日（名掛丁12・幸町9、本物のグラフと履歴の両方あり）での試算。取り込み先のサイトは開いていない。
- **前の節の訂正**：名掛丁の本物のグラフは 23:31 で止まり、そのあとは最後の値のまま（12台日とも、23:31 と右端が同じ値）。12/23 の275番は 23:31・23:35・23:39 に当り（計1,960玉）があり、グラフに入っていない。その分を足すと、ずれは 2,270玉 → 約390玉。「実際が16.9回転」も誤り。今の式の名掛丁12台日は RMS 502玉・最大1,190玉。
- **機種の仕様**（chonborista・1geki・p-world・pachinko-spec.info）：払い出し300・450・1500に対して実獲得は約280・420・1400で、サイトの「出玉」は打ち込みを引いた値。確変は電サポ2回＋残保留1個で、連が終わるたびに3回転は玉が減らない（次の「スタート」に含まれる）。250玉で約18回が目安。
- **試した案**（ずれは差玉のRMS。18.7回転は固定）：

| 案 | 名掛丁12 | 幸町9（率を決めるのに使っていない） | 21台 |
|---|---|---|---|
| 今の式 | 502 | 1,310 | 938 |
| A 確変が終わったあとの3回転を減らさない | 467 | 1,142 | 827 |
| B 最大持ち玉から、谷〜山の打ち込み玉を逆算して合わせる | 463 | 769 | 613 |
| A+B＋その区間の回転率で残りの率も少し直す（事前の幅0.5回転） | 427 | 579 | 498 |

- 読み方：21台のうち良くなった14・悪くなった6（20玉より大きい変化だけ数えた）。符号を入れ替える検定で片側0.008だが、6通り試した中の1つで、効果の多くは幸町12/24の307・308番の2台。**名掛丁だけなら良7・悪5で、はっきりした改善とは言えない**。事前の幅を0.3・0.8にしても21台のRMSは528・482で、結論は変わらない。
- **もう減らせない分**：玉がヘソに入るかの偶然だけで、1日2,000回転なら差玉は約580玉ぶれる計算（1玉ごとに独立で入ると置いた。5玉に1玉を回転体へ送る作りなので、実際はもう少し小さい見込み）。名掛丁の今のずれはこの大きさまで来ている。台ごと・日ごとに率を変える案は、この12台日では要らない。
- **幅**：今は平均5,034玉（16.8〜19.5回転）。偶然のぶれと率のぶれから出す±2σなら平均3,625玉で、21台とも入った（狭めすぎてはいない。ずれ÷σのRMSは0.48）。
- **回る率の見張り**：グラフが無くても、最大持ち玉の区間から率が分かる（12/25の名掛丁6台で 19.05±0.4、12/23 19.0±0.6、12/24 18.6±0.4）。前の節の「確かめる方法が無い」は訂正。数日分をまとめれば釘の変化に気づける。
- 効かなかった案：線の途中の時間の置き方（まとめて回した・すぐ回した・半々）は今の均等より悪い。1分5回転・出玉の時間差2.5分で RMS 1,253→1,170 と少しだけ良い。確変当り1回ごとの減りは、名掛丁と幸町で向きが逆で採れない。
- **規制（2026-12-11 広告宣伝ガイドライン第4版。業界紙と解説の記事で確認、原文は未読）**：差玉数・スランプグラフの店外表示は、ホールは12/26から、データ公開事業者は2027-02-01から禁止。解説記事（ちょんぼりすた）では**最大差玉（MY）も禁止**の一覧にあり、大当り回数・総回転数・当選ゲーム数の履歴は一覧に無い。当りごとの出玉の扱いは不明。今の `estimate` は最大持ち玉が無いと推定を出さないので、MYが消えると新しい日の推定は全部止まる。個人が計算した推定値の扱いは、読んだ4記事に記載なし。
- 直すときの案（利用者に確認中）：①A+B＋率の直しと新しい幅を `sao_history.estimate` に入れる ②最大持ち玉が無い日は、履歴の合計が合っていれば今の式で幅を広く出す ③表示の値が変わるので、共有カレンダーの公開し直しが要る（公開は別に許可を取る）。

### 追記（2026-12-26 午後）：推定の式を v2 にした（利用者「A」）

- `sao_history.estimate`（`METHOD = 'sao-history-v2'`）：①確変が終わったあとの3回転を減らさない（`SURE_SPINS`）②最大持ち玉の区間（谷〜山）を、出玉の合計−最大持ち玉の玉数に合わせ、その回り方で残りの率も少し直す（`SPINS_SPREAD` 0.5、区間の通常回転が50を超えるとき）③幅は偶然のぶれ＋率のぶれの±2σ ④最大持ち玉が無い日は、合わせずに幅を広くして出す。18.7回転と、最大持ち玉と大きく違う台を出さない確かめは今までどおり。
- 最大持ち玉が無いページでも、取り込み・保存・書き出し・共有カレンダーの表示は動く（式以外は元から動く作りだった。試験を足した）。
- 共有カレンダーの「推定」の説明文を新しい式と数字に直した（`share_viewer/sao.mjs` の `GUESS_NOTE`）。
- **未実施**：共有カレンダーの公開と、保存済みデータの書き出し直し（`sao-records.json`）。利用者の許可待ち。書き出しは次にSAOを保存したときにも新しい式になる。値が変わるのは名掛丁12/25の6台の `estimate` だけ（65台日を今の書き出しと比べた）。
- **残る課題**：幸町は今も本物のグラフが必須（`HISTORY_STORES` は名掛丁だけ）。2027-02 にグラフが消えると、幸町のSAOは取り終わらなくなる。履歴の保存と18.7回転の確かめは済んでいるので、店を足せば推定に替えられる。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 本物とのずれが減る | 済 | 21台日で RMS 938→500玉（名掛丁12：502→428、幸町9：1,310→581）、21台とも幅の中 |
| 線の最大持ち玉がサイトと一致 | 済 | 履歴のある27台日すべて差0 |
| 最大持ち玉が無くても出る | 済（試験・計算） | `test_sao_history.py`（18件）、`test_sao_share.mjs`、`test_meruhen_graph_missing_browser.mjs`。21台日を最大持ち玉なしで計算すると RMS 829玉、幅の中21台 |
| 全体ゲート | 済 | `check_before_build.sh` ALL PASSED（131項目、PC 1,867件・Flutter 1,019件） |
| 取り込み窓の通し | 済（模擬サイト） | `smoke_meruhen_sao_follow.py --no-graph` |
| 実サイト | 未確認 | 次の名掛丁の取り込みで見る |

### 追記（2026-12-26 午後）：推定 v2 の書き直しと公開（利用者「書き直して公開して」）

- `2d6102c` のCIは成功（run 51882813556、17分22秒）。
- **書き直し**：`sao.write_export` で `sao-records.json` を書き直し、同期フォルダにも反映。65台日のうち変わったのは名掛丁12/25の6台の `estimate` だけ、控え（`sao-backup.json`）の記録は同じ。PCアプリは閉じた状態で実行。
- **共有カレンダーを公開した**：`database-share` `46d0d4c`、版 `d67cdbf1b7b1`、元 `2d6102c`。全体ゲートで試験した一式と全ファイル同じ。変わったのは版番号と「推定」の説明文だけ。配信された index・app・data・sao・sw の中身も同じで、普通の Chromium でエラーなく開いた。公開した部品と書き直した記録で、6台とも新しい値と「推定」の印・説明文が出ることを確認。
- 未確認：利用者の端末での表示（同期の記録が届いたあと）、実サイトでの自動の流れ。
- 閲覧ページ（Flutter）はSAOの推定を出さないので公開不要。

### 追記（2026-12-26 午後）：幸町のSAOも、グラフが無い日は推定に切り替わる（利用者「はい」、基準 `6f0dba7`）

- 前の追記の「残る課題」の直し。サイトがグラフを出している間の動き（本物のグラフで保存）は変えていない。
- `meruhen_sao.HISTORY_STORES` に幸町を足した。総回転数と履歴の合計がぴったり合うかの確かめは名掛丁だけなので、店の集合を分けた（`EXACT_STORES`。幸町のサイトの総回転数は、確変中の回転の一部を数えない）。
- **表だけの夜**：窓が自分で「表だけ」に切り替えた夜は、幸町も続けてSAOを取る。その日・店のグラフが1台も無くて切り替えたときは `data/meruhen-graph-gone.json` に店と日を覚え、次に「表だけ」で取った夜と、抜けの見張り（`sao_watch.py`）でも取りにいく。SAOのグラフを読めたら取り消す。グラフが出ている店で利用者が「表だけ」を選んだ夜は、今までどおり続けない。
- **一時的にグラフが出なかっただけの台**：同じ日のほかの台にグラフがあるのに履歴だけで保存した台は、60分以上あけて、翌日の終わりまで取り直す（`sao.unfinished`）。グラフが取れれば本物に替わる。どの台にもグラフが無い日は取り直さない。**アクセス**：増えるのはこの混ざった日だけ。
- 共有カレンダーの「推定」の説明文（`GUESS_NOTE`）は名掛丁の数字のまま。幸町に推定が出始めたら、幸町の数字（9台日で RMS 581玉）を足すとよい（公開し直しになる）。
- **模擬試験が1回落ちた原因**：3つを同時に流したとき「一括×グラフ無し」だけ、WebView2 の表示部分の異常終了として落ちた。AIが付けた115秒の制限が切れて、`timeout` が窓ごと止めたため（終了コード124、開始 12:05:42・異常終了の記録 12:07:38）。この試験は単独でも約2分7秒かかる。制限を175秒にして単独で流し、合格。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 幸町のグラフ無しの台を履歴で保存し、推定を書き出す（総回転数が合計より少ない台も） | 済 | `test_sao_history.py`・`test_meruhen_graph_missing_browser.mjs` |
| 混ざった日の台を60分あけて取り直す・翌日を過ぎたら確定 | 済 | `test_one_rack_without_a_graph_is_taken_again_later` |
| 表だけの夜の続け方・グラフが消えた覚え書き（書けなくても保存は止めない） | 済 | `test_meruhen_sao.py`・`test_meruhen_graphless.py`・`test_sao_watch.py` |
| 取り込み窓の通し（模擬サイト、実 WebView2） | 済 | `smoke_meruhen_sao_follow.py` の `--bulk`・`--no-graph --one-bad`・`--no-graph --bulk`（前の2つは、覚え書きの失敗を受け流す小さな直しの前のコード） |
| PC全試験・取り込みカードのJS試験 | 済 | PC 1,870件、JS 13本 |
| 今の実データに抜けが新しく出ない | 済 | `sao.missing_days` が3店とも空 |
| 全体ゲート・公開 | 未実施 | 表示とDartは変えていないので、ビルドも公開もしない |
| 実サイト | 未確認 | 幸町は今もグラフが出ている。PCアプリを `start.cmd` で開くと新しいコードになる |

- `7872f9b` のCIは成功（[run 51889187552](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/51889187552)、19分47秒。Windows・Ubuntu・full の3つとも）。

## 2026-12-27 朝 Claude（Opus 5.6、このPC）：名掛丁の12/26のSAOが続けて取られなかった（基準 `593cbb6`）

- 利用者「今日も名掛丁はグラフないわね」→ 保存データを確かめると、12/26の名掛丁はスロットの表256台（グラフ0）がそろったのに、SAOが0件だった。
- **原因1（前日 `7872f9b` で入れた不具合）**：表だけで取ったあとに続けるかの条件に「窓の取り込み日が決まっていること」を足していた。単独の窓は「指定なし」のことがあり、その窓だと名掛丁でもSAOへ続かずに閉じる。手元で再現し、窓 `6bd3797758bd`（1:35:21 に閉じた。`sao_follow` の記録なし）の形と合う。その窓の実際の設定は記録に無いので、「指定なし」だったことは確かめていない。
- **原因2**：見張り（`sao_watch.py`）は、照合の印が無い日（表だけの日は印が付かない）には、メルヘンの窓が1つでも開いている間は待つ作り。動いていない窓が3つ朝まで残り、一晩中取り直さなかった。
- 直し：①窓の取り込み日が無ければ、表示中の日で見る（名掛丁は日を見ない）②翌3時を過ぎて、その店の保存が60分止まっていれば、窓が開いていても取り直す（`IDLE_AFTER`）。回数の上限（2回・60分空ける）は同じ。
- 試験の作り方を変えた：例を1つずつ足すのをやめ、店×取り込み日の指定×表だけ（なし・利用者・自動）×グラフが消えた覚え書き×一括か単独かの全36通りを1つの試験で見る（`test_every_way_the_slots_can_end`）。前日のコードでは3通りが落ちる。窓を使う模擬試験にも、日を選ばない「表だけ」の通し（`smoke_meruhen_sao_follow.py --tables`）を足した。
- 幸町の12/26：306・307番は 1:54 に続けて取れた。308番の前にサイトの確認画面が出て5分で終わり、見張りの2回（2:59・4:04）も同じ画面で止まった。利用者が 6:33 に取った（本物のグラフ）。確認画面は人が行うもので、自動では越えない。
- 抜けが続いた共通の弱点：SAOを取れるかが「スロットの窓がどう終わったか」に左右される（12/25分の幸町、12/26分の名掛丁）。見張りを主役にして、窓の終わり方に頼らない作りへ替える案がある（利用者に未相談）。

### 続き：名掛丁のSAOを開くボタンと、グラフを待たない変更（利用者「ボタンにしてもらった方がいいかも。大当たり履歴を読み込みに行こうとしなかったので」「名掛丁はもうグラフでないと思うよ。規約変わったから出ない仕様にしたんだよ」）

- 利用者が 6:35 に窓を開いてSAOを自動で取り始め、動きが怪しく見えたので 6:37 に閉じた。保存データでは 274〜277番の4台が当り履歴つきで保存済み（推定差玉 約+920・+24,420・-15,580・-9,210）、278・279番がまだ。
- 怪しく見えた理由：グラフの無い台では1台ごとに20秒待ち、その間「出るかどうか少し待っています」とだけ出していた。履歴はページの中の隠れた表から読むので、画面には動きが出ない。
- 変更：
  - 取り込みカードに「名掛丁のSAOを開く」（`open_sao(店)`・`meruhen_sao.open_url(店)`）。動きは幸町のボタンと同じ：まだの一番古い日の台一覧を開き、取り込み日は「指定なし」、「表だけ」は外す。開いたあと自動取り込みをONにする。台一覧の場所をまだ知らなければ理由を出す。
  - `meruhen_sao.NO_GRAPH_STORES`（名掛丁）：SAOの台で20秒待つのをやめ、続けて2回同じ内容（当り履歴の全部と数字）を読めたら保存する。1回で決めないのは、最大持ち玉などの表示が間に合わないまま確定しないため。履歴がそろわない台は今までどおり20秒まで待つ。もしグラフが出ていれば、今までどおりグラフを取る。幸町は20秒待つまま。
  - 待っている間の表示に、履歴を何回分読めたかと残りの秒数を出す。
- アクセス：開くページの数は同じ。1台ごとの待ちが短くなるので、名掛丁のSAO 6台の間だけページの移動が早くなる（窓の間隔の設定は変えていない）。
- 名掛丁のスロットは変えていない（窓ごとに2台続けてグラフが無いことを確かめてから、自動で「表だけ」に切り替わる）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 「指定なし・表だけ」の窓でもSAOへ続く・窓の終わり方の全部の組み合わせ | 済 | `test_every_way_the_slots_can_end`（36通り。前日のコードでは3通りが落ちる）、`smoke_meruhen_sao_follow.py --tables`（実 WebView2・模擬サイト） |
| 朝まで残った窓があっても取り直す | 済 | `test_a_window_left_open_all_night_does_not_block_the_retake`。効くのはPCアプリを起動し直してから |
| 名掛丁のボタン・グラフを待たない保存・待ち中の表示 | 済 | `test_meruhen_sao.py`、`test_meruhen_start_positions_browser.mjs`、`test_meruhen_graph_missing_browser.mjs`、カードの画面写真 |
| PC全試験・取り込みカードのJS試験・模擬試験 | 済 | PC 1,874件、JS 13本、`smoke_meruhen_sao_follow.py --no-graph` |
| 実サイト：名掛丁の当り履歴→推定 | 一部済 | 12/26 の4台（274〜277）が保存済み。278・279番と、新しいボタン・短い待ちは未確認 |
| 全体ゲート・公開 | 未実施 | PCの取り込みだけの変更で、Dart・公開物は変えていない |

### 調べたこと：メルヘンの窓が止まったあとの自動復旧（利用者「各窓が停止したあとの自動復旧が全くないよね」）

- そのとおりで、サイトセブンのような「3分後に再開」はメルヘンには無い。今あるのは、確認画面を人が済ませたあとの続き、本体DBが使用中のときの保存のやり直し、覚えた区分の開き直し（3回）、SAOの見張り（2回）だけ。
- 止まったままになるもの：通信エラー・HTTPエラー（自動取り込みをOFFにしてエラー画面。人が再読み込みを押す）、保存を断られたとき（日付の不一致・グラフの数値が空・表が読めない。ONのまま待ち続け、同じ内容は二度送らない）、ページの読み込みが終わらない・移動しないとき、ブラウザの表示部分の異常終了。
- 単独の窓は、止まった理由を `meruhen-browser.log` に残していない（一括の窓だけ）。このため、12/27 の 1:53 ごろから朝まで残った3つの窓が何で止まったかは特定できない。同じころからSAOの窓には確認画面が出ていた。
- 案（利用者が「1分後・3回」に変えて決定。次の節）：サイトセブンと同じく、3分後に表示中のページを1回だけ読み込み直して続ける。進まないまま5回続いたらやめる。対象外は、停止ボタン・確認画面（人が行う）・アクセス拒否（HTTP 403・429）・対象外のページへの移動。増えるアクセスは、止まったときだけ1窓につき最大5ページ（15分）。あわせて単独の窓にも止まった理由を残す。

- `535daa4` のCIは成功（[run 52013174958](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/52013174958)、17分37秒。Windows・Ubuntu・full の3つとも）。

### 止まったら1分後に自動で再開する・3回まで（利用者「1分後に再開、3回までにして実装して。」「あまりにも停止が多すぎるので、名掛丁にも適用させてね」、基準 `535daa4`）

- 上の案の待ち時間と回数を、利用者が「1分後・3回」に変えた。ほかの条件は案のまま。今も効く決まりは `AGENTS.md`「メルヘンの取り込みは、止まっても1分後に自動で再開する」。
- **着手前に示した完了の条件**：①1分たったらページを1回だけ開き直して続ける。進まないまま3回続いたら止めて理由を残す。1台でも保存できたら数え直す ②停止ボタン・確認の画面・アクセス拒否（403・429）・対象外のページでは開き直さない ③取り込み済みの台を取り直さない ④単独の窓でも、止まった理由と再開の記録が残る。
- **記録から分かった止まり方**（`meruhen-browser.log` 12/7〜27、一括の窓が1分以上止まった42回）：規約の画面21回、Cookieの案内18回、ほか3回（名掛丁で確認のあと、機種一覧でないページに着いた）。約半分の規約の画面は「私はロボットではありません」を含み、人が済ませるもの。自動では触らない。
- **案から変えた点**：Cookieの案内（`/cookies_permission`）は対象外のページだが、押すところが無く、開き直した窓は全部続いていたので、再開の対象に入れた。
- 作り：
  - 新しい `database/meruhen_resume.py`（時刻・回数・開き直すページだけを持つ）。止まったかを見るのと開き直すのは `browser_import._Bridge._check_resume`（見張りの周回ごと）。
  - 「止まった」は、保存も次のページへの移動も無い時間が60秒続いたとき。通信エラー・HTTP 500 など・保存を断られた・Cookieの案内・ブラウザの表示部分が落ちた、のように理由がはっきりしていれば、その時から数える。窓には「07:01ごろ自動で再開します（1/3回目）」と出す。
  - 1回目は止まったページ、2・3回目は機種一覧から残りを探し直す。保存は済んで次へ移れなかっただけなら、次のページから。続けて取るSAOは同じページで、読めない台は今までどおり待たずに飛ばす。取り込みを始めた時刻・保存済みの「次へ」・日・向きは変えないので、済んだ台は取り直さない。
  - 3回で進まなければ自動取り込みを止め、理由を窓・親画面・`errors.log`（`meruhen.auto.gave_up`）に残す。一括の窓なら点滅で知らせ、5分たったら人間認証待ちと同じく保存済みの分を先に書き出す。同じ店のほかの窓が全部そろえたら、今までどおり閉じる。
  - 自動取り込みの間は、保存を断られてもエラーの画面を開かない（今までは、SAOの続きだけだった。開いたままの画面で、窓が「保存処理中」のまま止まっていた）。手動の保存は今までどおり画面で知らせる。
  - 単独の窓でも、止まった理由・再開・続いたこと・あきらめたことを `meruhen-browser.log` に残す（`auto_stop`・`auto_resume`・`auto_recovered`・`auto_gave_up`）。
  - ページの中のデータの通信の 403 は、記録（`http_refused`）だけにした。いつも403を返す部品があると、再開が全く働かなくなるため。429 は止める。
- **作る途中で見つけて直した、前からの不具合**：
  - SAOだけの窓（見張りが開く窓）は、店の入口が HTTP 500 などで開けないと、SAOを1台も取らずに閉じていた。
  - 読み込みが終わらないページでは、窓の見張りが20秒ずつ待たされていた。
  - 同じページの `#` 以降だけを替えて開き直すと、ページが読み込み直されなかった。
- **アクセス**：増えるのは止まったときだけ。1回目は1ページ（始める前の窓とCookieの案内は入口と一覧の2ページ）、2・3回目は機種一覧・表・台で最大3ページずつ、1回の停止につき多くて7ページほど。取り込みの間隔と窓の数は変えていない。
- **対象サイトには接続していない**。模擬サイトと実 WebView2 で確かめた（待ち時間だけ1分→4秒に縮めた）。
- **前からある模擬試験を2つ直した**（どちらも模擬ページだけ。確かめる中身は減らしていない）：
  - `smoke_meruhen_sao_windows.py`（窓5つ）：台のページに当り履歴が無く、12/26 に履歴も取るようにしてから1台20秒ずつ待って、制限の110秒に収まらなくなっていた。直す前のコード（`535daa4`）でも同じ所で落ちることを確かめてから、履歴の表を足した。
  - `smoke_meruhen_bulk.py`（窓6つ）：長町南の確認の画面を、実際のサイトの規約の画面と同じ場所（`/protection_redirect`）にした。店の入口に出る見分けられないページは、今回から1分後に開き直すため。
- **分かっていないこと**：古い模擬ページのまま窓12枚で流したとき、窓の1つが約60秒止まり、今回の再開で続いた。`errors.log` に何も無いので、保存の失敗ではない。直した模擬ページで25枚流しても出ず、原因は特定できていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 止まる理由ごとに1分後に再開し、続きから最後まで保存する（3店） | 済（模擬サイト） | `test_meruhen_resume.py` 47件（60秒・3回の値もここで見る）。`smoke_meruhen_resume.py`（実 WebView2 の窓4つ）の幸町：HTTP 500・切断・Cookieの案内・読み込みが終わらない・線が無い・保存を断られた・表示部分が落ちた・SAOの一覧の HTTP 500・SAOの台のCookieの案内が、どれも1回の再開で続いた |
| 名掛丁（一括の窓）：始める前のCookieの案内・機種一覧でないページから続ける。保存できない台は3回でやめる | 済（模擬サイト） | 同上の名掛丁 |
| 停止ボタン・確認の画面・断られたとき（403・429）・別の店・保存中は開き直さない | 済（模擬サイト） | 同上の長町南（人間認証・OFF・HTTP 429）・名掛丁（規約の画面）、`NeverReloadTests` |
| 済んだ機種を取り直さない | 済（模擬サイト） | 幸町の8機種の表は1回ずつ |
| SAOだけの窓は、入口が開けなくても続けて取り終える | 済（模擬サイト） | 同上のSAOだけ、`test_sao_watch.py`（前のコードでは落ちる） |
| 止まった理由・再開の記録（単独の窓も）、止まった窓が書き出しを朝まで待たせない | 済 | `meruhen-browser.log` の `auto_*`、`test_meruhen_review.py` |
| 前からの動き | 済（模擬サイト） | `smoke_meruhen_bulk.py` 12項目、`smoke_meruhen_sao_follow.py` 6通り、`smoke_meruhen_sao_windows.py`（既定・`--rescue`） |
| PC全試験・取り込みカードのJS試験 | 済 | PC 1,923件、JS 13本 |
| 実サイト | 未確認 | 新しく開く窓から効く。開いたままの窓は前の動きのまま。親画面の知らせ（止まった窓を5分で数える）は、PCアプリを起動し直してから |
| 全体ゲート・公開 | 未実施 | PCの取り込みだけの変更で、Dart・公開物は変えていない |

- `e51780d` を `database-ci` へ送信済み。CIは成功（[run 52022664759](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/52022664759)、pc windows・pc ubuntu・full の3つとも。12/27 10:15 に確認）。

## 2026-12-28 朝 Claude（Opus 5.6、このPC）：12/27分の取り込みの確認（利用者「取り込みOK？」、基準 `fe3bb70`。保存データとログを読んだだけ。サイトは開いていない）

- **名掛丁のスロットだけ途中**：170/256台・33/83機種（残り50機種・86台）。単独の窓2つ（`740639b73b39`・`c2b5a2305120`、pid 7076・3292）が 01:00:32 の保存を最後に止まり、6:35 の時点でも開いたまま。
  - `meruhen-browser.log` に、この2つの `auto_stop`・`auto_resume`・`auto_gave_up`・`closed` は無い。人が済ませる画面（`_needs_person`）では読み込み直さず、記録も残さない作りなので、確認の画面で待っている可能性が高い。ただし画面は見ていないので未確認（自動取り込みがOFFでも同じ記録になる）。
- **自動の再開は、実サイトで3回とも続いた**（昨日の表の「実サイト：未確認」の一部を更新）：長町南 `66328b4f8b1d`（Cookieの案内、1回目で続いた）、長町南 `913446519679`（ページ切り替え待ち、2回目で続いた）、幸町 `a7b1a60728aa`（Cookieの案内、1回目で続いた）。

| 対象（12/27） | 結果 | 証拠 |
|---|---|---|
| 長町南スロット | 済 | 356台・109機種（前日と同じ）、完了の印 01:13 |
| 幸町スロット | 済 | 532台・150機種（前日と同じ）、完了の印 01:22 |
| 名掛丁スロット | 済（6:55に追記） | 6:35 は170/256台、6:55 に256/256台。グラフ無しは12/25からの仕様どおり |
| P-STATION | 済 | 263台、`daidata-last-run.json` completed・残りなし |
| SAO | ほぼ済 | 幸町3台・名掛丁6台（12/26の残り278・279番も保存）・P-STATION 4台。P-STATIONの310番台だけグラフ無し |
| 書き出し・前向き検証の保存 | 済 | 書き出し 01:22〜01:23 成功。`forward-validation.log` の v1・export・v2 は終了コード 0、12/28 の予測も保存済み（中身は見ていない） |

- 次の手順：利用者が名掛丁の窓2つの画面を確かめ、確認を済ませれば残りから続く。

### 追記（2026-12-28 6:55）：名掛丁の12/27もそろった（利用者「確認画面済ませたから」）

- 窓2つは最小化されたまま、確認の画面で待っていた（利用者が画面を済ませたと報告。AIは中のページを見ていない）。済ませると、6:50 に同じ窓のまま残りから動き出し、6:55:11 に **256/256台・83/83機種** がそろった。窓は自分で閉じ、書き出しは 6:55:34 に成功。
- 途中で `740639b73b39` が「ページ切り替え待ち」で止まり、2回目の自動再開で続いた。12/28の自動再開は、これで4回とも続いた。「ページ切り替え待ち」の2回（長町南・名掛丁）は、どちらも1回目（同じページの開き直し）では進まず、2回目（機種一覧から）で進んだ。原因は調べていない。
- 確認の画面で待っている単独の窓は、`meruhen-browser.log` に何も残さない。最小化されていると、気づけるのは親画面の「○分間、新しい保存がありません」だけだった（今回は約5時間50分）。

### 追記（2026-12-28 11:35）：もう一度の確認と、グラフが消えたかの確認（利用者「もう一回取り込み見て」）

- 取り込み：12/27分は4店とも 6:55 から変わりなし（長町南356・幸町532・名掛丁256・P-STATION 263台）。開いている取り込み窓は無く、書き出しは成功、12/28の予測は4店とも保存済み。
- **グラフの確認（予約 `graph-presence-check-20261228`）**：9:43 に始まったが、途中で利用者の操作で止まり、結果が残っていなかった。同じ道具をここで流した（`graph_presence.py 2026-12-22 2026-12-28`、保存済みのデータだけ・成績は数えない）。

| 店（500G以上の台） | 12/26 グラフ無し・向き不明 | 12/27 グラフ無し・向き不明 |
|---|---|---|
| 長町南 | 0%・1%（258台） | 0%・0%（264台） |
| 幸町 | 0%・0%（510台） | 0%・1%（513台） |
| P-STATION | 0%・0%（274台） | 0%・1%（263台） |
| 名掛丁 | 100%・93%（236台） | 100%・93%（218台） |

- 名掛丁は 12/25 から（12/24 は0%）。表だけの取り込みに自動で切り替わり、読み込み直しも増えないので、追加の直しは要らない。ほかの3店は基準（0〜6%）の中。次は 2027-02-03。

## 2026-12-28 昼 Claude（Opus 5.6、このPC）：単独の窓も、確認の画面で止まったらタスクバーの点滅で知らせる（利用者「はい」、基準 `dfe7559`）

- きっかけ：上の節の名掛丁の窓2つ。最小化されたまま確認の画面で約5時間50分待ち、`meruhen-browser.log` にも残っていなかった。点滅は一括の窓だけだった。
- 対象は PC のメルヘンの取り込み窓だけ：単独の窓・SAOだけの窓・続けてSAOを取っている窓（一括の窓を含む）。一括の窓がスロットを取っている間は、今までどおり `BulkStart.report` が知らせる。
- 作り（`browser_import._Bridge.check_person`、見張りの周回ごと）：
  - 自動取り込みがONで5秒進んでいないときだけ、人が済ませる画面か（人間認証・利用規約・対象外のページ・別の店）を毎秒1回確かめる。そうなら点滅を1回始め、`auto_person`（理由と場所）を残す。済んだら点滅を止めて `auto_person_done` を残す。確認の画面が自分で読み込み直しても、知らせ直さない。
  - 自動の再開を3回であきらめた窓・アクセスを断られて止めた窓も点滅する（一括の窓と同じ。記録は今までの `auto_gave_up`）。
  - 窓は前に出さない。確認の画面は今までどおり人が済ませ、自動では触らない。サイトへのアクセス・取り込みの間隔・再開の回数は変えていない。
- **一緒に直した前からの不具合**：単独の窓はどれも長町南の入口から開くため、幸町・名掛丁へ移ってONにした直後の、まだ1ページも読めていない窓を「別の店のページ」とみなし、自動の再開が働かなかった。取り込むページを読むまでは、単独の窓の店を決めつけないようにした。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 確認の画面で点滅・記録、済んだら止める、6時間待っても1回だけ（3店） | 済 | `test_meruhen_resume.py` の `CallPersonTests` 8件 |
| 最小化した本物の窓で点滅し、済んだら止まる。HTTP 429 で止めた窓も点滅 | 済（模擬サイト） | `smoke_meruhen_resume.py 長町南`（実 WebView2。`FlashWindowEx` を窓に呼べたことまで。タスクバーの見た目は未確認） |
| 自動で再開する止まり方（Cookieの案内など）・OFFの窓では点滅しない | 済 | 同 `CallPersonTests` |
| 別の店とみなす不具合 | 済 | `test_a_window_that_opened_at_another_store`（前の判定に戻すと落ちる） |
| 前からの動き | 済（模擬サイト） | `smoke_meruhen_resume.py` の幸町・名掛丁・SAOだけ、`smoke_meruhen_sao_follow.py`、`smoke_meruhen_bulk.py` 12項目 |
| PC全試験 | 済 | 1,931件（8組に分けて同時に流した。`PYTHONPATH=tests` を付け、試験は名前で指定） |
| 実サイト | 未確認 | 新しく開く窓から効く（PCアプリの起動し直しは要らない） |
| 全体ゲート・公開 | 未実施 | PCの取り込みだけの変更で、Dart・JS・公開物は変えていない |

- `990a7b0` を `database-ci` へ送信済み。CIは成功（[run 52212544923](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/52212544923)、pc windows・pc ubuntu・full の3つとも。12/28 12:10 に終了）。

## 2026-12-28 夕方 Gemini（Antigravity クラウド）：宮城県パチンコ店舗の周年日を全店調査し、共有カレンダーへキャラ誕生日と並列表示（基準 `database-ci` `main` `775b7fc`、`imakurudev-eng/database` `main` `9533484` を祖先として含む）

- 依頼：「共有ページのカレンダーに宮城県内に存在するパチンコ店舗の各店舗の周年日をdeepsearchして誕生日と並列して記載してください」（利用者の承認済み設計：対象画面は共有ページ `share_viewer/` のみ、現行営業店のみ収録し閉店済み・不明・月のみ店舗は載せない、複数有力候補がある店舗は①/②で併記）。
- **調査結果と根拠**（一覧・出典・訂正記録：`ai_collaboration/miyagi_anniversaries_20261228/research_miyagi_132.md`）：
  - 2026-12-28 時点の P-WORLD 宮城県営業中店舗マスタ全 **132店舗** を抽出し、企業公式沿革・公式ニュース・店舗公式情報・P-WORLD を最優先としつつ、複数ホール情報サイト（DMMぱちタウン・みんパチ・6確・でちゃう・まとめサイト）で裏取り。
  - **収録 102店舗（104件）**：
    - 複数有力候補を①/②併記した2店舗：スーパーメルヘンワールド幸町店（4/27 屋号変更・11/3 グランドオープン）、ベガスベガス名掛丁店（4/26 グランドオープン・5/1 一部まとめ記載）。
    - うるう日（2/29）店舗：マルハン名取店（2008/2/29）。うるう年は2/29、平年は3/1に「2/29」注記付きで表示。
  - **未収録 30店舗**（推測・捏造を禁止）：月のみ判明 **10店舗**（夢広場ニューセブン南吉成・六丁の目・利府街道、スロットハウスムサシ矢本店、パチンコまるたま泉中央・中田バイパス・石巻・名取、ライオン田中前店、パーラービッグウェーブII）、詳細不明 **20店舗**。
  - 公式一次資料でまとめサイト等の誤記を訂正した主な例：スロットインパラディソ名取（10/21→11/21）、パラディソ名取りんくう（4/18→4/17）、ダイナム宮城加美（10/7→10/27）、ベガスベガス北仙台（7月→6/26）、アムズガーデン古川（1999/9/22→2017/12/28）、つばめザ・ウィング（2008→公式沿革2009年2月）、パチンコダイイチ（7/22単発改装を除外）。
- **変更ファイルと方針**：
  - `database_android/assets/miyagi_store_anniversaries.json`（新規）：宮城県店舗周年日マスタ JSON（102店舗・104件、22,087バイト、`character_birthdays.json` と同じ管理配置）。
  - `ai_collaboration/miyagi_anniversaries_20261228/research_miyagi_132.md`（新規）：全132店舗の調査結果・出典URL・未収録理由・誤記訂正ログ。
  - `EVENT_CALENDAR.md`：共有ページでの「宮城県の店舗周年日」仕様を末尾追記。
  - `share_viewer/data.mjs`：`parseStoreAnniversaries`・`storeAnniversaryLabel`・`storeAnniversariesOn`・`storeAnniversaryCellLabel` を追加（実在日付検証・重複排除・名前順・年数計算・2/29→平年3/1規則）。
  - `share_viewer/index.html`：`--color-anniversary: #0f6d5c`（深緑系）、カレンダーマス `.day .anniversary`（最大2行）、詳細シート `.sheet .anniversary-line`（薄ミント `#f0faf7` / `#148a74` 枠）、340px/420pxレスポンシブ調整を追加。
  - `share_viewer/app.mjs`：`./miyagi_store_anniversaries.json` の起動時読み込み（404・破損JSONでも画面を止めない）、カレンダーマスで `.birthday` 直下に `.anniversary` を並列表示、凡例追記、各詳細シート（`dayView`・`openSummary`・`openBirthdays`・`openAnniversaries`・`eventCompareBody`）へ「宮城県の店舗周年日（イベントとは別）」を追加。マス押下優先順位は既存どおり `台データ → HTML集計 → 誕生日 → イベント(data-event-open) → 周年日のみ(data-anniversary-open)` とし、既存のイベント比較導線を維持。誕生日と周年日の同日（台データ無し）のシート見出しは「誕生日・店舗周年日」。
  - `database_android/tool/stage_share_viewer.py`：`miyagi_store_anniversaries.json` を公開生成物・`?v=` 版付与対象・`sw.js` 事前キャッシュ対象へ追加（23ファイル構成）。
  - `database_android/tool/test_share_android_entry.mjs`・`test_share_viewer.mjs`・`test_share_viewer_browser.mjs`：ステージング検証、単体試験（異常入力・うるう日・年数計算・実データ104件検証）、画面試験（320/393/1280pxの並列表示・HTMLエスケープ・凡例・詳細シート・周年日のみ押下・404/破損JSON耐性・誕生日同日見出し）を追加。
- **保持した仕様・設定**：
  - PCアプリ・Androidアプリ・自分用閲覧ページ（`database-viewer`）・Google同期スクリプト・既存のキャラ誕生日表示およびイベント優先順位は変更していない。
  - 対象サイトへの自動取り込み処理や `journal.sqlite3`・前向き検証データには一切触れていない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 構文検証 | 済 | `node --check share_viewer/data.mjs && node --check share_viewer/app.mjs && python3 -m py_compile database_android/tool/stage_share_viewer.py`（終了コード 0） |
| 共有ページの単体・公開生成試験 | 済 | `PYTHON=python3 TZ=Asia/Tokyo node --test database_android/tool/test_share_viewer.mjs test_share_android_entry.mjs test_share_day_racks.mjs test_share_icon_assets.mjs test_shared_events_timeout.mjs`（69/69件成功） |
| ステージング生成と公開後画面試験 | 済 | `python3 database_android/tool/stage_share_viewer.py <一時dir>`（23ファイル生成）＋ `SHARE_WEB_ROOT=<一時dir>` で `test_share_viewer_browser.mjs` 実行（320/393/1280px・404/破損JSON耐性・`?v=` 版確認まで全通過） |
| 共有ページ関連を含む全JS回帰試験 | 済 | `SHARE_WEB_ROOT=<一時dir> CHECK_JS_JOBS=2 node tool/run_js_checks.mjs <work> false`（共有ページ・日次学習関連 **24/24ファイル全通過**、全体89通過・30未実行〔Flutter Webビルド要〕・4失敗〔`test_daidata_*_browser` / `test_site777_*_browser` の `ModuleNotFoundError: No module named 'webview'`、クラウド環境未導入による既存環境依存〕） |
| Python側の公開・カレンダー関連試験 | 済 | `PYTHONPATH=database python3 -m unittest database/tests/test_stage_publish_files.py test_published_source.py test_character_birthdays.py test_event_calendar.py`（51/51件成功） |
| 実データ適用時の見た目確認 | 済 | ステージング済み共有ページ＋実 `character_birthdays.json`＋実 `miyagi_store_anniversaries.json` を 320/393/1280px で撮影・目視確認（2026年12月：周年日16日・誕生日27日、横はみ出し 0px、12/27・12/28詳細シートで並列表示とコントラスト良好） |
| PC全試験（`webview` / `selenium` 依存）・Flutter全体ゲート | 未実施 | クラウド環境に `pywebview` / Flutter SDK 無しのためローカルPC側で確認要 |
| 共有ページ（`database-share`）公開 | 未公開 | ローカルPC側で取り込み・確認後に `stage_share_viewer.py` で公開待ち |
| Android APK | 未更新 | 利用者の指示待ち（Dart 未変更） |

- **送信状況とローカルPC側AIの次の手順**：
  - ソースは `imakurudev-eng/database` の一時ブランチ **`cloud/20261228-miyagi-anniversaries`** へ送信（`main` 直接 push・PR 作成なし）。
  - ローカルPC側では以下を実施：① `git fetch origin cloud/20261228-miyagi-anniversaries` で取り込み（最新 `main` へ履歴を壊さずマージ） ② クラウド未実行の試験（必要なら全体ゲート）を確認し結果を本記録へ追記 ③ `python tools/push_ci.py` で期間内 `main` へ送信 ④ `python database_android/tool/stage_share_viewer.py <database-shareのクローン>` で共有ページを公開・push ⑤ 取り込み完了後に `git push origin --delete cloud/20261228-miyagi-anniversaries` で一時ブランチを削除。

## 2026-12-28 夕方 Claude（Opus 5.6、このPC）：一時ブランチ `cloud/20261228-miyagi-anniversaries`（宮城県の店舗周年日）を取り込み、全体ゲートで確認

- 依頼：上の節の Gemini の作業（`9df8d52`・`d9dab7f`）を取り込み、全体ゲート → 記録 → `main` へ送信 → 共有ページの公開 → 一時ブランチの削除まで（利用者「ゲートが通ったら公開まで進めて」）。閲覧ページ（`database-viewer`）の再公開と APK は対象外。
- 取り込み：作業ツリーに別の作業は無し。一時ブランチは正本 `9533484`・`database-ci` `775b7fc` の両方の main を含み、`git merge --ff-only` で `d9dab7f` へ進めた。手直しはしていない。
- 周年日のファイルは `pubspec.yaml` のアセットに入っておらず、Flutter（閲覧ページ・APK）の中身は変わらない。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 全体ゲート | 済 | `d9dab7f` で `ALL PASSED`（`CHECK_JS_JOBS=2`）。PC 1,931件・UTCのイベント試験・Flutter 1,019件・静的解析・閲覧ページのビルドと生成・共有ページの生成・JS 123ファイル |
| クラウドで未実行だった試験 | 済 | 上のゲートに `webview`・`selenium` を使う試験と、閲覧ページのビルドが要る画面試験を含む |
| 公開物 | 済 | `stage_share_viewer.py`：23ファイル、版 `95340c57787c`。増えたのは `miyagi_store_anniversaries.json` だけで、`sw.js` の保存一覧にも入る。ゲートで試験した一式と全ファイル同じ。接続先のID・メールは入っていない |
| データと調査の一覧の一致 | 済 | 104件すべて、`research_miyagi_132.md` の月日・開店年と一致。**出典のページは開いていない**（日付そのものの正しさは Gemini の調査による） |
| 見た目 | 済（仮の台データ＋実際の周年日） | 320・393・1280px の2026年12月：周年日16日・誕生日27日、横のはみ出し0、エラー0。27日・28日のシートに全店が出る |
| 送信・公開・一時ブランチの削除 | この記録の時点では未実施 | 結果は次の記録に書く |

### 送信・公開・CIの結果（2026-12-28 18時台、Claude）

- `main`：`a056592` を `database-ci` へ1回で送信済み。
- **共有ページを公開した**：`database-share` [`57ef062`](https://github.com/keyanbaitian6-cell/database-share/commit/57ef062)（source `d9dab7f`、版 `95340c57787c`、[Pages 52259612307](https://github.com/keyanbaitian6-cell/database-share/actions/runs/52259612307)）。配信された23ファイルは公開コミットと全部同じ。公開したページを `SHARE_PUBLIC_URL` に渡した `test_share_viewer_browser.mjs` も成功（台データは仮の返事）。
- 一時ブランチ `cloud/20261228-miyagi-anniversaries` は、`d9dab7f` が送信済みの `main` に含まれるのを確かめて削除した。
- **公開の送信が最初は断られた（GH007）**：新しく複製した `database-share` に公開用のメール設定が無く、コミットに非公開のメールアドレスが付いた。複製の中だけに `user.email`（`…@users.noreply.github.com`）を設定し、未送信のコミットを付け直して送った。次に複製するときも、コミットの前に設定する。
- **CIは `full` だけ失敗**（[run 52259412996](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/52259412996)、pc の2ジョブは成功）。再実行はしていない。落ちたのは閲覧ページの `test_viewer_event_history_browser` の1件（横幅393・長町南、「4台構成」を30秒待って時間切れ）。
  - 今回の変更とのつながりは無い：`775b7fc` から Flutter（`lib`・`pubspec`・`web`）の変更は無く、手元のゲートでは同じコミットで成功している。
  - 原因：試験が「長町南のイベント履歴」を押したのに、開いていたのは「日次学習・採用中の候補」（CIの記録の画面の文字）。閲覧ページは読み込みの間にボタンの位置が動く（手元で測ると、履歴のボタンの上端が 576→618→615→636→610px。CPUを1/4に遅くして約2.3秒の間）。位置が決まる前に押して、すぐ上の「日次学習」のボタンに当たったとみられる。手元で同じ失敗の再現まではしていない。
  - 同じ試験の時間切れは3回目（11月末のゲート、正本の `ceb919b` のCI、今回）。前の2回は原因を調べずに流し直し・見送りにしていた。
  - 直す案（未実施、利用者に確認中）：試験だけを、ボタンの位置が止まってから押す形にする。確かめる中身は減らさない。

### `test_viewer_event_history_browser` の押し間違いを直した（2026-12-28 夜、Claude。利用者「はい、試験を直して送って」）

- 変えたのはこの試験1ファイルだけ。アプリ・閲覧ページ・共有ページは変えていない（公開し直しは不要）。
- トップのボタンを、起動時のGoogleドライブの更新が終わり（「自動で読み込み：」が出て「最新を確認しています…」が消える）、位置が0.5秒続けて同じになってから押す（`pressHomeButton`）。確かめる中身・待ち時間の上限は減らしていない。
- 上の節の補足：いちばん大きいずれは表示の直後（手元で上端 509→616px）で、「日次学習」と「履歴」のボタンの間隔（約80px）と近い。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 更新の途中で押さない | 済 | CPUを1/4に遅くし、返事を0・0.8・1.6・2.5秒遅らせて比較：直す前は4回とも更新の途中、直した後は4回とも更新のあと |
| 試験そのもの | 済 | 1本で成功、`node --test` で2本同時に流して2本とも成功（320・393・1280px、2店舗。閲覧ページは `d9dab7f` のゲートでビルドしたもの） |
| CIと同じ押し間違いの再現 | できていない | 手元で25回ほど遅くして流したが、直す前でも押し間違いは起きなかった（手元とCIで字の大きさが違い、古い位置がボタンから約10px外れる） |
| 全体ゲート | 流し直していない | `d9dab7f` で `ALL PASSED` のあとの、試験1ファイルだけの小さな差分（AGENTS.md の例外） |

- 残り：`test_viewer_history_edit_browser` も同じボタンを同じ押し方で押している。まだ落ちたことは無く、今回は変えていない。

- `cf61110` を `database-ci` へ送信済み。CIは成功（[run 52272228950](https://github.com/keyanbaitian6-cell/database-ci/actions/runs/52272228950)、pc windows・pc ubuntu・full の3つとも。full は `ALL PASSED`、直した `test_viewer_event_history_browser` も成功。12/28 19:22 に終了）。周年日の変更（`a056592`）もこのコミットに含まれる。

## 2026-12-29 夜 Claude（Opus 5.6、このPC）：幸町のバラエティの週表が自動で作られない原因を直した（基準 `2b7b3e8`）

- 依頼：利用者「幸町のバラエティ表週替わりで自動で作ってほしいのにずっと作ってくれない」。
- 原因：12/1 に入れた自動作成が、12/7・12/14・12/21・12/28 の4週とも見送っていた。「分類日は1〜2台、週とその前13日に3台以上あった機種」を取りこぼしの疑いとするが、店の減台でも当てはまる（LバイオハザードRE:3・Lラグナドールが 12/7 に5台→1台、Lレヴュースタァライトが 12/21 に4台→1台）。前13日を見るので、減台の次の週も止まる。理由はログ欄に出るだけだった。
- 直し：`event_history_data.not_captured`。その機種が周辺の日にあった台番が、分類日にも（別の機種としてでも）全部記録されていれば取りこぼしとみなさない。1台でも欠けていれば今までどおり見送る。手動の作成の確認は変えていない。
- 12/28 の週までの表は保存済み（今回は本物のDBに書いていない）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 減台の週も自動で作る・台番が欠けた週は見送る | 済 | `test_variety_week_is_created_when_the_store_reduced_a_machine`、既存の見送りの試験も成功 |
| 実データの4週 | 済（読むだけの計算） | 前の判定は4週とも見送り、直した後は4週とも作る |
| PC全試験 | 済 | 1,932件（8組に分けて同時に流した） |
| 実際の自動作成 | 未確認 | PCアプリの起動し直しが必要。次は 2027-01-04 の週（1/5 の朝、取り込み窓がすべて閉じたあと） |
| 全体ゲート・公開 | 未実施 | PCだけの変更。公開物は変えていない |

## 2026-12-30 朝 Claude（Opus 5.6、このPC）：名掛丁SAOの276・279番が0:49に読めなかった原因（分析だけ。コード・保存データは変えていない。基準 `3f128c8`）

- 依頼：利用者「名掛丁のSAO、276番と279番が読めない原因調べて」。サイトは開かず、保存済みのデータと記録だけで調べた。
- 今の状態：2台とも、抜けの見張り（`sao_watch.py`）が 3:01 に開いた窓で取り直し済み（276番：大当り92回・3,403回転、279番：95回・3,082回転、当り履歴も全部）。
- 原因：**サイトの一覧の表の数字が、夜中すぎても23時半ごろの途中の値のままだった。** 0:48 に保存した一覧の値（276番 3,255回転・70回、279番 3,044回転）を当り履歴と突き合わせると、どちらも 23:26〜23:31 の間の値。6台のうち 23:30 のあとも当りがあったのはこの2台だけで、ほかの4台は読めた。
- 読めないと決めた条件：台のページの「大当り」の回数と当り履歴の行数が合うまで待ち（`browser_import.py` の `readHits`）、20秒でそろわなければ飛ばす。そのときの台のページの中身は記録に無いので、「回数と履歴が食い違っていた」は推定（ほかの4台が読めたことと合う）。
- **見つかった別の問題（未対応）：一覧の表は、台のページより遅れていることがある。** `observations`（取り込みごとの値）で、同じ夜に表と台のページの両方を読んだ台を比べた。名掛丁 12/23 は234台中14台で違い、14台とも台のページの方が多い（差 12〜714G、合計 2,291G。表は 1:05〜1:13 に読んだもの）。幸町は 12/27 に1台・12/28 に7台・12/29 に8台（約530台中）。長町南は0台。幸町の2台だけは台のページの方が少なかった（12/27 の453番 -16G、12/28 の762番 -96G。理由は未確認）。
  - 長町南・幸町は、台のページの値があとから入るので、保存に残るのは台のページの値。
  - **名掛丁は 12/25 からグラフが無く表だけで取るため、23時半ごろより後も動いた台は途中の値のまま残っている恐れがある。** `stale_capture_cutoff` は営業日の23時より後に取った表を最終とみなすので、開き直しても取り直さない。何台違うかは、サイトを読み直さないと分からない。
- サイトの表がいつ最終の値になるかは未確認（12/29 の分は 0:49〜3:01 の間。12/23 の分は 1:13 でもまだ遅れていた）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 読めなかった原因 | ほぼ済（台のページの中身だけ推定） | 一覧の回転数・当り回数と、当り履歴の時刻の突き合わせ |
| 2台のデータ | 済 | `sao.sqlite3` の `captured_at` 3:01:34・3:01:50、履歴92行・95行 |
| 名掛丁のスロットの表への影響 | 未確認（恐れあり） | `observations` の 12/23 の14台。12/25〜29 は読み直していない |
| 直すか | 利用者の決定待ち | アクセスが増える案があるため（表の読み直しは1回約83ページ） |

## 2026-12-30 朝 Claude（Opus 5.6、このPC）：名掛丁のスロットの表を、3時過ぎに1回だけ自動で読み直す（基準 `708b952`）

- 依頼：前の節の選択肢1に、利用者「はい、3時過ぎに自動で読み直すように作って」。
- 完了の条件（着手前に利用者へ見せた）：3時を過ぎたら前日分の表を1晩に1回だけ読み直す／値が増えた台は新しい値に置き換わる／取り込みの窓が開いている間は始めない・人の確認が要る画面では勝手に進めない／予測は作り直さない。
- 作り：
  - `database/table_reread.py`（新規）：見張り（3時〜23時、1日1回、`data/meruhen-table-reread.json` に開いた日を先に書く）と、読み直すかの判定（グラフの無い日で、3時より前に取ったきりの台がある）、前後の数字の比較。
  - `database/app.py`：SAOの見張りと同じ1分ごとの回で呼ぶ。SAOの取り直しの窓を開いたら、閉じるまで待つ。
  - `database/browser_import.py`：`--reread`。段取りは一括の窓（`BulkStart`）と同じで、一括の台帳には載せない（状態は `data/meruhen-table-reread/window.json`）。3時より前に取った表を「古い」とみなす。保存したら一覧へ戻らず次の表へ直接進む（戻ると開くページが倍になるため）。一覧の台数の増加は見ない（3時過ぎの一覧が翌日の台数だと、増台した機種の表へ戻り続けるため）。
  - 閉じたとき、ログ欄に「読み直して数字が変わった台：n台（G数の差の合計）」を出す。
- 変えていないもの：ふつうの取り込み窓の動き、取り込みの間隔、Android、閲覧ページ・共有カレンダーの作り。読み直した値は、窓が閉じたあとの書き出しで今までどおり届く。日次学習の結果の記録は対象日の8日後なので、読み直した値で作られる。
- 12/25〜28 の分は読み直さない（見張りが見るのは前の営業日だけ）。

| 要件 | 結果 | 証拠 |
|---|---|---|
| 3時過ぎに1日1回・窓が開いている間は待つ | 済 | `test_table_reread.WatchTests`・`AppTests`（PCアプリ本体で3回見張って1回だけ開く） |
| 3時より前の表だけ読み直し、同じ表を開き続けない | 済 | `NextMachineTests`、実WebView2の `smoke_meruhen_table_reread.py`（模擬サイト。一覧は最初と最後の2回だけ） |
| ほかの窓に影響しない | 済 | 実WebView2の `smoke_meruhen_sao_follow.py --bulk`・`--tables` |
| PC全試験 | 済 | 1,945件（8組に分けて同時に流した） |
| 実サイトでの読み直し | 未確認 | PCアプリの起動し直しが必要。3時の時点で一覧の表が最終の値になっているかも、最初の回の「数字が変わった台」で見る |
| 全体ゲート・公開 | 未実施 | PCだけの変更 |

### 追記（2026-12-30 7:15、Claude）：最初の読み直しの結果

- 利用者がPCアプリを開き直し、7:01に窓が開いて7:08に自分で閉じた。12/29分の83機種すべてを読み直し（残り0）、停止・確認の画面・エラーの記録は無し。閉じたあとの書き出し（メルヘン）も7:08に成功。
- `observations` で前後を比べた：**256台中66台の数字が増えた（G数の差の合計 +17,305G、最大の差は約610G）**。0時42分〜46分に取った表は途中の値だった。読み直しは7時台なので、「3時の時点で最終の値になっているか」はまだ未確認。3時過ぎに自動で始まった最初の晩の結果で見る。
- 12/25〜28 の名掛丁の表も、同じように途中の値のまま残っている恐れが強い（未確認。読み直しは承認に含まれていない）。
- `9f76e23` のCI（database-ci run 52622944779）：Windows・Ubuntu のPC試験は成功、`full` は記録の時点で実行中。次に作業するAIが結果を見る。
- 利用者「終わったらpcシャットダウンしてね」により、このあとPCの電源を切る。

### 追記（2026-12-30 7:35、Claude）：12/25〜28 の読み直し（利用者「12/25〜28の4日分も1回だけ読み直して」「それ終わったらシャットダウンだね」）

- PCアプリと同じ窓（`--reread`）を、1日ずつ順番に手で開いた。

| 日 | 結果 | 数字が変わった台 |
|---|---|---|
| 12/28 | 83機種すべて読み直した | 256台中73台、+26,358G（すべて増加、最大 +1,111G） |
| 12/27 | 3時より前に取った33機種を読み直した | 0台 |
| 12/26 | サイトに日が無く読み直せない | 保存は元のまま |
| 12/25 | サイトに日が無く読み直せない | 保存は元のまま |

- 12/25・26 は、日付を指定しても 12/29 の表が出た。日付違いの確認が働き、保存はしていない（12/25 は自動の再開1回のあと、12/26 はすぐに、AIが窓を閉じた）。12/26 の記録に「日付欄は3日分」とあったのを見落として4日分を勧めた。AGENTS.md に足した。
- **途中の値だったのは、0:37〜0:46 に取った表だけ**（`observations` の比較。同じ台を後で取り直した値と比べた）：12/28 分は256台中73台、12/29 分は256台中66台が変わった。**0:57 以降に取った表は、12/27 分の170台・12/25 分の57台（1:19〜1:49 に取り、6時台と比べた）とも変わった台は0。**
  - このため、12/25（1:19 以降に取得）と 12/26（1:25〜1:35 に取得）は、もう最終の値だった見込み（12/26 は比べる相手が無く未確認）。前の追記の「途中の値のまま残っている恐れが強い」は、12/28 以外は当たらなかった。
  - 名掛丁の表は 0:46〜0:57 の間に最終の値になる可能性がある（探索の結果。4晩だけ）。続くなら、名掛丁の取り込みを1時以降に始めれば読み直しは要らない。変えるかは利用者が決める。
- 書き出し（メルヘン）は 7:29 に成功。`9f76e23` のCI（run 52622944779）は3つとも成功。
- このあとPCの電源を切る。PCアプリを開いていない間は、取り込みも読み直しも動かない。
