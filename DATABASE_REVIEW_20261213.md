# database 点検報告　2026年12月13日

## 先に直したい5件

1. **同じ台を二重計上**　別名の旧バックアップを後から戻すと、同じ営業日の101番台を2台と数え、合計が+500枚から+800枚になった。<br>
   PC・GAS・閲覧用の合流と共有集計で再現。機種名の表記が違うと取り込み順で結果が変わる。<br>
   店・貸玉・日・台番号で先に衝突を検出し、正規記録を優先する。手間は中。

2. **機種タイプの変更で別タブが追加した台が消える**　P-STATIONの閲覧ページで、変更直前の2台が保存後に1台になった。<br>
   日別履歴を持つ場合に、古い画面の台一覧がその日の完全な一覧として扱われる。模擬端末保存で再現。<br>
   現在の保存内容から該当機種のタイプだけを書き換え、古い本文の再保存もやめる。手間は中。

3. **当日入力のイベントが学習に入る**　18時に登録した「整列」の候補が8日後に採点され、ルールの重みに反映された。<br>
   入力時刻なしでも同じ結果。イベント別学習の段階2で再現。日次学習本体の成績には触れていない。<br>
   表示用と学習用の入力を分け、学習用には前日までに確定した情報だけを渡す。手間は中。

4. **500G未満の台を別機種と誤認**　3台設置のうち1台が控えだけだと、3台機種の候補が消え、機種名に数字が出た。<br>
   サイトセブンの保存側は機種コード、イベント候補の読取側と試験は機種名を想定している。<br>
   同じ日の出典からコードを機種名に対応付ける。取り込み基準は維持する。手間は中。

5. **取り込み待ちの店を途中のまま採点**　別の店だけを処理しても、除外した店の過去の候補が1台だけで採点された。<br>
   イベント別学習の模擬DBで、4台がそろった後も初回の1台が残った。採点済みの記録は自動更新されない。<br>
   対象店の絞り込みを採点より前に移し、保留解除後に初めて確定する。手間は中。

## 基準と読み方

