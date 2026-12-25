# 共有カレンダーのメモリの DeepSearch と測定（2026-12-25、Claude）

利用者「メモリ処理も重くなってないか確認してね。クオリティを落とさないように気をつけて。」「処理法についてはdeepsearchし、最適な方法で。」。外部の資料（ブラウザのソース・公式文書・公開された不具合の報告）と、架空データでの測定を突き合わせて、直し方を決めた。作りは `EVENT_CALENDAR.md`「読み方とメモリ」、前後の数字と確認の表は `AI_COLLABORATION.md`「2026-12-25 朝 Claude（クラウド）」。

## 1. 結論

1. **読む間だけメモリが増えていた原因は、全日分の元の本文と行を同時に持つこと。** 解析そのものは重くない。1日ずつ「読む→照合→解析→小さな記録にする→元を捨てる」形にし、「最新を読む」では変わった日だけを差し替える。画面と計算は変えなくてよい。
2. **目安は、Linux の Chromium の描画プロセスの最大で600MB以下（合格線）、400MB以下（目標）。** 架空15.3万件で、直した版は 初めて読む 498MB（493〜604MB）・開く 374MB・最新を読む 176MB。直す前は 964・530・1,011MB。**余裕がいちばん少ないのは、初めて読むとき。**
3. **実機の iPhone では測っていない。** 600MB は、確認できた低いほうの上限 1,536MB の8割（警告が出る量）の半分という推定の線。

## 2. iPhone の上限と落ち方

