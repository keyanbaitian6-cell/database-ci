# 2026-11-30：パチンコ・スロット作品のキャラ誕生日254件を追加し、共有カレンダーに公開（Claude）

- 依頼：利用者「deepsearchし、スロットやぱちんこに出てくるについて、共有カレンダーのキャラの誕生日を追加した方がキャラがいないかを検討して下さい。あれば追加、公開を。デザインは今のままで統一。複数候補が出てきた場合は①②のようにわかるようにしてください」。基準は `ea79025`。
- 調査：4つの分野を並行で調べた（ロボ・SF、美少女・ライトノベル、少年漫画・ゲーム、メーカーのオリジナル）。記録は `birthday_research_20261130/`。採用の条件、候補①②、外したもの、確かめ方の限りは `EVENT_CALENDAR.md` の「パチンコ・スロット作品の誕生日追加（2026-11-30）」にある。
- データ：`database_android/assets/character_birthdays.json` を610件から864件にした（25作品、254件）。既存の610件は内容も順序もそのまま。月日順に並べ、同じ日は既存の項目を先にした。重複はない。表示の仕組みは変えていない。①②は名前に付けた（皆城総士、新見薫）。
- 直した試験：`tool/test_viewer_event_calendar_browser.mjs` の1行。10/25（グラン・マ）に誕生日の行が増えたため、「25 周年」で終わる判定に、ほかの行と同じ `BIRTHDAY` の部品を使った。アプリの動作は変えていない。

| 要件 | 結果 | 証拠 |
| --- | --- | --- |
| 全体ゲート | 1件だけ失敗 | `/c/w/cbw-bd1130`（`TZ=JST-9`、`CHECK_JS_JOBS=2`）。PC 1,253件・Flutter 927件・analyze（既存の情報34件）が成功。JSは test_viewer_event_calendar_browser の1件だけ失敗（上の試験の判定） |
| 失敗の修正後 | 済 | 同じゲートで作った viewer に対して、その試験だけ流し直して成功（`test_viewer_event_calendar_browser-fixed.log`）。ゲートの後に変えたのはこの判定だけなので、全体は流し直していない |
| 共有カレンダーの公開 | 済 | `database-share` `2225f96`→`e8f0036`、版 `120cfc4d1ead`。差は `character_birthdays.json` と版の文字列だけ。stage が CRLF を出したファイルは公開中と同じ LF にそろえた |
| iPhone閲覧ページの公開 | 済 | 利用者が `4fb6c99`（機種名の固定）を `origin` の `cloud/20261129-viewer-fixed-columns` に送ったので、そのソースだけを `1358728` として main に取り込んだ（記録だけの `819efda`・`4a82e7d` は取り込まず）。全体ゲートをもう一度流して ALL PASSED（`/c/w/gate-bd1130b.log`、`test_viewer_fixed_columns_browser` と `test_viewer_event_calendar_browser` を含む）。`database-viewer` `aec01cd..e7eeff2`、公開中との差は `character_birthdays.json` だけ（`main.dart.js` は公開中と同じ＝機種名の固定は残っている）。Pages 46345868724 成功。配信中の JSON・main.dart.js・version.json が手元と一致。実機Safariは未確認 |
| ソースのpush | 済 | 利用者「公開までお願い」を承認として、`database-ci` main へ `46c60eb..0b54c73`（11/30は `database-ci` の期間）。別のAIの `0b20a47`・`eaa641d` も一緒に出た（どちらも私の全体ゲートに含めて試験済み）。CI の結果は未確認 |