- 12月13日（日本時間）に両方の main を取得。正本 [imakurudev-eng/database の 23332ed82e344f6aed6b7b43dbefc71937f89fb2](https://github.com/imakurudev-eng/database/commit/23332ed82e344f6aed6b7b43dbefc71937f89fb2) と手元の HEAD が一致。もう一方は [keyanbaitian6-cell/database-ci の 5fb28c68767f97d105ce4679b857e645d41e7dda](https://github.com/keyanbaitian6-cell/database-ci/commit/5fb28c68767f97d105ce4679b857e645d41e7dda)。`git rev-list --left-right --count database-ci/main...origin/main` は左0、右151。両方を含む正本を基準とした。
- 作業前から差分がある同期用GAS 2本と `share_viewer/capture_health.mjs` は作業中の変更を対象外とした。同期用GASの再現では `git show 23332ed:ファイル名` の内容をメモリで実行。以下の行番号・リンクはこの基準版。実際に配布されている版はわかりません。
- **高12件・中3件。** うち13件は架空入力で現象を確認し、2件は推定。高は保存や集計・判定が変わるもの、中は停止・記録の抜け・運用上の問題。順番は日常の影響、後から取り戻せるか、再現条件の広さを加味した私の提案。発生頻度の順位ではない。
- 「確認済み」は記した関数・模擬環境での再現に限定。「推定」はソースの追跡に限定。試験案は追加していない。小は主に1か所、中は複数の処理や試験の変更、大は既存記録の調査・移行を含む場合。既存データを自動訂正する判断は含めない。
- `database/.venv/Scripts/python.exe -B -` で起動前に `TZ=JST-9` を設定し、時刻を扱う模擬試験のプロセスで +09:00 を実測。SQLiteはメモリ内のみ。Node.jsではローカルの関数と模擬保存先を使用。台データの例は `database_android/test/fixtures/site777_backup.json` を加工。通信・実保存なし。件数は異なる問題の数で、テスト一式の合格件数ではない。
- 数値は反例の入力と出力。実運用の頻度や機種の傾向を推計していない。固定した入力と処理順を使ったため、偶然に出る確率の検定は対象外。複数操作の重なりや時刻の近さが必要な例の実際の発生率はわかりません。

## 指摘一覧

| 優先 | 重要度 | 主な対象 | 起こること | 確かさ | 手間 |
|---:|---|---|---|---|---|
| 1 | 高 | PC・Android・GAS・閲覧ページ・共有カレンダー | 別名の同じ台を二重計上 | 確認済み。Androidは推定 | 中 |
| 2 | 高 | 閲覧ページ | 機種タイプ変更で同じ日の追加分が消える | 確認済み | 中 |
| 3 | 高 | PC・閲覧ページ・共有カレンダー | 当日・時刻不明のイベントを学習 | 確認済み | 中 |
| 4 | 高 | PC・閲覧ページ・共有カレンダー | 機種コードを機種名と誤認 | 確認済み | 中 |
| 5 | 高 | PC | 保留した店の途中の結果を固定 | 確認済み | 中 |
| 6 | 高 | PC | グラフ・機種の訂正後も古い集計を再利用 | 確認済み | 中 |
| 7 | 高 | PC・閲覧ページ・共有カレンダー | 離れた台を物理3連に数える | 確認済み | 中 |
| 8 | 高 | GAS・閲覧ページ | 新しい画像の記録に古いグラフが付く | 確認済み | 中 |
| 9 | 高 | PC | 別の日のイベント保存が消える | 確認済み | 中 |
| 10 | 高 | PC・GAS | 同一ミリ秒内の削除後の記録が同期で消える | 確認済み | 小 |
| 11 | 高 | 閲覧ページ | 新着0台で対象外の古い日まで失う可能性 | 推定 | 小 |
| 12 | 高 | PC・閲覧ページ・共有カレンダー | 同名イベントの学習が表記ごとに分かれる | 確認済み | 中 |
| 13 | 中 | PC | 確定前の台を更新しても再開上限に達する | 確認済み | 小 |
| 14 | 中 | PC | 候補履歴の書き込み失敗を再試行しない | 確認済み | 中 |
| 15 | 中 | CI | 共有公開の既定値が存在しないブランチ | 推定 | 小 |

## 根拠・再現方法・直し方

### 1　旧バックアップとサイトセブンの取り込み順で合計が変わる

- **高／PC・Android・GAS・閲覧ページ・共有カレンダー／確認済み（Androidは推定）／中／新規**。11月1日に修正済みとされた同一キーの重複とは条件が異なる。
- 場所　[database/pscube_import.py:325](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/pscube_import.py#L325)、[database/pscube_import.py:1413](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/pscube_import.py#L1413)、[database_android/lib/pscube_store.dart:249](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/pscube_store.dart#L249)、[database_android/lib/pscube_store.dart:1752](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/pscube_store.dart#L1752)、[database_android/web/pscube/data.mjs:556](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/data.mjs#L556)、[database_android/tool/pscube_cloud_sync.gs:980](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/pscube_cloud_sync.gs#L980)、[share_viewer/data.mjs:191](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/share_viewer/data.mjs#L191)、[share_viewer/data.mjs:262](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/share_viewer/data.mjs#L262)。
- 11月6日の101番をサイトセブンの推定+300枚で保存。同じ店・20スロ・同日・同番の旧形式の正規記録を別名、実差枚+500枚で復元。PCの `import_backup` は両方を追加。JSの `mergeData` とGASの `pscubeCloudMerge` のそれぞれに同じ2入力を渡し、共有側の `pscubeRecords → indexRecords → dayNet` に通すと、2台・+800枚・重複警告なし。逆順はPCも1台、共有集計は+500枚。
- 補完側が後着したときだけ台番号による保護が働く。後着が別名の正規記録だと機種名を含む別キーで追加される。既存試験 [database_android/tool/test_site777_import.mjs:35](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_site777_import.mjs#L35) と同:47 は「別名」と「正規記録」を別々に確認している。
- 修正案　正規記録と補完の衝突を両順で同じ規則にする。正規記録同士の矛盾は自動削除せず要確認とする。既存の重複を見つける調査と整理は別作業。旧データ復元の問題で、P’s CUBEから新規に取り込む必要はない。

### 2　機種タイプ編集が同じ日の台一覧まで戻す

- **高／閲覧ページ／確認済み／中／新規**。11月26日①②と同じ端末履歴の保護に関わる別経路。
- 場所　[database_android/lib/viewer_main.dart:970](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_main.dart#L970)、[database_android/web/pscube/viewer_bridge.mjs:41](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/viewer_bridge.mjs#L41)、[database_android/web/pscube/viewer_bridge.mjs:229](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/viewer_bridge.mjs#L229)、[database_android/web/pscube/data.mjs:552](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/data.mjs#L552)、[database_android/web/pscube/data.mjs:609](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/data.mjs#L609)。
- 模擬IndexedDBで `createPscubeBridge().setPscubeType` を実行。11月6日を `history_days` に含む1台の読取後、書込取引に入る直前に同日2台に増やした。タイプは保存されたが、2台目が消えた。対象日一覧を空にした対照では2台のまま。実ブラウザでの競合頻度は不明。
- 現在値を読み直しても、編集開始時の複製を「その日の全件」として合流し、古い一覧にない台を先に捨てる。さらに画面も返された本文を再保存する。修正案は1回の読書き取引で対象のタイプだけを更新し、確定後の本文を表示すること。Driveから明示された削除だけは反映される対照試験も必要。

### 3　当日入力を学習から除く規則が段階2に届かない

- **高／PC・閲覧ページ・共有カレンダー／確認済み／中／新規**。仕様は [EVENT_LEARNING.md:19](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/EVENT_LEARNING.md#L19)。将来情報の混入を防ぐ規則の不一致。
- 場所　[database/event_candidates.py:1966](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L1966)、[database/event_candidates.py:1767](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L1767)、[database/event_candidates.py:1801](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L1801)、[database/event_candidates.py:2331](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L2331)、[database/event_learning.py:514](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L514)、[database/event_learning.py:548](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L548)、[database/event_learning.py:894](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L894)。
- 12月2日に1233・1235・1236・1241番の4台を置き、3日の「整列ドリラー取材」を当日18時に登録。`entered_before_day` は偽。`build_document` から実際の予測保存関数へ渡すと `ps:seiretsu_cluster` が残った。11日に架空の3台プラス・1台マイナスで採点すると1件が学習され、重みは1.2341。時刻なしでも同じ。前日21時の対照も同じ。重みの良し悪しを評価した数字ではない。
- 段階1の試験 [database/tests/test_event_learning.py:81](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_learning.py#L81) ではこの流れを捕まえられない。修正案は当日の案内表示を保ち、保存時は暦で決まる情報と前日までの入力だけから学習対象を作ること。段階3も [database/event_learning.py:1410](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L1410) で事前入力を要求せず、同:1733 で固定するため同様に点検する。段階3の重みへの影響は未確認。

### 4　低稼働の控えを読み込むと3台設置の候補が消える

- **高／PC・閲覧ページ・共有カレンダー／確認済み／中／新規**。500G未満の数値を取り込まない決定は維持する。
- 場所　[database/site777_session.py:947](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/site777_session.py#L947)、同:967、同:1317、同:1330、[database/event_candidates.py:420](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L420)、同:578、同:790、[database/tests/test_event_candidates.py:72](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_candidates.py#L72)。
- 12月2日に同じ「Lテスト」の1233・1235番を各3500Gで用意し、1236番だけ控えに置く。翌日の整列取材で `build_document` に既存試験と同じ機種名の控えを渡すと「設置ちょうど3台」に入る。保存側の形式 `{"76543":[1236]}` にすると消え、並びの表示は「Lテスト ／ 76543」「機種跨ぎ」になった。保存ファイルそのものは作っていない。
- 修正案　同日の `source_url` の `mdc` と保存機種名を対応付ける。全台が控えだけの機種では名称を別に保持するか未特定と明示。数値なしの台も同じ控えに入るので、0Gと決めつけない。PCが書く形式から候補表示までを1つの試験にする。

### 5　取り込み中として外した店を採点してしまう

- **高／PC／確認済み／中／新規**。12月5日の「取り込み中の店を除外」の未保護部分。[EVENT_LEARNING.md:22](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/EVENT_LEARNING.md#L22)。
- 場所　[database/event_candidates.py:2306](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L2306)、[database/event_learning.py:1726](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L1726)、同:548、同:582、同:589、[database/tests/test_event_learning.py:508](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_learning.py#L508)。
- P-STATIONの12月3日分の架空予測を先に登録。11日に `active_stores` を幸町だけにし、読込元を模擬してP-STATIONは1台だけを返した。`update_and_prepare` は全店の行で先に採点し、P-STATIONの比較対象が1台で固定された。その後4台で再採点しても追加0件、比較対象は1台のまま。日付は8日経過済みでも取り戻し中の古い日には起こり得る。
- 修正案　採点・集計の入口で対象外店舗を除く。復帰時に全台がそろった条件での初回採点を確認する。既存試験の新規予測の除外に加え、過去の未採点予測も試す。取り込み中の店舗の表示を保つ処理は維持する。

### 6　グラフや機種だけを訂正しても学習用の日別集計が古い

- **高／PC／確認済み／中／新規**。12月5日実装のイベント学習内。
- 場所　[database/event_learning.py:719](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L719)、同:747、同:393、同:406、[database/daily_learning_blind.py:201](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/daily_learning_blind.py#L201)、同:215、[database/tests/test_event_learning.py:236](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_learning.py#L236)。
- `Stage1EventTrendLearner.fit` で同日・同番・同じG数とBB/RB、差枚なし、グラフのゼロ線100、終点80を集計。終点だけ120に変えて再集計すると、保存した集計はプラス1／判定1、直接計算は0／1。別の例で機種名だけを「Lテスト」から「マイジャグラーV」に変えると、古い分類はその他、再計算はジャグラーとノーマルになった。保存先はメモリの辞書で代用。
- 判定にはグラフや機種を使うのに、再利用の照合は台番・G数・BB/RB・丸めた差枚などだけ。修正案は、分類と判定に使う情報をすべて照合し、集計規則の版も含めること。旧集計を再利用しない試験も足す。

### 7　台番号が離れていても学習では「物理3連」

- **高／PC・閲覧ページ・共有カレンダー／確認済み／中／新規**。[EVENT_LEARNING.md:31](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/EVENT_LEARNING.md#L31) の物理的な並びの解釈が候補と集計で違う。
- 場所　[database/event_learning.py:323](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L323)、同:395、同:439、[database/event_candidates.py:552](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L552)、同:730、[database/tests/test_event_candidates.py:52](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_candidates.py#L52)。
- 架空50行で、1233・1236・1237番だけプラス、残り47行はマイナス。1233と1236の間には欠番扱いでない1235がある。候補側の隣接判定は偽、学習の `summarize_day_categories` は1塊。学習は台番号順に並べるだけなので、途中の台が未保存でも隣同士になる。
- 修正案　P-STATIONは候補と同じ隣接規則で列を分ける。4・9だけが抜ける場合、通常の番号が抜ける場合を両方試す。期待値も同じ区切りで計算し直す。他店に欠番規則を流用しない。

### 8　23時30分の新しい出典に確定前のグラフが付く

- **高／GAS・閲覧ページ／確認済み／中／新規**。確定時刻の規則そのものは正しく切り替わる。
- 場所　[database_android/tool/viewer_history_adapters.js:214](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/viewer_history_adapters.js#L214)、同:221、同:225、[database_android/tool/pscube_cloud_sync.gs:1818](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/pscube_cloud_sync.gs#L1818)、[database_android/web/pscube/data.mjs:563](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/data.mjs#L563)、[database/pscube_import.py:475](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/pscube_import.py#L475)。
- 22時の32点グラフ（終点Y=142）と23時30分の16点（終点Y=96）を用意。BB・RB・ART・G数・MYは同じ、画像ハッシュは別。GASの `vhPscube` の履歴合流をPC入力で呼ぶと、時刻と画像ハッシュは新しく、グラフは旧32点・終点142。通常の `pscubeCloudMerge` だけなら新しい96。ゼロ線111.5の上下が逆転する例。実際の差枚が逆転したことまでは確認していない。
- 修正案　点数の多いグラフを残すのは同じ画像と確認できる場合だけに限定する。出典の違う確定更新を先に判定し、同じ画像の間引き版では詳細な線が残ることも試す。

### 9　PCの別接続が保存した別日のイベントが消える

- **高／PC／確認済み／中／新規**。11月1日の🌈同時保存の決定とは別のデータ。
- 場所　[database/pscube_import.py:1259](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/pscube_import.py#L1259)、同:1275、同:1292、同:1380、同:1388、[database/event_calendar.py:558](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_calendar.py#L558)、[database/app.py:757](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/app.py#L757)。
- メモリ上の同じSQLiteを2接続で開いた。Aがイベント一覧を読んだ直後にBが12月14日分を保存し、保存成功を確認。Aが12月15日分を保存すると15日だけになった。`date_events` の読取直後に別接続の保存を挟んで順序を固定した。通常のアプリでこの重なりが起こる頻度は不明。
- 一覧を読んでから書くまでが1つの取引になっておらず、毎回全日を置き換える。修正案は読取前から書込取引を開始し、編集・共有受信・復元を同じ方式で合流すること。復元と共有受信の競合はコード上の推定。単一画面で連続保存した場合まで消えるとは言えない。

### 10　削除から同じミリ秒内の新着をメルヘン履歴が落とす

- **高／PC・GAS／確認済み／小／新規**。11月26日⑤のイベント時刻とは別の台記録。発生条件は狭い。
- 場所　[database/core.py:243](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/core.py#L243)、同:622、同:939、[database_android/tool/meruhen_cloud_sync.gs:397](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/meruhen_cloud_sync.gs#L397)、同:1400、[database_android/tool/viewer_history_adapters.js:68](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/viewer_history_adapters.js#L68)、同:80。
- 同じ秒の `.123100+09:00` に削除、`.123900+09:00` に同じ台を取得。PCの `_record_after_deletion` は真、GASの `meruhenValidRecord` を通る入力を `vhMergeMeruhen` に渡すと0台。`.123000` は両方で除外、`.124000` は両方で採用。GASが小数第3位までしか比べていない。
- PCの通常復元は削除印より1ミリ秒以上後にする保護がある。別の入力元などで近接時刻が届く場合に限定。修正案は削除印同士・台との両比較を小数6桁にそろえ、同一瞬間の時差表記も試す。

### 11　メルヘンで新着が0台だと対象外の日まで置き換える可能性

- **高／閲覧ページ／推定／小／新規**。11月26日①②の不正本文・手動分割とは別の、形式が正しい空配列の経路。
- 場所　[database_android/web/index.html:90](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/index.html#L90)、同:298、[database_android/lib/viewer_data.dart:655](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_data.dart#L655)、同:717、[database_android/lib/viewer_main.dart:319](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_main.dart#L319)、同:331、[database_android/test/viewer_merge_summary_test.dart:213](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/viewer_merge_summary_test.dart#L213)。
- 試験案　端末本文に7月1日と12月1日。より新しい本文の `records` は空で `history_days` は12月1日のみ。`prepareMerge` に渡し、12月1日は消えて7月1日は残ることを期待する。現在は空なら日付一覧を調べる前に新着を返す。要約からの合流も空の場合は本文処理に戻る。
- 通常の日別経路は [database_android/web/viewer_parts.mjs:243](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/viewer_parts.mjs#L243) と同:480 で過去の記録を先に合わせるため、実際にこの入力が届くかはわかりません。日別部品を使えない場合を含めて確認する。修正案は明示的な置換日だけを空にし、範囲不明なら保存を保留すること。全日を明示した正当な全削除の試験も必要。

### 12　同じイベントが候補と学習で別名になる

- **高／PC・閲覧ページ・共有カレンダー／確認済み／中／新規**。12月5日の表記統一（[AI_COLLABORATION.md:1259](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L1259)）が対象にした表示・候補以外の学習経路。
- 場所　[database/event_candidates.py:91](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L91)、同:673、同:1554、[database/event_learning.py:142](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_learning.py#L142)、同:269、同:277、同:295、同:305。
- 12月3日のイベントを前日に登録する条件で「すろせれ」「スロセレ」は候補側では同じ。学習側は `ev_raw:すろせれ` と `ev:slosele` に分かれた。「華ノ日」「華の日」も別のキーになる。開催履歴が別集計になり、同じ候補に対応する過去の開催が抜ける。
- 修正案　共通の正規化関数と正規化済みの照合語を使う。「の」をカタカナに変えた後で「華の日」と比較する失敗にも注意する。既存キーを再計算する範囲は別に決める。

### 13　確定更新が進捗に数えられず自動再開が打ち切られる

- **中／PC／確認済み／小／新規**。12月3日③の複数窓の書き出しとは別の進捗判定。
- 場所　[database/pscube_import.py:1436](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/pscube_import.py#L1436)、[database/site777_session.py:630](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/site777_session.py#L630)、同:1243、同:1525、同:1533、[database/tests/test_site777_session.py:991](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_site777_session.py#L991)、同:1394。
- 再開回数5で、23時20分の3000Gを同名・同番の23時30分の4500Gへ更新。実際のメモリDB保存と `Session.capture → _finish` を使い、画面・資料生成・通知は模擬。DBは4500G、表示は追加0台・保持0台、再開回数は5のまま。次の `capture_error` で「進まないため」と表示し、再開予約なし。
- 更新は `updated` に入るが、自窓の保存回数には `added` だけを加える。修正案はこの窓の確定更新も進捗に含め、更新台数も表示すること。別窓で済んだ台の読み飛ばし、同値の再送では回数を戻さない。3分・連続5回は維持する。

### 14　候補の履歴追記に一度失敗すると、同じ内容では再試行されない

- **中／PC／確認済み／中／新規**。12月5日に直した「内容が変わった版を残す」処理の別条件。
- 場所　[database/event_candidates.py:2118](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L2118)、同:2357、同:2365、同:2379、[database/tests/test_event_candidates.py:394](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_candidates.py#L394)、同:486。
- 保存先をメモリで代用し、架空の1日分について `_run_locked` を1分差で2回実行。初回の `_append_history` だけ書込エラーにした。本文と最終出力の印は保存され、2回目は同じ内容と判定。追記の呼出回数は合計1回で履歴は空。現在表示はできても、後で当時の版を確認できない。
- 修正案　本文の更新と履歴追記の完了を区別し、失敗した版と理由を残す。次回は重複判定を使って未記録だけを追記する。同期済み本文の再送は不要。

### 15　共有カレンダー手動公開の既定の取得先がない

- **中／CI／推定／小／新規**。公開は実行していない。
- 場所　[.github/workflows/publish_share.yml:9](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/.github/workflows/publish_share.yml#L9)、同:13、同:17、同:55、同:90、同:108。
- 既定は正本の `cloud/20261127-share-calendar-readability`。`git ls-remote --heads origin refs/heads/cloud/20261127-share-calendar-readability refs/heads/main` では main だけが返った。枝の不在は確認済み。既定値のままでは取得で止まる見込み。別の参照やタグで解決されるか、実行権限・設定の状態は未確認。
- 修正案　古い公開要約と一時ブランチを既定値から外し、両mainの包含を確認したコミットを明示する。公開せずに、指定コミットが取得できることと対象の表示を試す。全体ゲートと公開用ファイルの比較は維持する。

## 過去5回の指摘ごとの状況

「直った」は元の再現条件への対策が基準版に残っている、または運用対応が記録されているという意味。実機や配布版まで再試験したという意味は含まない。「未対応」には利用者が維持を選んだ仕様と部分対応を含め、理由を記した。元の条件でいったん直ってから戻ったと確認できた項目はない。同じ機能の別条件は新規に分類した。試験名・行番号は現存する確認箇所の例。今回の試験一式の再実行はなし。

### 11月1日

[元の初回・全体・追加の点検](DATABASE_REVIEW_20261101.md)と [11月5日の再確認](DATABASE_REVIEW_20261105.md#L116) を照合。

| 番号 | 元の指摘 | 状況 | 現在の根拠・試験 |
|---|---|---|---|
| 初1 | P’s CUBEの古い自動完了状態 | 直った | 手動保存の入口で解除。[database/tests/test_pscube_auto.py:740](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_pscube_auto.py#L740) |
| 初2 | 窓が閉じない原因 | 判断できない | [DATABASE_REVIEW_20261101.md:89](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/DATABASE_REVIEW_20261101.md#L89) に利用者による原因確認。現象の直接確認なし。運用終了 |
| 初3 | iPhoneの保存量・読込負荷 | 未対応 | 部分対応。B1切替・B5照合まで進行。[AI_COLLABORATION.md:25](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L25)、[VIEWER_DAY_STORE.md:282](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/VIEWER_DAY_STORE.md#L282)。実機の上限は不明 |
| 初4 | 店舗別候補の点検と評価を分離 | 直った | 店舗別は11月26日評価終了、入力版記録も終了。[AGENTS.md:36](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AGENTS.md#L36)。別計画の★の評価履歴は判断できない |
| A | 採点・翌日候補の共通入力試験 | 直った | [database/tests/test_scoring_parity.py:1](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_scoring_parity.py#L1) と [database_android/test/scoring_parity_test.dart:71](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/scoring_parity_test.dart#L71) が共通の期待値を参照 |
| B | メルヘン読取JSの二重管理 | 未対応 | 利用者判断で別実装を維持。[DATABASE_REVIEW_20261105.md:125](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/DATABASE_REVIEW_20261105.md#L125) |
| C | PCの試験が2か所 | 直った | tests に集約。[database_android/tool/check_before_build.sh:65](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/check_before_build.sh#L65) |
| D | READMEの自動取り込み説明 | 直った | [現行の案内](README.md)、[DATABASE_REVIEW_20261105.md:127](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/DATABASE_REVIEW_20261105.md#L127)。旧機能の利用判断は [AGENTS.md:58](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AGENTS.md#L58) を優先 |
| E | 共有記録の肥大 | 直った | 旬単位の分割と索引。[AI_COLLABORATION.md:6](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L6)、[database/tests/test_ai_collaboration_split.py:59](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_ai_collaboration_split.py#L59) |
| F | 一時物・残った作業ツリー | 直った | 旧報告の一時フォルダーと作業ツリーは整理済みの記録。[ADDITIONS_20261105.md:21](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/ADDITIONS_20261105.md#L21)。現在の全作業領域は棚卸しせず |
| G | 例外を黙って捨てる | 未対応 | 主な取り込み失敗はログ化。全経路の解消には至らず。今回14は別の履歴経路 |
| H | 大きなファイル | 未対応 | 一括分割しない決定。[DATABASE_REVIEW_20261105.md:131](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/DATABASE_REVIEW_20261105.md#L131) |
| 追加1 | 🌈の同時保存 | 未対応 | 仕様として維持。[DATABASE_REVIEW_20261101.md:327](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/DATABASE_REVIEW_20261101.md#L327) |
| 追加2 | この日に戻す処理の部分反映 | 未対応 | 利用者が見送り。同:327 |
| 追加3 | 壊れた設定を上書き | 直った | 原文退避と保存抑止。[database/tests/test_settings_and_backup_snapshot.py:37](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_settings_and_backup_snapshot.py#L37) |
| 追加4 | 手動バックアップの時点ずれ | 直った | 写しを使用。同試験:106。削除・取り消し直後など当初の範囲外は未判定 |

### 11月5日

[元の点検](DATABASE_REVIEW_20261105.md) と [当時の対応表](ADDITIONS_20261105.md#L5) に基づく。廃止した取得経路は状態だけ記載する。

| 番号 | 元の指摘 | 状況 | 現在の根拠・試験 |
|---|---|---|---|
| 高1 | 抜けた日の取り戻しが過去に延びる | 直った | 起点と範囲を固定。[database_android/lib/pscube_auto.dart:39](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/pscube_auto.dart#L39) |
| 高2 | GASの履歴方式取り違え | 直った | [database_android/tool/viewer_history_adapters.js:5](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/viewer_history_adapters.js#L5)、[database_android/tool/test_meruhen_cloud_sync.mjs:827](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_meruhen_cloud_sync.mjs#L827)。運用中の設定は未確認 |
| 高3 | PC取得日をAndroidで再取得 | 直った | [database_android/lib/app_controller.dart:1689](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/app_controller.dart#L1689) と [抜け判定試験](database_android/test/meruhen_gap_day_test.dart) |
| 中1 | Androidメルヘンの失敗記録 | 直った | [database_android/lib/web_import_page.dart:302](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/web_import_page.dart#L302) で記録 |
| 中2 | 結果通知の音 | 直った | [database_android/android/app/src/main/kotlin/com/keyan/database_android/MainActivity.kt:68](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/android/app/src/main/kotlin/com/keyan/database_android/MainActivity.kt#L68)。端末の通知設定は不明 |
| 中3 | CIの時間上限なし | 直った | [.github/workflows/regression.yml](.github/workflows/regression.yml) と [共有公開](.github/workflows/publish_share.yml) の各ジョブに45分 |
| 中4 | APK版番号だけの送信 | 直った | [AGENTS.md:112](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AGENTS.md#L112) でまとめる運用を明記。自動制限ではない |
| 中5 | P’s CUBE一覧の読み直し回数 | 未対応 | [ADDITIONS_20261105.md:16](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/ADDITIONS_20261105.md#L16) で保留、現在は取得を使わない |
| 中6 | ウィジェット再計算 | 直った | [database_android/lib/home_widget.dart:31](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/home_widget.dart#L31)、[database_android/lib/web_import_page.dart:388](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/web_import_page.dart#L388)、[試験](database_android/test/home_widget_test.dart) |
| 低1 | 通知拒否の記録 | 直った | [database_android/lib/capture_notice.dart:34](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/capture_notice.dart#L34) |
| 低2 | 当時の候補の期間説明 | 直った | [ADDITIONS_20261104.md:23](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/ADDITIONS_20261104.md#L23) で当時の候補と再計算を区別 |
| 低3 | 試験一時フォルダーの場所 | 未対応 | [database/tests/test_database.py:103](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_database.py#L103)。意図して維持。片付け失敗の再発は未確認 |
| 低4 | 作業ツリー2件 | 直った | [ADDITIONS_20261105.md:21](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/ADDITIONS_20261105.md#L21) に整理記録 |
| 低5 | 月途中の共有記録分割 | 直った | [AI_COLLABORATION.md:13](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L13) に11月の分割先。現在は旬単位 |

### 11月26日

[元の7件](DATABASE_REVIEW_20261126.md#L51)。分担用の同一指摘は重複して数えない。

| 番号 | 元の指摘 | 状況 | 現在の根拠・試験 |
|---|---|---|---|
| 1 | 見出し・単店ファイルで手動置換 | 直った | [database_android/lib/viewer_data.dart:342](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_data.dart#L342)、[database_android/test/viewer_history_guard_test.dart:59](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/viewer_history_guard_test.dart#L59)、同:84 |
| 2 | 読めない端末本文を空扱い | 直った | [database_android/lib/viewer_main.dart:319](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_main.dart#L319)、[database_android/lib/viewer_data.dart:552](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/viewer_data.dart#L552)、[database_android/test/viewer_history_guard_test.dart:132](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/viewer_history_guard_test.dart#L132)。今回11は新着側が空の例 |
| 3 | 途中で切れた資料を再利用 | 直った | [database/site777_session.py:915](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/site777_session.py#L915)、[database/tests/test_site777_session.py:112](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_site777_session.py#L112)、同:149 |
| 4 | 同時刻・同件数の別本文に旧差枚表 | 直った | 本文の識別子と対応。[database_android/test/calendar_day_net_switch_test.dart:74](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/calendar_day_net_switch_test.dart#L74)、[database_android/test/viewer_history_guard_test.dart:157](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/viewer_history_guard_test.dart#L157) |
| 5 | 同一ミリ秒内のイベント削除逆転 | 直った | [database/tests/test_event_calendar.py:47](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_calendar.py#L47)、[database_android/tool/test_meruhen_cloud_sync.mjs:932](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_meruhen_cloud_sync.mjs#L932)、[database_android/tool/test_pscube_data.mjs:186](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_pscube_data.mjs#L186)。今回10は台記録 |
| 6 | 台0件で予定・削除印が消える | 直った | [database/core.py:1515](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/core.py#L1515)、[database/tests/test_viewer_split_export.py:92](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_viewer_split_export.py#L92)、[database_android/tool/test_meruhen_cloud_sync.mjs:961](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_meruhen_cloud_sync.mjs#L961) |
| 7 | Android旧形式の巨大な先頭行 | 直った | [database_android/lib/backup_service.dart:271](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/backup_service.dart#L271)、同:311、[database_android/test/backup_integrity_test.dart:74](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/backup_integrity_test.dart#L74)、同:99、同:152 |

### 12月2日

[元の11件](DATABASE_REVIEW_20261202.md#L29)。複数の提案は分けて記載した。

| 番号 | 元の指摘 | 状況 | 現在の根拠・試験 |
|---|---|---|---|
| 1 | 23時30分以降の顔文字取りこぼし | 直った | 日付変更でも再判定。[database/tests/test_event_history.py:578](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_event_history.py#L578) |
| 2 | 幸町週表の早期確定・別理由の保留 | 直った | 当日を除き取り込み中は待機、理由別に通知。[AI_COLLABORATION.md:292](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L292)。旧週表の再生成は対象外 |
| 3 | 補充窓の架空ID | 直った | 台帳の実IDで双方向に参照。[database/tests/test_meruhen_review.py:58](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L58)、[database/tests/test_meruhen_bulk.py:261](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_bulk.py#L261) |
| 4 | 認証後の停止・完了不達・URL表記差 | 直った | [database/tests/test_meruhen_review.py:191](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L191)、同:215、[database/tests/test_meruhen_bulk.py:317](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_bulk.py#L317) |
| 5 | 起動途中の打ち切りと日次先行 | 直った | [database/tests/test_meruhen_review.py:286](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L286)、同:335、同:361 |
| 6 | 3時またぎ二重起動・選択日ずれ | 直った | 同試験:85、106、224。前夜残留分も12月3日②で対応 |
| 7 | GAS分割時の省略漏れ・版・イベントだけの日 | 直った | [database_android/tool/viewer_history_cloud.js:185](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/viewer_history_cloud.js#L185)、[database_android/tool/viewer_history_adapters.js:106](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/viewer_history_adapters.js#L106)、[database_android/tool/test_meruhen_cloud_sync.mjs:861](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_meruhen_cloud_sync.mjs#L861)、[AI_COLLABORATION.md:337](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L337) |
| 8 | 一括窓ごとの全書き出し | 直った | [database/tests/test_meruhen_review.py:114](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L114)、同:150。認証待ち先行出力は別条件 |
| 9 | 待機カードが残る | 直った | [database/site777_browser.py:338](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/site777_browser.py#L338)、[database/tests/test_site777_browser.py:150](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_site777_browser.py#L150)、[database_android/tool/test_site777_waiting_done.mjs:1](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_site777_waiting_done.mjs#L1)。[遅れた表示処理の試験](database_android/tool/test_site777_waiting_done.mjs)もある。実WebView2は未実行 |
| 10A | 狭い画面の固定列 | 未対応 | 現状維持の決定。[AI_COLLABORATION.md:468](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L468)、[database_android/lib/machine_sections.dart:454](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/machine_sections.dart#L454) |
| 10B | 履歴最下部にボタンが重なる | 直った | [database_android/lib/event_history.dart:956](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/event_history.dart#L956) でブラウザ表示時に下余白72。実機未確認 |
| 10C | B4比較窓の意味 | 直った | [database_android/web/storage_report.mjs:344](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/storage_report.mjs#L344) に窓内と表示。全件対照は [database_android/test/next_day_check_test.dart:88](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/test/next_day_check_test.dart#L88) |
| 11-1 | 全書き出しの集約 | 直った | 8と同じ。別の修正件数には数えない |
| 11-2 | サイトセブンの追加窓確認 | 直った | 後続の決定で確認を省略。[database/tests/test_site777_browser.py:334](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_site777_browser.py#L334) |
| 11-3 | 過去日バッジ・起動失敗枠 | 直った | [database/tests/test_meruhen_review.py:96](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L96)、同:224、[AI_COLLABORATION.md:317](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L317) |

### 12月3日

[元の5件と運用メモ](DATABASE_REVIEW_20261203.md#L20)。

| 番号 | 元の指摘 | 状況 | 現在の根拠・試験 |
|---|---|---|---|
| 1 | 認証待ちで出力・週表・日次が保留 | 未対応 | 部分対応。全残存窓が認証待ちで5分経過すると通知し、未出力分を先に出す。週表・日次は閉じるまで待つ設計。[AI_COLLABORATION.md:533](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L533)、[database/tests/test_meruhen_review.py:627](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L627)、同:643 |
| 2 | 前夜の営業日で補充 | 直った | [database/meruhen_bulk.py:236](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/meruhen_bulk.py#L236)、[database/tests/test_meruhen_review.py:403](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_meruhen_review.py#L403)、同:426、同:472。朝の扱いと正午の境界を区別 |
| 3 | サイトセブン複数窓の全出力重複 | 直った | 通し番号と引き継ぎ。[database/tests/test_site777_close_once.py:108](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_site777_close_once.py#L108)、同:213、同:293 |
| 4 | 書き出し一時ファイルの残留 | 直った | [database/tests/test_file_io_cleanup.py:31](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_file_io_cleanup.py#L31)、同:216。実Drive上の個別ファイルの削除状況は未確認 |
| 5 | 古いPC版のまま起動 | 直った | [database/tests/test_app_startup.py:260](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_app_startup.py#L260)、同:350。版を読めない場合は非表示 |
| 補足1 | 11月末の記録・認証文の未コミット | 直った | [文書整理のコミット](https://github.com/imakurudev-eng/database/commit/270dae8)、[AGENTS.md:53](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AGENTS.md#L53) |
| 補足2 | 11月記録が本体に残る | 直った | [AI_COLLABORATION.md:13](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/AI_COLLABORATION.md#L13) から3分割済み |

## 仕様の見直し提案

**「設置ちょうど3台機種」の直近3日合計を、機種で追うか台番号で追うか。** 新規の表示仕様の相談。PCが生成し閲覧ページ・共有カレンダーに渡す値。動作は確認済み、意図はわかりません。手間は表記だけなら小、集計変更なら中。

- [database/event_candidates.py:695](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L695)、同:793、同:805 は現機種の台番号で過去3日を足す。架空の現機種3台が当日それぞれ+100枚で、同じ番号の1台が前日に旧機種で−9,000枚だと、現機種の欄は−8,700枚。機種をそろえた場合は+300枚。
- 私の提案はまず「同じ台番号の直近3日合計（入替前を含む）」と示すこと。機種の傾向を見たいと決めた場合に限り、機種も一致する行に絞る。どちらが成績に有利かは検証していない。
- 取り込み間隔・500G未満除外・23時30分確定・P’s CUBEの取得終了・EXEとAPKの扱いは変更を勧めない。取り込み後の台の採点条件と取得条件を混同していない。

## 横断確認と試験の抜け

- **日付と将来情報**　通常候補の [database/core.py:2768](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/core.py#L2768) は入力日まで、[database_android/lib/scoring.dart:85](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/scoring.dart#L85) の参照は当日より前。日次の [database/daily_learning_runtime.py:497](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/daily_learning_runtime.py#L497) は対象前日まで、期間外の結果記録用の日はさらに古い。イベント候補の [database/event_candidates.py:1958](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/event_candidates.py#L1958) と同:1202 にも対象日・週表セルの境界がある。この範囲で翌日の台データの直接混入は見つからなかった。イベント名の入力時点は別で、指摘3を優先する。入力版記録の終了後に訂正された過去の行が、当時どう見えたかまでは判定できない。
- **試験の組み合わせ**　共通の採点試験と [database_android/tool/test_site777_import.mjs:152](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/test_site777_import.mjs#L152) の23時30分境界は残っている。弱いのは、実際に書き出す控えの形式、出典と機種名の違い、古い日を読み直している最中の採点、並行保存の順序。1〜8の例を優先して既存のPython・Dart・JS試験へ加える。候補の表示経路は [database_android/lib/event_candidates_card.dart:609](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/lib/event_candidates_card.dart#L609) と [share_viewer/event_candidates.mjs:144](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/share_viewer/event_candidates.mjs#L144)。出力の再現と画面上の実測は分けた。
- **閲覧ページのメモリ**　B5は日別計算と現在値の照合。[database_android/web/viewer_parts.mjs:480](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/viewer_parts.mjs#L480) では全履歴を配列化し、[database_android/web/index.html:125](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/index.html#L125) で文字列を作る。P-STATIONは [database_android/web/pscube/viewer_bridge.mjs:199](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/web/pscube/viewer_bridge.mjs#L199) と同:203 で更新前後に本文を読む。大きな履歴では計測候補だが、今回メモリ不足や端末終了を再現していない。過去の報告値を現在値として扱わない。
- **全体ゲート**　[database_android/tool/check_before_build.sh:67](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/check_before_build.sh#L67)、同:75、同:82、[database_android/tool/run_js_checks.mjs:23](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/run_js_checks.mjs#L23) でPC・Flutter・両ページの準備とJS試験を確認。`database/tests/smoke_*.py` は追跡対象18本。通常の `unittest discover` はこれらのファイル名を直接収集しない。特に [一括取り込み](database/tests/smoke_meruhen_bulk.py) と [待機カード](database/tests/smoke_site777_waiting_card.py) の実WebView2確認は、ゲートの成功だけからは判定できない。全件を自動化すべきという判断はしていない。
- **CIの重なり**　[.github/workflows/regression.yml:28](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/.github/workflows/regression.yml#L28)、同:52 のUbuntu・UTC全PC試験に、全体ゲートの [database_android/tool/check_before_build.sh:70](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database_android/tool/check_before_build.sh#L70) がUTC指定で実行する `test_event_calendar.py` が含まれる。基準版で試験メソッド定義31個。別ジョブのPython導入・環境変数とローカル単独実行の役割が違うため、完全に同条件とは判定できない。Windows・UTCとLinux・日本時間も別条件。削減・ジョブ変更の提案や分数・料金の見積もりは行わない。
- **文書変更**　[.github/workflows/regression.yml:9](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/.github/workflows/regression.yml#L9) と同:11 はMarkdownのみを除外。共有公開は手動。今回の報告書と追記本文を使う実行・試験・ビルド・公開処理は見つからなかった。[database/tests/test_ai_collaboration_split.py:29](https://github.com/imakurudev-eng/database/blob/23332ed82e344f6aed6b7b43dbefc71937f89fb2/database/tests/test_ai_collaboration_split.py#L29) は作った見本を使う。文書保存のためのゲート再実行は省略した。

## 読んだ資料・未読の資料

- 読んだ資料　[ルートの決まり](AGENTS.md)、[Android側の決まり](database_android/AGENTS.md)、過去5回の点検（各表のリンク）、[12月の共有記録](AI_COLLABORATION.md)、[開発時の確認](DEVELOPMENT_CHECKS.md)、[信頼性対策](RELIABILITY_HARDENING.md)、[閲覧ページの日別保存](VIEWER_DAY_STORE.md)、[イベント学習仕様](EVENT_LEARNING.md)、[11月5日の対応表](ADDITIONS_20261105.md)。
- 指定資料でファイル全体が未読のものはなし。長い資料は見出し・指摘・仕様・後続の対応・該当する試験記録を中心に照合した。**未読部分**は共有記録の全作業の逐語的な履歴、過去報告の再現用コード全行、関連の薄い手順や設計の細部。全資料を通読したとは扱わない。

## 調べなかった範囲

- 対象サイト、実Drive、稼働中のGoogleスクリプト、実データのDB・バックアップ・同期ファイルは開いていない。日次学習の記録DB全体と評価日前の前向き検証成績も未読。事例の実発生件数、既存記録の修復要否はわかりません。
- Android実機、iPhone、WebView2、公開ページ、実ブラウザの操作、通信断・実メモリ上限・実際の同時操作は未確認。アプリ起動、全体ゲート、公開、ビルド、GASの更新、同期、pushは行っていない。対象サイトのURLは保存形式の検査に文字列としてのみ使用。
- 通常採点・翌日候補は日付境界と共通試験を中心に確認。配点、精度、幸町のモデル再評価、画像から差枚を求める全画素の検算、全機種の表記対応、Androidの全復元経路は浅い確認にとどめた。最近の追加店舗、UIの見た目、利用終了した取得機能、未使用コードの全探索、保守目的の分割、実際のCI所要時間と契約情報も対象外。
- **自己点検**　再現した関数以外への波及は推定と区別し、過去の同一症状と新しい条件、データ取得と表示、学習本体とイベント別学習を切り分けた。既存の方針を変える判断は仕様欄に分けた。