| 確認できたこと | 出典 |
|---|---|
| iPhone 16・17世代は、1ページのプロセスが 2,048MB を超えた瞬間に終わる。搭載メモリが12GBの 17 Pro でも同じ | [Apple Developer Forums 823061](https://developer.apple.com/forums/thread/823061)、[transformers.js #1827](https://github.com/huggingface/transformers.js/issues/1827) |
| iPhone 14 Pro Max（6GB）は 1,536MB。超えてもすぐには終わらず、端末の空きが減ると終わる | [pooled #244](https://github.com/Nehanth/pooled/pull/244) |
| WebKit のソースの注釈も「1.5GB か 2GB、またはその端末の上限」 | [MemoryFootprintMonitor.cpp](https://github.com/WebKit/WebKit/blob/main/Source/WebKit/UIProcess/MemoryFootprintMonitor.cpp) |
| 上限の8割で OS が警告を出し、WebKit は掃除をする | [XNU memorystatus_notify.md](https://github.com/apple-oss-distributions/xnu/blob/main/doc/vm/memorystatus_notify.md) |
| 落ちると、予告なしに読み直しになる。続けて落ちると「問題が繰り返し起きました」で止まる | [WebPageProxy.cpp](https://github.com/WebKit/WebKit/blob/main/Source/WebKit/UIProcess/WebPageProxy.cpp) |
| 上限は前面でも裏でも同じ。裏のページは、端末の空きが減ると先に終わる | [AvailableMemory.cpp](https://github.com/WebKit/WebKit/blob/main/Source/WTF/wtf/AvailableMemory.cpp)、[XNU memorystatus.md](https://github.com/apple-oss-distributions/xnu/blob/main/doc/vm/memorystatus.md) |
| Android の Chrome は、JavaScript の上限が搭載メモリの4分の1（4GB機で1GB） | [V8 heap.cc](https://github.com/v8/v8/blob/main/src/heap/heap.cc) |

- 3GB の iPhone（SE 第2世代など）の値は見つからなかった。2017年の 840MB を仮に当て、実機で2倍にふくらむとみると、開く・最新を読むは収まり、初めて読むときだけ超える（推定）。

## 3. 方法の比較

| 方法 | 扱い | 理由 |
|---|---|---|
| 1日ずつ読んで小さな記録にし、元を捨てる | 採った | 単体の測定（15.2万件）で、全部ためる形より山が62〜76%低い。計算の時間も16〜21%短い |
| 更新は変わった日だけ差し替える | 採った | ふだんの更新で変わるのは1〜2日。変わらない日は、本文を読まずに画面の記録を使い回す |
| 同じ文字を1つだけ持つ・表示に使わない項目を持たない | 採った | 読み終えて持つ量が46→19MB |
| 2店を順番に読むだけ | 採らない | それだけでは山が下がらなかった |
| 列ごとの型付き配列に書き直す | 採らない | 追加で減るのは8〜21MBだけ。何百か所も書き直して表示を壊す危険に見合わない |
| 本文をバイト列・Blob で保存する | 採らない | 1日ずつ読めば差は数MB（推定）。保存の形の移し替えが要り、Blob は iOS 18.4 で読むと落ちる不具合があった（修正済み、[WebKit 292142](https://bugs.webkit.org/show_bug.cgi?id=292142)） |
| 別スレッド（Worker） | 採らない | iPhone では同じプロセスの中で動くので上限は広がらない（[WorkerThread.cpp](https://github.com/WebKit/WebKit/blob/main/Source/WebCore/workers/WorkerThread.cpp)）。記録を渡すたびに複製も要る |
| 通信の流し読み | 採らない | ふだんの通信は1〜2日分。照合（SHA-256）は流し込みに対応しない（[MDN digest](https://developer.mozilla.org/en-US/docs/Web/API/SubtleCrypto/digest)） |
| 端末の保存分を `getAll` で全件読む | 採らない | 全日分を一度に持つことになり、原因そのもの |
| 1日ごとに `setTimeout` で間を空ける | 採らない | 山はほとんど変わらない。照合のたびに画面へ順番が回るので、固まる時間は最長でも約0.1秒 |

- 記録が50万件を超えて足りなくなったら、「閉じている日だけ列で持ち、開いた日だけ記録に戻す」形が次の候補。グラフの3つの高さを記録の項目に平らに並べる直しは、減るのが数MB（推定）なので見送った。

## 4. 次に測る人へ

- **1回の測定で決めない。** 読む間の最大（`/proc/<番号>/status` の `VmHWM`）は、同じコードでも掃除の時期で大きく揺れる。前と後の版を、同じ実行の中で交互に5回以上測って中央値を見る。`/proc/<番号>/clear_refs` に `5` を書くと、最大をいまの値へ戻せる。
- **いちばん揺れないのは、JavaScript が使える上限（`--js-flags=--max-old-space-size=数字`）を絞って、最後まで終わるかを見る方法。** 型付き配列や画像はこの上限の外なので、そこへ移す直しの効果はこれだけで言わない。
- 残る量は、画面を外から触る道具（Playwright の `click` など）が最後の要素をつかんだままにすることがある。マウスを画面の外へ出し、掃除を3回ほどかけてから読む。
- Chromium 160 相当（V8 16.0）から、掃除の時期を決める式の既定が変わる。版が変わったら、基準の数字は取り直す。
- Linux の bun は iPhone の Safari と同じエンジンだが、描画と通信が入らず、山の大きさは iPhone と一致しない。前後の比だけを見る。
- iPhone で「勝手に読み直される」ときは、設定 → プライバシーとセキュリティ → 解析と改善 → 解析データ の `JetsamEvent_日時` に、メモリの使いすぎで終わった記録が残る（[Apple](https://developer.apple.com/documentation/xcode/acquiring-crash-reports-and-diagnostic-logs)）。
- 測り直す目安は、2店の記録の合計が約24万件に近づいたとき（12/17 時点は 152,796件、1日に約1,000件ずつ増える）。iPhone 側で、読み終えて持つ量が直す前と同じくらいに戻る（推定）。
- ふだんの見張りは `database_android/tool/test_share_memory_browser.mjs`。揺れる MB ではなく、同時に持つ日数・読む日数・1件あたりの大きさで合否を決める。
