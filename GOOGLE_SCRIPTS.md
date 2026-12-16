# Googleスクリプト（Apps Script）の貼り替え手順

どのAIでも、利用者が出先でも、同じ手順で貼り替えられるようにまとめる（2026-12-08 利用者「このスクリプトの張替えについて手順を共有しどのエージェントでも可能なようにお願いします」）。最初に実際にやった記録は `AI_COLLABORATION.md` の 2026-12-08「Googleスクリプトの貼り替え」。

## いつやるか・誰の許可が要るか

- リポジトリの `.gs` を変えたコミットを作ったあと。変えたら、報告に「Googleスクリプトの貼り替えが要る」と必ず書く。
- 貼り替えとデプロイは、動いている閲覧ページ・共有カレンダーにすぐ効く。**利用者が貼り替えを頼んだとき、または貼り替えてよいと答えたときだけ**やる。
- 貼り替え後は `AI_COLLABORATION.md` に、どのプロジェクトをどの版にしたか・バージョン番号・確かめたことを書く。

## 対象

| リポジトリのファイル | Apps Script のプロジェクト名 | 設定の書き込み |
|---|---|---|
| `database_android/tool/viewer_drive_script.gs` | 自分用閲覧のApps Script | なし（そのまま貼る） |
| `database_android/tool/viewer_drive_script_readonly.gs` | 読み取り専用スクリプト | なし（そのまま貼る） |
| `database_android/tool/meruhen_cloud_sync.gs` | メルヘン用（名前からの推定。中身の1行目で確かめる） | **あり**。下の「設定のあるスクリプト」 |
| `database_android/tool/pscube_cloud_sync.gs` | P-STATION自動同期のApps Script（同上） | **あり**。同上 |

- 閲覧用の2本は `node database_android/tool/build_event_history_share.mjs`（ほかに `build_event_candidates.mjs`・`build_daily_learning.mjs`）で作り直したものを貼る。`--check` が通ることを先に確かめる。
- **設定のあるスクリプト**（`MERUHEN_FOLDER_ID` などの `const`）は、リポジトリの版をそのまま貼ると設定が消える。今の中身を別フォルダに同名で保存し、`py tools/prepare_google_updates.py <今の中身のフォルダ> <新しいフォルダ>` で設定を引き継いだ版を作ってから貼る。設定の値は報告やログに書かない。

## ブラウザの用意（Claude in Chrome の場合）

- **貼り替えには、起動時のプロフィール選択の画面で真ん中の「dev」（フォルダ `Profile 1`）を使う**（2026-12-17 利用者「今後もスクリプト張替えの際はdevを開いてね」）。AIが開くときは `Start-Process chrome -ArgumentList '--profile-directory="Profile 1"'`。12/17 はこれで Claude in Chrome につながった（`Default` の「Chrome1」で開いたときはつながらなかった。12/13 までの記録では逆に「Chrome1」側でつないでいた）。
- スクリプトは2つ目のGoogleアカウント（dev imakuru）にある。**`https://script.google.com/u/1/home`** を開けば、上の4つのプロジェクトが並ぶ（`/home` だけだと1つ目のアカウントの別のプロジェクトしか出ない）。
- パスワードの入力やログインはAIはしない。ログインが求められたら利用者に頼む。
- Claude in Chrome が使えない環境のAIは、手順を利用者に渡すだけにする。

## 手順（1本ずつ）

1. **プロジェクトを開く**：`/u/1/home` の一覧からプロジェクト名を押す。左の「ファイル」で `コード.gs` を選ぶ（`appsscript.json` は触らない）。
2. **今の中身を確かめる**：ページで次を実行し、改行をそろえたSHA-256の先頭12文字を出す。

   ```js
   const m=monaco.editor.getModels().find(m=>String(m.uri).endsWith('.js'));
   const v=m.getValue().replace(/\r\n/g,'\n');
   const h=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(v)))].map(b=>b.toString(16).padStart(2,'0')).join('');
   'sha12='+h.slice(0,12)
   ```

   手元では `git show <前回の版>:<ファイル> | tr -d '\r' | sha256sum | cut -c1-12` で出す。前回貼った版（`AI_COLLABORATION.md` の記録）と一致すれば、誰も手で変えていない。**一致しないときは貼らずに利用者に聞く**（手で足した部分が消えるため）。
3. **新しい版をクリップボードに入れる**（PowerShell）：

   ```powershell
   Set-Clipboard -Value ([IO.File]::ReadAllText('<ファイルのフルパス>',[Text.Encoding]::UTF8))
   ```

4. **貼る**：エディタの本文を1回押し、`ctrl+a`、`ctrl+v`。文字で打ち込まない（エディタが括弧や字下げを足して壊れる）。
5. **貼ったあとを確かめる**：手順2と同じ式で、新しい版の手元のハッシュと一致するか見る。一致しなければ保存しない（`ctrl+z` で戻すか、プロジェクトを開き直す）。
6. **保存**：`ctrl+s`。上に「ドライブに保存しました」と出る。
7. **デプロイを更新**：右上「デプロイ」→「デプロイを管理」→ アクティブのデプロイを選び、右上の鉛筆 →「バージョン」を「新バージョン」→「デプロイ」。「デプロイを更新しました。バージョン n」と出たら「完了」。
   - **「新しいデプロイ」は使わない**。URLが変わり、閲覧ページ・共有カレンダー・PCに登録したURLが古いデプロイを指したままになる。
8. **後片付け**：`Set-Clipboard -Value ' '` でクリップボードを空にする（スクリプトの中身を残さない）。開いたタブを閉じる。
9. **記録**：`AI_COLLABORATION.md` に、プロジェクト名・貼った版（コミット）・バージョン番号・手順2と5のハッシュが合ったことを書く。

## 貼り替えのあとに要るもの

- 共有カレンダー（`share_viewer/`）の表示を変えた場合は、ページも公開し直す（`database_android/tool/stage_share_viewer.py`、`EVENT_CALENDAR.md`「公開」）。スクリプトだけでは画面は変わらない。
- 自分用の閲覧ページ（Flutter、`database-viewer`）は別に公開が要る（`stage_viewer.py`）。
