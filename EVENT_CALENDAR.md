# イベントカレンダー（メルヘン2店舗）

決定日：2026-10-07。利用者「前日までにわかるから、カレンダーみたいなの用意しといて事前に入れておくとかするか」「全部にいれて、公開までしてね。とりあえず全部に差分を上書きしていくスタイルにして」。イベントの意味は `STORE_EVENTS.md`。

P’s CUBE のイベント（`database/PSCUBE_SYNC.md` の `date_events`）と同じ「入力時刻つき・新しい方が上書き・消した印を残す」方式を、メルヘンのイベントにも入れる。P’s CUBE 側は変えない。

## 形式（`date_events` の1件）

`{store, day, name, updated_at}`

- `store`：`nagamachiminami`・`saiwaichou`
- `day`：`YYYY-MM-DD`。記録の無い未来の日も入れられる。
- `name`：1〜60文字（前後の空白は除く）。`null` は「イベントを消した」印。印は残し、古いバックアップを読んでも消したイベントが戻らないようにする。
- `updated_at`：入力・変更・消した時刻（ISO 8601、時差つき）。同じ店舗・日付を続けて直したときは、前の時刻より必ず後にする。2026-10-07より前に付けたイベントには無い（「時刻不明」）。`name` が `null` の印には必ず付ける。

## キャラ誕生日（2026-10-18）

- 誕生日はイベント（`date_events`）へ保存せず、別ファイル `database_android/assets/character_birthdays.json` から読む。イベントの追加・編集・同期・削除の影響を受けない。PCは `event_calendar.load_character_birthdays`、AndroidとiPhoneの閲覧ページ（Flutterの共通イベントカレンダー）は `character_birthdays.dart`、共有ページ（`share_viewer/`）は `data.mjs` の `parseCharacterBirthdays` で、同じ規則で読む。共有ページは公開のとき `tool/stage_share_viewer.py` が同じアセットから `character_birthdays.json` を作って一緒に置く（版 `?v=` 付き、オフライン用にも保存。2026-10-18 利用者「足してほしかった」）。
- 元データは利用者提供の保存HTML（保存元：[スロカレ「誕生日一覧」](https://sulocale.sulopachinews.com/archives/209)）。利用者が指定した作品（カバネリ、ツインエンジェル、ウマ娘、バジリスク、番長、SAO、聖闘士星矢、青ブタ、リコリコ、とあるシリーズ、からくりサーカス、戦国乙女、RIO、炎炎ノ消防隊、攻殻機動隊、化物語、ヴァルヴレイヴ、東京リベンジャーズ、まどマギ、東京喰種、リゼロ、ゴッドイーター、シンフォギア、エウレカ、エヴァ、モンキーターン、大都技研の作品）の573件。同じ月日・名前の重複はまとめた。
  - 作品名は表示のため1つの表記にそろえた（例：Re：ゼロ・ゼロから始める異世界生活→Re:ゼロから始める異世界生活、ソードアートオンライン→ソードアート・オンライン、東京卍リベンジャーズ→東京リベンジャーズ、ツインエンジェル・快盗天使ツインエンジェル→ツインエンジェルシリーズ、エヴァンゲリオンシリーズ→エヴァンゲリオン、エウレカセブン→交響詩篇エウレカセブン、とある魔術の禁書目録→とあるシリーズ、大都技研オリキャラ等→大都技研（HEY！鏡・番長・政宗は機種名を残す））。
  - 大都技研の作品には、大都技研のキャラと明記された項目に加えて真打吉宗（天英院・大岡越前）を入れた（吉宗は大都技研でよいと利用者確認、2026-10-18）。リカード・ウェルキン（一覧の作品名が「Re:」なし）も入れた。
  - 柴大寿は一覧に7/24と12/15の両方があるが、利用者の指定で7/24だけにした。
  - 一覧に該当する項目が無かった作品：バジリスク、攻殻機動隊、戦国乙女（キャラ名でも見つからない。「戦国コレクション」は別作品）。番長はコパンダ1件、まどマギは鹿目まどか1件だけ。誕生日は推測で足していない（見つからない作品はこのままでよいと利用者確認、2026-10-18）。
- 月日で照合し、毎年の同じ日に出す。**2/29生まれは、うるう年は2/29に、それ以外の年は3/1に「名前（作品、2/29生まれ）」で出す**（2026-10-18 利用者指定）。
- 一覧（日付を押した画面）はすべて「名前（作品）」。日付マスにはイベント名と分けて「🎂」付きで示す。
  - PCのマスは「🎂先頭の名前（5文字まで）＋残りの人数」（例「🎂ラインハ…＋2」）。列は同じ幅にそろうので、名前を全部出すと1日の長い名前で月全体が横に広がった（4月で約2,300px）。
  - AndroidとiPhoneのマス、共有ページのマスは名前2人＋「ほか○名」を最大2行で、入りきらない分は「…」。共有ページの誕生日の文字は紫（差枚のプラス青・マイナス橙・勝率の灰と見分けるため）。
- 日付を押したとき：台データのある日は日別まとめに、台データの無い日は**今までどおりすぐイベント名の入力**に、その日のキャラ誕生日を一緒に出す（誕生日専用の画面は挟まない）。
  - 共有ページ（読むだけ）：台のある日は日別まとめ、HTMLの集計だけの日は勝率の内訳に誕生日を出す。台も集計も無い日でも、誕生日があれば押して「キャラ誕生日」のシートで全員を見られる。
- 誕生日ファイルが無い・壊れている・形が違うときは誕生日を出さないだけで、カレンダー・イベント入力・PCアプリの起動は止めない。

## スロット関連作品の誕生日追加（2026-11-13）

- 利用者「他にもスロットに出てくるキャラの誕生日追加できそうな人いたら追加しておいてね」。既存573件を保持し、公式サイトで誕生日を確認した19件を追加、合計592件。作品内の全キャラクターを網羅する追加ではない。
- 追加分には項目ごとの `source`（誕生日の出典URL）を付けた。先頭の `source` は従来573件の保存HTMLの出典として保持。表示側は従来どおり月・日・名前・作品だけを読む。
- スロット化の根拠：[サミー「パチスロ コードギアス 反逆のルルーシュ」発売](https://www.sammy.co.jp/japanese/news/2012/115.html)、[平和「Lパチスロガールズ＆パンツァー 最終章」発売](https://azcms.ir-service.net/DATA/6412/ir/12517012143999999999_b4f90371-3beb-400b-ab8c-29425964b816.pdf)。以下の誕生日はキャラクター本人の月日で、商品の発売日・上映日・担当声優の誕生日は採用しない。
- 同じ一覧を使うPC・Android・iPhone閲覧ページ・共有カレンダーが対象。PCは再起動後、配布済みAPK・公開中のWebは次のビルド／公開後に反映する。今回データを編集したことだけで公開済みとは扱わない。

| 作品 | キャラ | 月日 | 誕生日の公式出典 |
| --- | --- | --- | --- |
| コードギアス 反逆のルルーシュ | 紅月カレン | 3/29 | [公式サイト](https://geass.jp/news/archives/1639) |
| コードギアス 反逆のルルーシュ | 枢木スザク | 7/10 | [公式サイト](https://geass.jp/news/archives/1639) |
| コードギアス 反逆のルルーシュ | ルルーシュ・ランペルージ | 12/5 | [公式サイト](https://geass.jp/news/archives/1639) |
| ガールズ＆パンツァー | 角谷杏 | 1/1 | [公式サイト](https://girls-und-panzer-finale.jp/202412-article-1/) |
| ガールズ＆パンツァー | ケイ | 1/17 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-kei-20241213/) |
| ガールズ＆パンツァー | カチューシャ | 1/31 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-kachusya-20241220/) |
| ガールズ＆パンツァー | マリー | 4/20 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-mary-20250328/) |
| ガールズ＆パンツァー | 河嶋桃 | 5/5 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-momo-20250404/) |
| ガールズ＆パンツァー | 秋山優花里 | 6/6 | [公式サイト](https://girls-und-panzer-finale.jp/202505-article-1/) |
| ガールズ＆パンツァー | 武部沙織 | 6/22 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-saori-20250523/) |
| ガールズ＆パンツァー | 西住まほ | 7/1 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-maho-20250606/) |
| ガールズ＆パンツァー | 冷泉麻子 | 9/1 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-mako-20250801/) |
| ガールズ＆パンツァー | ダージリン | 9/17 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-darjilin-20250808/) |
| ガールズ＆パンツァー | アンチョビ | 9/23 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-anchovy-20250822/) |
| ガールズ＆パンツァー | 西住みほ | 10/23 | [公式サイト](https://girls-und-panzer-finale.jp/201210-article_21-html/) |
| ガールズ＆パンツァー | 島田愛里寿 | 10/24 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-arisu-20241004/) |
| ガールズ＆パンツァー | ミカ | 11/30 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-mika-20241101/) |
| ガールズ＆パンツァー | 西絹代 | 12/8 | [公式サイト](https://girls-und-panzer-finale.jp/goods/birthday-sweets-kinuyo-20241108/) |
| ガールズ＆パンツァー | 五十鈴華 | 12/16 | [公式サイト](https://girls-und-panzer-finale.jp/201811-article_9-html/) |

## 別題材の誕生日追加（2026-11-13、続き）

- 利用者「ほかのスロットになってる題材のキャラも検討してみてね」。前節までの592件を保持し、スロット化と誕生日を公式出典で確認できた別の5作品から18件を追加、合計610件。以下は確認できたキャラだけの追加で、作品内全員の一覧ではない。月日を確認できないキャラは推測で補わない。
- スロット化の公式根拠：
  - [冴えない彼女の育てかた（大都技研）](https://www.daitogiken.com/contents/product/slot/saenai/)
  - [マクロスF／Lパチスロ マクロスフロンティア4（SANKYO）](https://www.sankyo-fever.jp/products/machine_list/slb/)
  - [この素晴らしい世界に祝福を！（サミー）](https://www.sammy.co.jp/japanese/news/detail/?id=33)
  - [かぐや様は告らせたい（SANKYO）](https://www.sankyo-fever.jp/products/machine_list/sri/)
  - [STEINS;GATE（ユニバーサルエンターテインメント、2022年製品一覧）](https://www.universal-777.com/product/slot/2022/)
- 誕生日は下表の公式キャラクター紹介・公式誕生日企画・公式ゲーム内告知・公式ショートストーリーで確認。商品や企画の実施日だけからは推定しない。『このすば』の3件の出典は公式ゲーム『ファンタスティックデイズ』で誕生日と明記された月日。
- 『五等分の花嫁』は今回スロット化の公式根拠を確認できず保留（スロット化されていないと断定したものではない）。PC・Android・iPhone閲覧ページ・共有カレンダーの共通アセットへ追加する方式、公開済みWeb／配布済みAPKへの反映条件は前節と同じ。

| 作品 | キャラ | 月日 | 誕生日の公式出典 |
| --- | --- | --- | --- |
| 冴えない彼女の育てかた | 安芸倫也 | 12/18 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| 冴えない彼女の育てかた | 加藤恵 | 9/23 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| 冴えない彼女の育てかた | 澤村・スペンサー・英梨々 | 3/20 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| 冴えない彼女の育てかた | 霞ヶ丘詩羽 | 1/31 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| 冴えない彼女の育てかた | 波島出海 | 5/5 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| 冴えない彼女の育てかた | 氷堂美智留 | 12/18 | [公式サイト](https://www.saenai.tv/1st/sp/character/) |
| マクロスF | シェリル・ノーム | 11/23 | [公式サイト](https://macross.jp/contents/913866) |
| マクロスF | ランカ・リー | 4/29 | [公式サイト](https://macross.jp/contents/913866) |
| マクロスF | 早乙女アルト | 7/27 | [公式サイト](https://macross.jp/contents/967693) |
| この素晴らしい世界に祝福を！ | アクア | 8/1 | [公式サイト](https://static.konosubafd.jp/webview/news/detail/1627614454.html) |
| この素晴らしい世界に祝福を！ | めぐみん | 12/4 | [公式サイト](https://static.konosubafd.jp/webview/news/detail/1701140166.html) |
| この素晴らしい世界に祝福を！ | ダクネス | 4/6 | [公式サイト](https://static.konosubafd.jp/webview/news/detail/1585896469.html) |
| かぐや様は告らせたい | 四宮かぐや | 1/1 | [公式サイト](https://kaguya.love/news/?id=59588) |
| かぐや様は告らせたい | 藤原千花 | 3/3 | [公式サイト](https://kaguya.love/3rd/special/birth0303/) |
| かぐや様は告らせたい | 石上優 | 3/3 | [公式サイト](https://kaguya.love/3rd/special/birth0303/) |
| かぐや様は告らせたい | 伊井野ミコ | 5/5 | [公式サイト](https://kaguya.love/3rd/special/birth0505/) |
| STEINS;GATE | 岡部倫太郎 | 12/14 | [公式サイト](https://steinsgate.jp/elite/hooinkyoma/) |
| STEINS;GATE | 牧瀬紅莉栖 | 7/25 | [公式サイト](https://steinsgate.jp/elite/hooinkyoma/novel/5/) |

## パチンコ・スロット作品の誕生日追加（2026-11-30）

- 利用者「deepsearchし、スロットやぱちんこに出てくるについて、共有カレンダーのキャラの誕生日を追加した方がキャラがいないかを検討して下さい。あれば追加、公開を。デザインは今のままで統一。複数候補が出てきた場合は①②のようにわかるようにしてください」。前節までの610件はそのまま残し、25作品の254件を足して合計864件にした。作品の全員を集めた一覧ではない。公式に確かめられたキャラだけを足している。
- 採用の条件は2つ。①作品（またはメーカーのオリジナルキャラ）がパチンコかパチスロになっていることを、メーカー公式の機種ページか製品一覧で確かめた。②キャラ本人の月日を、公式のキャラ紹介・公式の誕生日企画・公式SNSの誕生日投稿で確かめた。商品の発売日、稼働日、声優の誕生日は使っていない。ファンwikiや攻略サイトにしか載っていない月日は足していない。
- **候補①②**：公式どうしで月日が食い違うキャラは、名前に①②を付けて両方の日に出す（表示の作りは変えていない）。
  - 皆城総士：①12/27（20周年特設サイト）、②11/23（THE BEYOND の公式キャラ紹介。転生後の総士の生年月日）。
  - 新見薫：①11/3、②4/18。どちらも『2202』の同じ公式ページにある。4/18 は次の行の桐生美影と同じ日なので、②は掲載ミスかもしれない（確かめていない）。
- **外したもの**：三島平八（出典が公式ではない記事）。芙蓉・リリエンソール・友奈と弥勒蓮華（ゲーム『ゆゆゆい』にしか出ない）。コードギアスのゲームオリジナルキャラと外伝のキャラ。
- **確かめ方に限りがあるもの**：
  - X（旧Twitter）の投稿は、検索結果に出た公式アカウントの投稿本文で月日を確かめた。対象はマクロス、コードギアス、シン・アスカ、SANYO、スロストの分。
  - SANKYOのPDFは、公式ドメインにあるページの題名で機種名を確かめた。
  - ストリートファイターの「キャラ図鑑」はサイトが閉じているので、Internet Archive の保存版で確かめた。
  - 鉄拳の誕生日は、英語版の『鉄拳8』公式サイトで確かめた。キャラ名は日本で使われている表記に置き換えた（日本語の公式ページは開けなかった）。
  - キャラごとに機種へ出てくるかまでは確かめていない（前節までと同じく作品単位）。
- 名前の表記：コードギアスは、公式の投稿にある短い呼び名を正式な名前に直した（例：扇→扇要）。アナライザーの公式表記は「2月1日生まれ（初起動日）」。徳川彦左衛門は2/29生まれなので、前の規則のとおりうるう年でない年は3/1に出す。
- 追加した項目には `source`（誕生日の出典）と `machine_source`（機種の出典）を付けた。表示する側は今までどおり月・日・名前・作品しか読まない。調べた記録（不採用・保留の理由を含む）は `ai_collaboration/birthday_research_20261130/` の research_A〜D.md にある。保留にしたものの例：エイリやん、たぬ吉、KOF（機種の公式出典が見つからない）。五等分の花嫁、To LOVEる、閃乱カグラ、咲-Saki-、進撃の巨人など（公式の誕生日が見つからない）。

| 作品 | キャラ | 月日 | 誕生日の出典 | 機種の出典 |
| --- | --- | --- | --- | --- |
| 機動戦士ガンダムSEED | キラ・ヤマト | 5/18 | [出典](https://www.sunrise-inc.co.jp/work/topics.php?id=21463) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20260610_2.pdf) |
| 機動戦士ガンダムSEED | カガリ・ユラ・アスハ | 5/18 | [出典](https://www.sunrise-inc.co.jp/work/topics.php?id=21463) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20260610_2.pdf) |
| 機動戦士ガンダムSEED | ラクス・クライン | 2/5 | [出典](https://www.sunrise-inc.co.jp/work/news.php?id=21233) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20260610_2.pdf) |
| 機動戦士ガンダムSEED | アスラン・ザラ | 10/29 | [出典](https://www.sunrise-inc.co.jp/work/topics.php?id=20201) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20260610_2.pdf) |
| 機動戦士ガンダムSEED | シン・アスカ | 9/1 | [出典](https://x.com/t_features/status/1830153638465167738) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20260610_2.pdf) |
| 機動戦士ガンダム | アムロ・レイ | 11/4 | [出典](https://www.gundam-base.net/news/82452.html) | [機種](https://www.bandainamcosevens.co.jp/product/pachinko/p%E3%83%95%E3%82%A3%E3%83%BC%E3%83%90%E3%83%BC%E6%A9%9F%E5%8B%95%E6%88%A6%E5%A3%AB%E3%82%AC%E3%83%B3%E3%83%80%E3%83%A0%E9%80%86%E8%A5%B2%E3%81%AE%E3%82%B7%E3%83%A3%E3%82%A2/) |
| 機動戦士ガンダム | シャア・アズナブル | 11/17 | [出典](https://www.gundam-base.net/news/82452.html) | [機種](https://www.bandainamcosevens.co.jp/product/pachinko/p%E3%83%95%E3%82%A3%E3%83%BC%E3%83%90%E3%83%BC%E6%A9%9F%E5%8B%95%E6%88%A6%E5%A3%AB%E3%82%AC%E3%83%B3%E3%83%80%E3%83%A0%E9%80%86%E8%A5%B2%E3%81%AE%E3%82%B7%E3%83%A3%E3%82%A2/) |
| マクロスΔ | フレイア・ヴィオン | 11/3 | [出典](https://x.com/macrossD/status/1852908565700214971) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | 美雲・ギンヌメール | 8/17 | [出典](https://x.com/macrossD/status/1692010482637701134) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | カナメ・バッカニア | 6/8 | [出典](https://x.com/macrossD/status/1931546728320446766) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | マキナ・中島 | 4/19 | [出典](https://x.com/macrossD/status/1383963561660059655) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | レイナ・プラウラー | 7/23 | [出典](https://x.com/macrossD/status/1815582618479440034) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | ハヤテ・インメルマン | 9/21 | [出典](https://x.com/macrossD/status/1307876879085387778) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | ミラージュ・ファリーナ・ジーナス | 2/11 | [出典](https://x.com/macrossD/status/1889147347642593676) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | メッサー・イーレフェルト | 12/14 | [出典](https://x.com/macrossD/status/2000038038295212179) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | アラド・メルダース | 1/10 | [出典](https://x.com/macrossD/status/2009822510536081513) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | キース・エアロ・ウィンダミア | 2/25 | [出典](https://x.com/macrossD/status/1894220781271265774) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | ボーグ・コンファールト | 4/7 | [出典](https://x.com/macrossD/status/2041350249013236052) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| マクロスΔ | ロイド・ブレーム | 12/30 | [出典](https://x.com/macrossD/status/2005836246547865607) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/tool/03/press_20210216.pdf) |
| 超時空要塞マクロス | 一条輝 | 11/4 | [出典](https://x.com/macrossD/status/1853270956632080865) | [機種](https://www.sankyo-fever.jp/collection/348/) |
| 超時空要塞マクロス | リン・ミンメイ | 10/10 | [出典](https://x.com/macrossD/status/1182155947436736519) | [機種](https://www.sankyo-fever.jp/collection/348/) |
| 超時空要塞マクロス | 早瀬未沙 | 3/3 | [出典](https://x.com/macrossD/status/1896395104447000799) | [機種](https://www.sankyo-fever.jp/collection/348/) |
| 蒼穹のファフナー | 真壁一騎 | 9/21 | [出典](https://fafner.jp/20th/20240921/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 皆城総士① | 12/27 | [出典](https://fafner.jp/20th/20241227/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 皆城総士② | 11/23 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 遠見真矢 | 11/11 | [出典](https://fafner.jp/20th/20241111/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 春日井甲洋 | 5/7 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 日野美羽 | 4/1 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 近藤剣司 | 12/7 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 西尾里奈 | 4/20 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 御門零央 | 8/10 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 鏑木彗 | 2/15 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 水鏡美三香 | 3/3 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 真壁史彦 | 6/2 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 溝口恭介 | 2/17 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | 遠見千鶴 | 1/6 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 蒼穹のファフナー | ルヴィ・カーマ | 11/23 | [出典](http://fafner-beyond.jp/character/) | [機種](https://www.sankyo-fever.co.jp/corporate/modify/IR/Timely/files/press_20261118.pdf) |
| 宇宙戦艦ヤマト | 古代進 | 7/7 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 森雪 | 12/24 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 島大介 | 8/15 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 真田志郎 | 2/11 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 徳川彦左衛門 | 2/29 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 南部康雄 | 7/28 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 相原義一 | 5/17 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 太田健二郎 | 7/20 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 加藤三郎 | 8/26 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 山本玲 | 6/13 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 斉藤始 | 1/1 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 永倉志織 | 5/23 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 加藤真琴 | 6/30 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 佐渡酒造 | 10/1 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | アナライザー | 2/1 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 西条未来 | 1/23 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 篠原弘樹 | 10/19 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 沢村翔 | 3/4 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 沖田十三 | 12/8 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 土方竜 | 5/5 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 山南修 | 4/4 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 藤堂早紀 | 11/14 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 新見薫① | 11/3 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 新見薫② | 4/18 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 山崎奨 | 9/9 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 桐生美影 | 4/18 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 星名透 | 9/23 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | 星名百合亜 | 1/10 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | クラウス・キーマン | 11/5 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | アベルト・デスラー | 3/19 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| 宇宙戦艦ヤマト | ヤーブ・スケルジ | 2/22 | [出典](https://www.yamato2202.net/character_mechanic/) | [機種](https://www.p-yamato2202-tyouhadou.jp/) |
| コードギアス 反逆のルルーシュ | コーネリア・リ・ブリタニア | 1/13 | [出典](https://x.com/geass_game/status/2010728483270607007) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | 天子 | 1/28 | [出典](https://x.com/GEASSPROJECT/status/2016164294493339825) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | ロイド・アスプルンド | 2/2 | [出典](https://x.com/geass_game/status/1753070723743060454) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | 扇要 | 3/18 | [出典](https://x.com/GEASSPROJECT/status/2033921298708275645) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | クロヴィス・ラ・ブリタニア | 4/1 | [出典](https://x.com/geass_game/status/2038994979561894154) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | オデュッセウス・ウ・ブリタニア | 5/16 | [出典](https://x.com/GEASSPROJECT/status/1923030623758811283) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | カノン・マルディーニ | 6/1 | [出典](https://x.com/GEASSPROJECT/status/1928828821643366449) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | シャリオ | 7/11 | [出典](https://x.com/geass_game/status/1943324343276310805) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | リヴァル・カルデモンド | 7/20 | [出典](https://x.com/GEASSPROJECT/status/1946585830551593121) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | ジェレミア・ゴットバルト | 8/2 | [出典](https://x.com/geass_game/status/1951296869818409242) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | ニーナ・アインシュタイン | 8/27 | [出典](https://x.com/geass_game/status/1960356571621322843) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | ドロテア・エルンスト | 9/17 | [出典](https://x.com/GEASSPROJECT/status/1967966715972923603) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | マリアンヌ・ヴィ・ブリタニア | 11/22 | [出典](https://x.com/geass_game/status/1991884311595769879) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| コードギアス 反逆のルルーシュ | シャムナ | 12/12 | [出典](https://x.com/geass_game/status/1999132061584724040) | [機種](https://www.bandainamcosevens.co.jp/product/pachislot/%E3%82%B9%E3%83%9E%E3%82%B9%E3%83%AD-%E3%82%B3%E3%83%BC%E3%83%89%E3%82%AE%E3%82%A2%E3%82%B9-%E5%8F%8D%E9%80%86%E3%81%AE%E3%83%AB%E3%83%AB%E3%83%BC%E3%82%B7%E3%83%A5%EF%BC%8F%E5%BE%A9%E6%B4%BB%E3%81%AE/) |
| ストライクウィッチーズ | 宮藤芳佳 | 8/18 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | 坂本美緒 | 8/26 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | リネット・ビショップ | 6/11 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | ペリーヌ・クロステルマン | 2/28 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | 服部静夏 | 8/18 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | ミーナ・ディートリンデ・ヴィルケ | 3/11 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | エーリカ・ハルトマン | 4/19 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | ゲルトルート・バルクホルン | 3/20 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | シャーロット・E・イェーガー | 2/13 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | フランチェスカ・ルッキーニ | 12/24 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | サーニャ・V・リトヴャク | 8/18 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| ストライクウィッチーズ | エイラ・イルマタル・ユーティライネン | 2/21 | [出典](https://w-witch.jp/strike_witches-rtb/character/) | [機種](https://www.oizumi.co.jp/machine/sw/index.html) |
| 結城友奈は勇者である | 結城友奈 | 3/21 | [出典](https://prtimes.jp/main/html/rd/p/000010267.000007006.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 東郷美森 | 4/8 | [出典](https://www.kadokawa.co.jp/topics/7585/) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 鷲尾須美 | 4/8 | [出典](https://www.kadokawa.co.jp/topics/7585/) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 弥勒夕海子 | 4/27 | [出典](https://prtimes.jp/main/html/rd/p/000010476.000007006.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 犬吠埼風 | 5/1 | [出典](https://prtimes.jp/main/html/rd/p/000010503.000007006.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 楠芽吹 | 5/9 | [出典](https://prtimes.jp/main/html/rd/p/000010505.000007006.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 藤森水都 | 7/7 | [出典](https://prtimes.jp/main/html/rd/p/000000106.000053906.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 古波蔵棗 | 7/20 | [出典](https://prtimes.jp/main/html/rd/p/000000112.000053906.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 加賀城雀 | 7/22 | [出典](https://prtimes.jp/main/html/rd/p/000000113.000053906.html) | [機種](https://www.daxel.co.jp/products/) |
| 結城友奈は勇者である | 乃木園子 | 8/30 | [出典](https://group.kadokawa.co.jp/information/promotional_topics/article-5709.html) | [機種](https://www.daxel.co.jp/products/) |
| サクラ大戦 | 大神一郎 | 1/3 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 真宮寺さくら | 7/28 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 神崎すみれ | 1/8 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | マリア・タチバナ | 6/19 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | アイリス | 7/5 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 李紅蘭 | 3/3 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 桐島カンナ | 9/7 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 米田一基 | 4/1 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 藤枝あやめ | 7/31 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 藤井かすみ | 4/14 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 榊原由里 | 5/20 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 高村椿 | 12/25 | [出典](https://sakura-taisen.com/characters/1/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | ソレッタ・織姫 | 7/7 | [出典](https://sakura-taisen.com/characters/2/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | レニ・ミルヒシュトラーセ | 12/24 | [出典](https://sakura-taisen.com/characters/2/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 藤枝かえで | 10/21 | [出典](https://sakura-taisen.com/characters/2/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | 加山雄一 | 11/11 | [出典](https://sakura-taisen.com/characters/2/) | [機種](https://www.sammy.co.jp/japanese/news/2017/658.html) |
| サクラ大戦 | エリカ・フォンティーヌ | 8/15 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | グリシーヌ・ブルーメール | 4/18 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | コクリコ | 10/10 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | ロベリア・カルリーニ | 11/13 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | 北大路花火 | 5/22 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | グラン・マ | 10/25 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | 迫水典通 | 1/28 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | メル・レゾン | 6/1 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | シー・カプリス | 2/4 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| サクラ大戦 | ジャン・レオ | 3/24 | [出典](https://sakura-taisen.com/characters/3/) | [機種](https://www.sammy.co.jp/japanese/products/pachislot/2012/) |
| 青春ブタ野郎シリーズ | 美東美織 | 3/3 | [出典](https://ao-buta.com/santa/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 青春ブタ野郎シリーズ | 岩見沢寧々 | 3/30 | [出典](https://ao-buta.com/dearfriend/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 青春ブタ野郎シリーズ | 広川卯月 | 4/30 | [出典](https://ao-buta.com/santa/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 青春ブタ野郎シリーズ | 姫路紗良 | 6/6 | [出典](https://ao-buta.com/santa/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 青春ブタ野郎シリーズ | 赤城郁実 | 8/11 | [出典](https://ao-buta.com/santa/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 青春ブタ野郎シリーズ | 梓川花楓 | 11/25 | [出典](https://ao-buta.com/santa/) | [機種](https://www.heiwanet.co.jp/products/pachislot/ssb1/) |
| 鉄拳 | アーマーキング | 1/17 | [出典](https://tekken.com/fighters/armor-king) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ザフィーナ | 2/7 | [出典](https://tekken.com/fighters/zafina) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | エディ・ゴルド | 2/20 | [出典](https://tekken.com/fighters/eddy-gordo) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | レオ | 3/5 | [出典](https://tekken.com/fighters/leo) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ポール・フェニックス | 4/3 | [出典](https://tekken.com/fighters/paul-phoenix) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | リン・シャオユウ | 4/7 | [出典](https://tekken.com/fighters/ling-xiaoyu) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | スティーブ・フォックス | 4/10 | [出典](https://tekken.com/fighters/steve-fox) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | フェン・ウェイ | 4/14 | [出典](https://tekken.com/fighters/feng-wei) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | クマ | 4/26 | [出典](https://tekken.com/fighters/kuma) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 吉光 | 4/29 | [出典](https://tekken.com/fighters/yoshimitsu) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | セルゲイ・ドラグノフ | 5/11 | [出典](https://tekken.com/fighters/sergei-dragunov) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | リロイ・スミス | 5/16 | [出典](https://tekken.com/fighters/leroy-smith) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | クラウディオ・セラフィーノ | 5/21 | [出典](https://tekken.com/fighters/claudio-serafino) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | キング | 5/26 | [出典](https://tekken.com/fighters/king) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ジャック-8 | 6/6 | [出典](https://tekken.com/fighters/jack-8) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ブライアン・フューリー | 6/8 | [出典](https://tekken.com/fighters/bryan-fury) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | アズセナ | 6/30 | [出典](https://tekken.com/fighters/azucena-milagros-ortiz-castillo) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | レイヴン | 7/11 | [出典](https://tekken.com/fighters/raven) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ファラン | 7/15 | [出典](https://tekken.com/fighters/hwoarang) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ニーナ・ウィリアムズ | 7/25 | [出典](https://tekken.com/fighters/nina-williams) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 風間仁 | 8/5 | [出典](https://tekken.com/fighters/jin-kazama) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | リー・チャオラン | 8/8 | [出典](https://tekken.com/fighters/lee-chaolan) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | マーシャル・ロウ | 9/10 | [出典](https://tekken.com/fighters/marshall-law) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 風間準 | 9/18 | [出典](https://tekken.com/fighters/jun-kazama) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ラース・アレクサンダーソン | 9/27 | [出典](https://tekken.com/fighters/lars-alexandersson) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 麗奈 | 10/13 | [出典](https://tekken.com/fighters/reina) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | パンダ | 10/28 | [出典](https://tekken.com/fighters/panda) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 三島一八 | 11/2 | [出典](https://tekken.com/fighters/kazuya-mishima) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | リリ | 11/11 | [出典](https://tekken.com/fighters/lili) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | シャヒーン | 11/19 | [出典](https://tekken.com/fighters/shaheen) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | ヴィクター・シュヴァリエ | 11/23 | [出典](https://tekken.com/fighters/victor-chevalier) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | アリサ・ボスコノビッチ | 11/30 | [出典](https://tekken.com/fighters/alisa-bosconovitch) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | リディア | 12/3 | [出典](https://tekken.com/fighters/lidia) | [機種](https://yamasa-next.co.jp/slots) |
| 鉄拳 | 風間飛鳥 | 12/5 | [出典](https://tekken.com/fighters/asuka-kazama) | [機種](https://yamasa-next.co.jp/slots) |
| ストリートファイター | ジュリ | 1/1 | [出典](https://game.capcom.com/cfn/sfv/column/130744?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 角谷 拳一 | 1/2 | [出典](https://game.capcom.com/cfn/sfv/column/131579?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | キャミィ | 1/6 | [出典](https://game.capcom.com/cfn/sfv/column/130450?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | カイリ | 1/14 | [出典](https://game.capcom.com/cfn/sfv/column/130867?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | マイク | 2/9 | [出典](https://game.capcom.com/cfn/sfv/column/100880?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ケン・マスターズ | 2/14 | [出典](https://game.capcom.com/cfn/sfv/column/130245?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | コーリン | 2/14 | [出典](https://game.capcom.com/cfn/sfv/column/130522?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ヘレン | 2/14 | [出典](https://game.capcom.com/cfn/sfv/column/130451?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 七瀬 | 2/19 | [出典](https://game.capcom.com/cfn/sfv/column/130871?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 春麗 | 3/1 | [出典](https://game.capcom.com/cfn/sfv/column/130247?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ゴロバチョフ | 3/2 | [出典](https://game.capcom.com/cfn/sfv/column/100916?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 李 | 3/3 | [出典](https://game.capcom.com/cfn/sfv/column/100883?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 元 | 3/10 | [出典](https://game.capcom.com/cfn/sfv/column/100884?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | アレン・スナイダー | 3/21 | [出典](https://game.capcom.com/cfn/sfv/column/130866?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 春日野つくし | 3/29 | [出典](https://game.capcom.com/cfn/sfv/column/131106?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ハヤテ | 4/5 | [出典](https://game.capcom.com/cfn/sfv/column/130872?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 激 | 5/5 | [出典](https://game.capcom.com/cfn/sfv/column/100872?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | アレックス | 5/15 | [出典](https://game.capcom.com/cfn/sfv/column/130740?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | レイコ | 5/20 | [出典](https://game.capcom.com/cfn/sfv/column/130401?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ザンギエフ | 6/1 | [出典](https://game.capcom.com/cfn/sfv/column/130248?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 銅昴 | 6/6 | [出典](https://game.capcom.com/cfn/sfv/column/100910?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ジェラルド・ゴルビー | 6/10 | [出典](https://game.capcom.com/cfn/sfv/column/131582?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | まこと | 7/1 | [出典](https://game.capcom.com/cfn/sfv/column/114497?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | シャオメイ | 7/1 | [出典](https://game.capcom.com/cfn/sfv/column/131118?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | サガット | 7/2 | [出典](https://game.capcom.com/cfn/sfv/column/100886?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | リュウ | 7/21 | [出典](https://game.capcom.com/cfn/sfv/column/130242?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | トム | 7/29 | [出典](https://game.capcom.com/cfn/sfv/column/100908?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ディビッド | 8/10 | [出典](https://game.capcom.com/cfn/sfv/column/130230?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ガイ | 8/12 | [出典](https://game.capcom.com/cfn/sfv/column/112553?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | バーディー | 8/22 | [出典](https://game.capcom.com/cfn/sfv/column/100881?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 源柳斎 真紀 | 8/28 | [出典](https://game.capcom.com/cfn/sfv/column/112552?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | エド | 9/3 | [出典](https://game.capcom.com/cfn/sfv/column/130188?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | バイソン | 9/4 | [出典](https://game.capcom.com/cfn/sfv/column/130743?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ヤン | 9/9 | [出典](https://game.capcom.com/cfn/sfv/column/112575?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ユン | 9/9 | [出典](https://game.capcom.com/cfn/sfv/column/112574?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | パトリシア | 9/14 | [出典](https://game.capcom.com/cfn/sfv/column/100909?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ほくと | 9/23 | [出典](https://game.capcom.com/cfn/sfv/column/130869?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ヴルカーノ・ロッソ | 10/12 | [出典](https://game.capcom.com/cfn/sfv/column/131096?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | リーフェン | 10/16 | [出典](https://game.capcom.com/cfn/sfv/column/130229?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | アベル | 11/5 | [出典](https://game.capcom.com/cfn/sfv/column/100915?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ジョー | 11/8 | [出典](https://game.capcom.com/cfn/sfv/column/100879?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | メナト | 11/12 | [出典](https://game.capcom.com/cfn/sfv/column/131971?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ホイメイ | 11/13 | [出典](https://game.capcom.com/cfn/sfv/column/131117?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 千歳ケイ | 11/14 | [出典](https://game.capcom.com/cfn/sfv/column/131093?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | メアリー | 12/3 | [出典](https://game.capcom.com/cfn/sfv/column/130400?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | いぶき | 12/6 | [出典](https://game.capcom.com/cfn/sfv/column/130742?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | ガイル | 12/23 | [出典](https://game.capcom.com/cfn/sfv/column/130741?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | 是空 | 12/29 | [出典](https://game.capcom.com/cfn/sfv/column/130581?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| ストリートファイター | イーグル | 12/31 | [出典](https://game.capcom.com/cfn/sfv/column/100882?lang=ja) | [機種](https://www.enterrise.co.jp/slot.php) |
| 海物語シリーズ | マリン | 8/1 | [出典](https://prtimes.jp/main/html/rd/p/000000034.000048010.html) | [機種](https://www.sanyobussan.co.jp/products/pk_bigsea5/) |
| 海物語シリーズ | ワリン | 7/20 | [出典](https://x.com/sanyobussan/status/1946714168310272008) | [機種](https://www.sanyobussan.co.jp/products/pk_bigsea5/) |
| 海物語シリーズ | ウリン | 8/8 | [出典](https://x.com/sanyobussan/status/1424143320213647362) | [機種](https://www.sanyobussan.co.jp/products/pk_bigsea5/) |
| 海物語シリーズ | サム | 7/13 | [出典](https://x.com/sanyobussan/status/1414721236202971136) | [機種](https://www.sanyobussan.co.jp/products/pk_bigsea5/) |
| 海物語シリーズ | クジラッキー | 12/12 | [出典](https://x.com/sanyobussan/status/1999283063449403736) | [機種](https://x.com/sanyobussan/status/1463326505958735873) |
| 大工の源さんシリーズ | 田村源三 | 10/10 | [出典](https://x.com/sanyobussan/status/1446973750369521666) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 桐島カンナ | 4/4 | [出典](https://x.com/sanyobussan/status/1510754020905811970) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten_black/) |
| 大工の源さんシリーズ | 神崎愛梨沙 | 11/11 | [出典](https://x.com/sanyobussan/status/1458570167902871553) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 鬼頭大龍 | 8/8 | [出典](https://x.com/sanyobussan/status/1424143566822064128) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 八波弾 | 8/8 | [出典](https://x.com/sanyobussan/status/1424143818408988673) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 刃渡ミカ | 7/7 | [出典](https://x.com/sanyobussan/status/1412546906438258698) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 十文字颯 | 7/7 | [出典](https://x.com/sanyobussan/status/1412547155038859265) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 一条凪 | 6/6 | [出典](https://x.com/sanyobussan/status/1401343082088603648) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 田村源六 | 6/6 | [出典](https://x.com/sanyobussan/status/1401343330307346437) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 田村源九郎 | 2/2 | [出典](https://x.com/sanyobussan/status/1488649036538138625) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten/) |
| 大工の源さんシリーズ | 百萬石嵐 | 5/5 | [出典](https://x.com/sanyobussan/status/1521988040448741376) | [機種](https://www.sanyobussan.co.jp/products/pk_daikunogensan_idaten_black/) |
| 清流物語シリーズ | なつき | 7/7 | [出典](https://x.com/sanyobussan/status/1544818483938017281) | [機種](https://www.sanyobussan.co.jp/products/pk_seiryu4/) |
| わんわんパラダイスシリーズ | ラブ | 11/1 | [出典](https://x.com/sanyobussan/status/1454953833075982342) | [機種](https://www.sanyobussan.co.jp/products/pk_wanpara_okawari/sp/love/) |
| 沖ドキ！シリーズ | 南野カナ | 8/14 | [出典](https://x.com/UniSlotStreet/status/1426015658391785474) | [機種](https://www.universal-777.com/product/slot/okidoki_duo_encore/) |
| 沖ドキ！シリーズ | 南野ハナ | 1/27 | [出典](https://x.com/UniSlotStreet/status/1353900471946121216) | [機種](https://www.universal-777.com/product/slot/okidoki_duo_encore/) |
| HANABIシリーズ | ビリー | 2/2 | [出典](https://x.com/UniSlotStreet/status/1356074796694515715) | [機種](https://www.universal-777.com/product/slot/hanabi_2026/) |
| HANABIシリーズ | 弥生 | 3/9 | [出典](https://x.com/UniSlotStreet/status/1368758373617868802) | [機種](https://www.universal-777.com/product/slot/hanabi_2026/) |
| ゲッターマウスシリーズ | ジロー | 2/6 | [出典](https://x.com/UniSlotStreet/status/1357524351738736642) | [機種](https://www.universal-777.com/product/slot/getter_2027/) |
| ゲッターマウスシリーズ | サブロー | 3/6 | [出典](https://x.com/UniSlotStreet/status/1367671206816677899) | [機種](https://www.universal-777.com/product/slot/getter_2027/) |
| アレックスシリーズ | アレックス | 4/1 | [出典](https://x.com/UniSlotStreet/status/1377093297466830848) | [機種](https://www.universal-777.com/product/slot/arexbright/) |
| やじきた道中記シリーズ | 怪堂天音 | 6/14 | [出典](https://x.com/UniSlotStreet/status/1403909998292439042) | [機種](https://www.universal-777.com/product/slot/yajikita_mairu/) |
| SANKYO パワフルシリーズ | 夢夢ちゃん | 6/6 | [出典](https://www.sankyo-fever.jp/research/71/) | [機種](https://www.sankyo-fever.jp/collection/520/) |
| SANKYO パワフルシリーズ | ジャムちゃん | 11/6 | [出典](https://www.sankyo-fever.jp/research/71/) | [機種](https://www.sankyo-fever.jp/research/56/) |
| SANKYO パワフルシリーズ | ナナちゃん | 7/7 | [出典](https://www.sankyo-fever.jp/research/71/) | [機種](https://www.sankyo-fever.jp/research/71/) |
| マジカルハロウィンシリーズ | ローズ | 4/8 | [出典](https://www.konami.com/amusement/psm/portal/magihallo/dl_wp_birthday2023.html) | [機種](https://www.konami.com/amusement/psm/slot/magihallo-bt/) |
| マジカルハロウィンシリーズ | アリス | 6/10 | [出典](https://www.konami.com/amusement/psm/portal/magihallo/dl_wp_birthday2023.html) | [機種](https://www.konami.com/amusement/psm/slot/magihallo-bt/) |
| マジカルハロウィンシリーズ | ノワール | 9/6 | [出典](https://www.konami.com/amusement/psm/portal/magihallo/dl_wp_birthday2023.html) | [機種](https://www.konami.com/amusement/psm/slot/magihallo-bt/) |
| マジカルハロウィンシリーズ | フロスト | 12/28 | [出典](https://www.konami.com/amusement/psm/portal/magihallo/dl_wp_birthday2023.html) | [機種](https://www.konami.com/amusement/psm/slot/magihallo-bt/) |
| マジカルハロウィンシリーズ | ルラ＆ルル | 2/8 | [出典](https://www.konami.com/amusement/psm/portal/magihallo/dl_wp_birthday2022.html) | [機種](https://www.konami.com/amusement/psm/slot/magihallo-bt/) |
| 1000ちゃんシリーズ | 1000ちゃん | 5/1 | [出典](https://1000chan.jp/news/news202105.html) | [機種](https://1000chan.jp/taikenkai/index.html) |

## 統合の規則（PC `core.merge_date_events`・Android `mergeDateEvents`・閲覧ページ共通）

同じ店舗・日付が両方にあるとき：

1. 両方に `updated_at` がある → 新しい方。同じ時刻なら読み込んだ方。
2. 片方だけにある → `updated_at` のある方（入力時刻のある新しい入力が、時刻不明の古い記録を上書きする）。
3. どちらにも無い → 手元を残す（従来どおり。名前が違えば「不一致」として数える）。

## 事前に入力したか

その日の **03:00（日本時間）より前** に `updated_at` があるイベントを「前日までに入力」とする（営業日は午前3時で切り替わる。前の営業日のうちに入力したもの。2026-10-26に2時から3時へ）。それ以外（当日以降の入力・時刻不明）は、カレンダーで名前の後ろに「＊」を付ける。

イベントは今も表示だけで、採点・翌日候補には使わない。将来イベントを予想の材料にするときは、「前日までに入力」のものだけを使う（その日の結果を見てから付けた名前を混ぜないため）。

## 画面（PC・Android・閲覧ページで同じ作り）

- 店舗を選び、月ごとのカレンダー（日〜土）を前月・次月で切り替える。各日に日付・イベント名・＊。今日の日に印。
- 日を押すと入力（今までの名前と既定の候補はプルダウン、自由記入、「イベントなしにする」）。
- 「期間でまとめて入力」：最初の日と最後の日を押して、その期間（62日まで）に同じ名前を付ける・消す。
- 下に「＊＝前日までに入力した記録がありません（当日以降の入力・時刻不明）」の説明。

## 端末の間の受け渡し

- **PC**：本体の「イベントカレンダー」。変えるたびに自動バックアップ（同期フォルダの `database-backup-auto.json`・閲覧用 `database-viewer.json`）へ入る。Android・閲覧ページで入れたイベントは「同期フォルダの最新を読み込む」などのバックアップ読み込みで取り込む。
- **Android**：本体の「イベントカレンダー」。端末に保存し、バックアップの書き出しに入る。PCのバックアップを読み込むと統合する。
- **閲覧ページ（iPhone）**：メルヘン表示中の「イベントカレンダー」。端末に保存する。Googleドライブの自動読み込み・バックアップの読み込みのときは、端末で入れたイベントと統合する（新しい方が残る）。「イベントを書き出す」で `database-backup-browser-events-YYYYMMDD-HHMMSS.json`（台の記録は空、イベントだけ）を作り、「ファイル」でドライブの `database共有` に保存すると、PCの「同期フォルダの最新を読み込む」・Androidの「バックアップを読み込む」で取り込める。

## P’s CUBE（PC版、2026-10-08）

利用者「PC版でのカレンダーとても使いやすかったですがP'sCUBE版も欲しいです」。P’s CUBEのイベント（`database/PSCUBE_SYNC.md` の `date_events`）は、もともと入力時刻つき・新しい方が残る・消した印を残す方式なので、形式と統合の規則は変えない。

- PC本体の「結果を見る」で店舗を「P’s CUBE（スロット）」にして「カレンダー」を押すと、同じ作りのカレンダー（`event_calendar.PscubeEvents`）が開く。先の日・期間でまとめての入力、「＊」の付け方はメルヘンと同じ。
- 保存は `PscubeStore.set_date_event_days`：店舗の全貸玉に同じ名前を付ける（従来の `set_date_event` と同じ）。名前の変わらない日は前の時刻のまま、何も無い日を「イベントなし」にしても消した印は作らない。保存のたびにP’s CUBEの自動バックアップ（閲覧用 `pscube-viewer-drive.json` を含む）を書く。
- カレンダーに出すのは日付ごとに名前のあるイベント（貸玉ごとのうち、いちばん新しい入力）。
- Android・閲覧ページのP’s CUBEにも、2026-10-08から同じカレンダーがある（下の「各日の差枚」）。その日の「イベント：…（編集）」も今までどおり使える。

## 共有カレンダー（2026-10-08）

利用者「カレンダーを共有にしちゃおう。スクリプト更新するよ」。iPhoneの閲覧ページで入れたイベントも、手で書き出さずにPCへ届くようにする。

- **共有ファイル**：Googleドライブの「database共有」フォルダの `database-events-shared.json`（メルヘン）・`pscube-events-shared.json`（P’s CUBE）。形式は `{format: "database-events", version: 1, kind: "meruhen"|"pscube", updated_at, events: [...]}`。`events` は各端末の `date_events` と同じ形（P’s CUBEは `rate` つき）で、入力時刻（`updated_at`）のあるものだけ。
- **書き込み**：閲覧ページがApps Script（`tool/viewer_drive_script.gs`）へPOSTする。スクリプトは同じ店舗・（貸玉・）日付を「入力時刻の新しい方、同じなら送られてきた方」で足し込む（各端末の統合と同じ規則）。同時の書き込みはスクリプトのロックで1つずつ。
- **合言葉なし**（利用者「合言葉いらないかな。めんどくさくなるだけだよ」）：スクリプトのURLを知っている人はイベントを書き込める。台の記録は書き換えられない。スクリプトは形式（店舗・日付・名前1〜60文字・入力時刻）と件数（5,000件まで）を検査し、合わないものは丸ごと受け付けない。URLは今までどおり人に教えない。
- **閲覧ページ**：イベントを保存するたびに、その端末にある入力時刻つきのイベントを全部送る（送れなかった分も次に送られる）。Driveの最新を読むときに共有ファイルも読み、新しい方を残して取り込む。
- **PC**：同期フォルダ（Google ドライブ for desktop）に届いた共有ファイルを、起動時・店舗や日付の切り替え時・カレンダーを開いたときに取り込む（新しい方が残る）。取り込んだイベントは次の保存で自動バックアップ・閲覧用ファイルにも入る。PCで入れたイベントは今までどおり閲覧用ファイルで閲覧ページへ届く。
- **Android**：Googleドライブへ直接つながらないので、今までどおりバックアップの読み込みで受け取る（PCのバックアップには共有ファイルから取り込んだ分も入る）。

## 各日の差枚・P’s CUBEのカレンダー（2026-10-08）

利用者「こういう大きいカレンダーいいよね。iPhoneブラウザ版でもこれがいい」「メルヘンの方でもこういうカレンダーにして日付、イベント、差枚が一覧で見れたら楽しいな」。選んだのは「店の合計差枚」「全部（PC・iPhoneブラウザ版・Android）」。

- **各日の差枚**：カレンダーの各日に、日付・イベント名・その店の**総差枚**を出す。プラスは青、マイナスは赤、0は灰色。記録の無い日・差枚が1台も無い日は何も出さない（0にしない）。
  - 数え方は「日別の差枚」（`daily_net_page.dailyNet`）と同じ：店舗・貸玉ごとに、差枚のある台だけを足す。数値異常（整備中の 88888888 など）の台は数えない。
  - メルヘンはグラフと最大持玉からの**推定差枚**（確定値ではない）。要確認（※）の台もほぼ毎日含むので、マスには※を付けず、下の説明に書く。P’s CUBEは元グラフの差枚。
  - PC（`event_calendar.meruhen_day_nets`・`pscube_day_nets`）は表示中の店・月の分だけ数え、窓を開いている間は覚えておく。グラフ画像は読まない。PCとAndroid・閲覧ページの数え方が同じことを、実データの複製（両店・9/30〜10/06の14日分）で照合済み（合計・台数とも一致）。
  - P’s CUBEのPCは店舗が1つ（全貸玉）なので、貸玉が複数ある日は貸玉ごとに1行ずつ出す（別の貸玉は足さない。2026-10-08時点の記録は20スロだけ）。
- **PCのマス**：差枚の色を出すため、日のボタンを枠つきのマス（押すとイベント入力、マウスを乗せると薄い青）に変えた。並び・大きさ・操作は同じ。
- **閲覧ページのP’s CUBE**：「イベントカレンダー」を追加（店舗・貸玉ごと）。先の日・期間にも入れられる（`setDateEventDays`：その店舗・貸玉の記録があればよく、その日の記録は要らない。名前の変わらない日は時刻を変えない）。保存すると共有カレンダーへ送る。
- **AndroidのP’s CUBE**：取り込み画面の「イベントカレンダー」（`PscubeStore.setDateEventDays`、記録のある全貸玉に同じ名前）。受け渡しは今までどおりP’s CUBEのバックアップ。
- P’s CUBEのイベントの入力時刻を画面でも使うようにした（以前は閲覧ページ・Androidの画面に渡すときに時刻を落としていた）。

## 日付を押したときのTOP10・強かった機種5選（2026-10-09）

利用者「カレンダーの日付をタップすると、その日のその店舗のTOP10と、強かった機種5選とかでるようにしてほしい。強かった機種＝回転数が多い」「androidはその機能なくてもいいな。iPhoneブラウザ版は必須で」。選択：TOP10は「差枚の多い順」、5選は「1台あたりの平均回転数」、台を押すと「その台の詳細を開く」。

- **対象**：iPhoneの閲覧ページ（メルヘン・P’s CUBE）とPC（メルヘン・P’s CUBE）。Androidアプリは入れない（日付を押すと今までどおりイベント名の入力）。
- **記録のある日**を押すと、その日・その店のまとめを開く。記録の無い日（先の日など）は今までどおりイベント名の入力。「期間でまとめて入力」中は今までどおり日を選ぶだけ。
- **まとめの中身**：イベント名（＊つき）と「イベントを編集」、総差枚（差枚がわかった台数／台数）、
  - **0回転・500回転未満の台数**（2026-10-21 利用者「0回転台など取得をしていない台もある。そのような台が何台あったかを書いてほしい」）：総差枚の台数の後ろに「40台が0回転。8台が500回転未満」と出す。0回転は500回転未満に含めない（1〜499回転）。0台の方は出さず、両方0台なら何も足さない。数値異常の台は数えない。iPhoneの閲覧ページ（`calendar_day_page.lowGamesNote`）と共有ページ（`data.mjs` の `lowGamesNote`）だけ。PCには入れていない（利用者が選んだ画面）。
  - **TOP10**：差枚の多い順の10台（メルヘンは推定差枚、※は要確認）。同じ差枚は回転数の多い方、次に台番号の小さい方。差枚がわからない台は入れない。
  - **強かった機種5選**：1台あたりの平均回転数の多い順（四捨五入）。2台以上ある機種だけ（1台だけの機種は、たまたまに左右されるため）。同じなら台数の多い方。
  - どちらも数値異常の台（整備中の 88888888 など）は数えない。
- **台を押すと**：閲覧ページは台の詳細。PCは「結果を見る」でその日・その機種を選び、「選んだ機種の結果を開く」と同じ結果を開く（P’s CUBEは閲覧ページを開く）。
- 数え方は Flutter `calendar_day_page.calendarDaySummary` と PC `event_calendar.day_summary` で同じ（同じ例の試験で確認）。P’s CUBEのPCで貸玉が複数ある日は、機種名の前に貸玉を付けて分ける。
- **PCは差枚・回転数ランキングTOP50**（2026-10-11 利用者「差枚ランキング、回転数ランキングTOP50を表示させ、そこにもチェックマークをつける」）：PCの日のまとめは「推定差枚TOP50」「回転数TOP50」をタブで切り替える（回転数は多い順、同じなら台番号の小さい方。差枚の無い台も入れる）。強かった機種5選はそのまま。メルヘンは左端の🌈の列を押すと確定が出た台の印を付け外しし、右端に「最終🌈」を出す（`RAINBOW.md`）。閲覧ページ・Androidは TOP10・5選のまま。PC `event_calendar.day_summary`（`DAY_TOP`）・`open_day_summary`、試験 `tests/test_event_calendar.py`・`tests/test_rainbow.py`。

## 閲覧専用の共有（お試し、2026-10-09）

利用者「このカレンダー読み取り専用で人と共有できる？」→「Aをつくるけど、既存のこのカレンダーや作業には全く影響がないものとして作ってほしい。クローンアプリみたいな感じ」「まああくまでお試しって感じでね。多分ドライブに差枚データあるからそこのファイルを読み取り専用で読み込ませれば行けるかなー」。

- 読むだけのApps Script `tool/viewer_drive_script_readonly.gs` を、自分用とは**別のプロジェクト**としてデプロイし、そのURLを相手に渡す。相手は今の閲覧ページの「Googleドライブの自動読み込み」に貼る。閲覧ページ・自分用スクリプト・PC・Androidのコードは変えていない。
- 返す中身は自分用の `doGet` と同じ（記録・P’s CUBE・共有カレンダー・更新の目印）。POSTは「閲覧専用です」と断り、Googleドライブに何も書かない。書き込み・ロックの部品を使わないので、求められる許可はドライブの参照だけ。**2026-10-11から🌈（確定が出た台の印）だけは書ける**（`RAINBOW.md`「共有ページから付ける」。ドライブの編集の許可が要る）。
- 相手が閲覧ページでイベントを入れても、相手の端末に残るだけ（共有への送信は「閲覧専用です」で失敗と表示）。自分のカレンダー・記録には届かない。編集ボタンは見えたまま（お試しのため隠していない）。
- やめるときは、閲覧専用プロジェクトのデプロイをアーカイブする。人ごとに別のデプロイ（別のURL）を作れば、1人ずつやめられる。
- 試験：`tool/test_viewer_drive_script_readonly.mjs`（自分用と同じ返事・POSTで何も書かない・書き込みの部品を使っていない）。

## 閲覧専用の共有ページ（お試し、2026-10-09）

利用者「じゃあ新しくこのスクリプトを組み込んだページを作ってほしいな。閲覧専用で私が使うものとは別のやつね。デザインはこれをベースに（Apple — Style Reference）」「このページには編集っていうボタンは必要なしね。店舗の切り替えのみ」「P’s CUBEって表記をこの読み取り専用で使うのはやめて、P-STATIONで統一してほしい」。

### 同じイベントの結果比較（2026-11-21）

カレンダーで日付を開き、イベント名を選ぶと、選んだ回を含む直近3回を機種ごとに横並びで表示する。イベント情報だけの日はカレンダーのマスから直接開く。比較対象は同じ店・貸玉で同じ登録名のイベント。長町南は月曜から日曜までの同名日を1回とし、他店は同じ名前が連続する期間を1回とする。

各回に台記録がある日数を出す。機種別のプラス台数には既存の勝ち負け判定を使い、平均差枚は差枚が分かる台の合計をその件数で割る。複数日の回は延べ台数を使う。推定差枚を使った平均には「推定含む」、記録がない機種・回は「—」を表示する。機種の選択欄で表を絞り込める。読み込み済みのイベントと台記録を使う。

### 基本機能

- **場所**：`share_viewer/`（`index.html`・`app.mjs`・`data.mjs`・`net.mjs`）。Flutterを使わない1枚のページ。自分用の閲覧ページ（database-viewer）・Android・PCのコードと保存は使わない・変えない。公開は別のリポジトリ（`tool/stage_share_viewer.py`）。
- **データ**：読むだけのスクリプト（`tool/viewer_drive_script_readonly.gs`）から、メルヘン・P’s CUBEの閲覧用ファイルと共有カレンダーの2ファイルを読む（GETだけ）。何も書き込まない（2026-10-11から🌈だけは押したときにPOSTする。`RAINBOW.md`）。端末に覚えるのは接続先（`database-share-script-id`）と選んだ店舗（`database-share-store`）だけで、自分用の閲覧ページの保存名（`database-viewer…`）とは重ならない。
- **読み方とメモリ（2026-12-25）**：利用者「メモリ処理も重くなってないか確認してね。クオリティを落とさないように気をつけて。」「処理法についてはdeepsearchし、最適な方法で。」。それまでは2店の全日分の本文と行を同時に持ってから画面用の記録に直していて、読む間だけメモリが大きく増えていた。**画面・数え方・端末の保存の形・検査は変えていない。** 調べたことと、採らなかった方法は `SHARED_CALENDAR_MEMORY_20261225.md`。
  - 端末の保存分もGoogleの部品も**1日ずつ**読む。本文を照合して行に直し、画面で使う小さな記録（`data.mjs` `dayRacks`）にしたら、元の本文と行を手放す（`viewer_parts_client.js` の `loadViewerDays`・`syncViewerDays`、同時に持つのは8日・8部品分まで）。
  - 「最新を読む」では、部品の顔ぶれが変わらない日は読み直さず、画面に出している記録をそのまま使う。ほかのタブが先に保存していたときと、開き直したときは、端末の本文を全部照合する。
  - 小さな記録に入れないのは、このページの表示に使わない2つだけ：P-STATIONの差枚を取ったときの控え（`net_capture`）と、グラフの基準線・最大・終点の高さ以外の項目。重複・競合の判定は、減らす前の全項目で済ませる。`meruhenRecords`・`pscubeRecords` に項目を足したら `dayRacks` の2つの一覧にも足す（`test_share_day_racks.mjs` が書き忘れを見つける）。
  - 使い回した日の🌈は、読んだときの値へ戻してから付け直す（`restoreRainbows`。戻さないと、共有から消えた印が残る）。
  - 古いスクリプトの全文と、旧形式の保存からの移行は、今までどおり全部を読んでから小さな記録にする。
  - 試験：`test_viewer_day_sync.mjs`（まとめて読む版と並べて、返す内容・端末に残る内容が同じ。途中の失敗・別のタブ・接続切れ）、`test_share_day_racks.mjs`（画面の計算が同じ）、`test_share_memory_browser.mjs`（実ブラウザで、読む間に持つ量・読む日・画面の中身）。
- **接続先**：ページにはスクリプトのURL・IDを書かない（公開リポジトリに載せない）。渡すリンクの `#s=<デプロイID>` で受け取り、覚えたあとアドレス欄から消す。リンクを貼り付けて開くこともできる。
- **画面**：店舗の切り替え（長町南・幸町・P-STATION）、月の切り替え、カレンダー（各日にイベント名・総差枚。10万枚以上は「+13.4万」）、日付を押すとその日の総差枚・差枚TOP50・強かった機種10選（並べ方はカレンダーの「日付を押したとき」と同じ）。編集のボタンは無い。
  - **差枚TOP50・強かった機種10選**（利用者 2026-10-10「差枚はTOP50まで見れるようにして、ゲーム数はTOP10まで。差枚TOP50のうち10こだけ折りたたまなくてもみれるようにしておいて、40個は折りたたまれるように。ゲーム数の方は普通に10個全部表示」）：差枚は50位までで、はじめの10位までは開いて見せ、11位からは「11〜50位を見る（40台）」で折りたたむ。強かった機種（1台あたりの平均回転数）は10位まで全部見せる。このページだけの変更で、自分用のカレンダー（Android・PC・database-viewer）はTOP10・5選のまま。
  - **台を押す→その機種の台一覧→台のデータ**（利用者「台をタップしたらその日のその機種の台一覧が表示されるようにして、台をタップしたらデータが見られるように」）：差枚TOP50の台を押すと、その日のその機種の台一覧（台番号の順、押した台に印、機種の総差枚・平均回転数）。強かった機種を押しても同じ台一覧。台一覧の台を押すと、その台のその日のデータ（差枚、回転数・BB・RB・BB確率・RB確率・合成確率、メルヘンは最大持玉・P-STATIONはMY）。同じシートの中で画面を重ね、「戻る」（Esc）で前の画面へ、開いていた折りたたみ・スクロール位置のまま戻る。グラフはこのページには出していない（数字だけ）。P’s CUBEはこのページでは「P-STATION」と表記する（データの名前は変えない）。
- **バラエティの回っていない台**（2026-10-11 利用者「この機能は共有で見るほうにも作ってもらいたい。ほぼ仕様同じでOK」）：カレンダーの上の「バラエティの回っていない台」ボタンからシートで開く。数え方は自分用の閲覧ページ（`database_android/lib/variety_idle.dart`）と同じ（その日1〜3台の機種の台で、選んだ日から前へ、記録のある日がどれも選んだゲーム数未満のまま、選んだ日数＝カレンダーの日数以上続いた台。店の記録の無い日は飛ばして期間に含める、入れ替え前の別機種は混ぜない、期間の長い順）。日付（記録のある日、既定は最新）・期間（3・5・7・10・14日以上、既定7）・ゲーム数（500〜3,000G未満、既定1,000）を選び、期間とゲーム数は端末に覚える（`database-share-idle-days`・`database-share-idle-games`）。台を押すとその台のデータ（日付のシートの台のデータと同じ画面）。試験は `tool/test_share_viewer.mjs`（閲覧ページと同じ例で同じ答え）と `tool/test_share_viewer_idle_browser.mjs`。
- **台データの無い日の勝率（保存したHTMLの分、2026-10-18）**：利用者「台のデータ入れると重くなってしまうので、共有カレンダーへのデータに…各日の勝率、何台中何台プラスで終わったかをそれだけを乗せて欲しい」「今回のHTML分ってことね」。
  - **元**：幸町の分析用JSON（`html_converter/data/other_analysis`・`normal_analysis`、2025-09-15〜2026-10-15の388日）。ノーマル用JSONの無い日（2026-08-01以降、69日）のジャグラー・ハナハナは、同じHTMLから取り込み済みのDBの記録（読むだけ）。PC `database/html_day_summary.py` が日ごとに台数・勝ち負けの分かる台数・プラスの台数だけを `database/data/html-day-summary.json` に書く（`python html_day_summary.py` で作り直す）。台の数値は出さず、分析用JSONを通常の記録へ取り込まない。
  - **数え方**：PC `core.rack_won` と同じ（ジャグラーオンラインの差枚があれば最優先、無ければグラフの終点がゼロ線より1ピクセルを超えて上ならプラス、大当たり0回はマイナス、未稼働・終わり方の分からない台は数えない）。取り込みの対象外（ブラックボード・沖ドキ・聖闘士星矢 海皇覚醒）と数値の異常な台は除く。DBに記録のある日で数え直すと、8/1・8/18・9/1は台数・勝ち・負けまで一致（後からDBへ記録を足した日だけ数台ずれる）。
  - **渡し方**：PCの閲覧用ファイル（`core.export_viewer`）の見出しに `day_summaries`（店・日・racks・judged・won）として載せる。読むだけのスクリプト・メルヘンの同期スクリプトは見出しをそのまま渡すので、スクリプトの変更は要らない。公開リポジトリ（database-share）には置かない（スクリプトのIDを知っている人だけが見られる今の範囲のまま）。ファイルが無ければ載せない。
  - **画面**：共有ページのカレンダーで、**その日に台データが無いときだけ**マスに「勝率○%」。押すとその日の勝率と「○台中○台プラス」（台の一覧は無い。日付送りは同じくHTMLの集計だけがある日）。台データのある日は今までどおりその日の台から（総差枚、または差枚の分かる台が半分に満たない日は勝率）。マスは狭い（320pxで1マス約35px）ので「○台中○台」は押した先に出す。自分用の閲覧ページ・Android・PCの画面は変えていない。
  - **Googleの同期（履歴モード）**：Drive側は日別分割の一覧 v2（`MERUHEN_HISTORY_VIEWER` true）で動いていて、一覧の見出しはイベントしか引き継いでいなかったため、`viewer_history_adapters.js` のメルヘンの `mergeHeader` で、PCの入力の `day_summaries` を引き継ぐようにした（Androidのバックアップでは前のまま。`node build_viewer_parts.mjs` で `meruhen_cloud_sync.gs` を作り直す）。Google側へは利用者が同期プロジェクトに貼り替える。
  - **月間・年間の勝率**（2026-10-18 利用者「月ごとに月間の勝率出すのと、年間でも見れるページつくっておいてね」）：カレンダーの月の見出しの下に「月間の勝率○%（○日・○台中○台プラス）」。ボタン「月別・年間の勝率」で、年ごとに年間の勝率と1〜12月の勝率（勝ち負けの分かる日がある月だけ）、年は ‹ › と選択欄で送る、月を押すとその月のカレンダーへ。数え方は日ごとにカレンダーと同じ元（台データ、無い日はHTMLの集計）の台数を足して割る（日の勝率の平均ではない）。`data.mjs` の `periodWinRate`・`yearWinRates`・`winRateYears`。店ごと（長町南・P-STATIONも台データの日だけで出る）。
  - **試験**：`database/tests/test_html_day_summary.py`（数え方・対象外・ノーマル用JSONの無い日はDB・ジャグラーオンライン優先・閲覧用ファイルに集計だけ・壊れた集計を捨てる）、`tool/test_meruhen_cloud_sync.mjs`（履歴の一覧へ集計を引き継ぐ・Android入力で消さない・PCの新しい出力に置き換える。直す前は失敗）、`tool/test_share_viewer.mjs`（`daySummaries`・`calendarDay`）、`tool/test_share_viewer_browser.mjs`（台データのある日には出さない・形のおかしい日を捨てる・マスとシート・日付送り、320/393/1280px）。
- **差枚もグラフも1台も無い日（2026-12-24）**：その日の勝ち負けは数えない（PC `core.day_results`・Android／閲覧ページ `dayOutcomesKnown`・共有ページ `dayWon` で同じ決まり）。分かるのが「大当たり0回＝マイナス」の台だけになり、実際の結果に関係なく「勝率0%」になるため。1台ごとの判定（`rack_won`）は変えない。グラフか差枚が1台でもある日も今までどおり。
  - **共有ページだけ**、差枚も勝率も出せない日は、マス・店舗比較・日の画面に平均回転数（「4,204G」）を出し、日の画面は差枚TOP50の代わりに回転数TOP50を出す（`gamesOnly`）。記録の無い日とは背景を分け、凡例はその月にそういう日があるときだけ出す。
- **スマホの「戻る」（2026-12-24、共有ページだけ）**：端末の「戻る」で、カレンダーごと閉じずに開いた画面を1つずつ戻す（`app.mjs` の `layers`）。画面を1つ開くごとに履歴を1段積み、画面の「閉じる」「戻る」・Escで閉じたときはその段を外す。何も開いていないときは今までどおり前のページへ。
- **カレンダーを上へ（2026-12-25、共有ページだけ。利用者が見本の画像で選択）**：並びは、見出し → 店のボタン → 「日次学習・採用中の候補」のボタン → 月間勝率・月間差枚の1行（`data-month-line`、下の「月間の集計」と同じ値）→ カレンダー → 道具のボタン → 店舗比較 → 月間の集計・ひとこと。候補のボタンは、最初の並び替えで「月間の集計」の欄へ下げたら利用者に「候補台が消えた？」と言われ、同じ日に店のボタンのすぐ下へ戻した。店舗比較や「月別・年間の勝率」で店・月を変えたときは、カレンダーの見える位置へ戻す（`showCalendarTop`）。試験は `test_share_viewer_insights_browser.mjs`・`test_share_viewer_back_browser.mjs`。
- **この日のまとめをコピー（2026-12-24、共有ページだけ）**：日の画面のボタンで、店・日付・イベント・総差枚・勝率・平均回転数・機種3つ・台5つを文にしてコピーする（`data.mjs` `dayShareText`）。採点と、接続先を含むリンクは入れない。
- 試験：`tool/test_share_viewer_back_browser.mjs`（3つとも、320/393px）、`tool/test_share_viewer.mjs`、`database/tests/test_win_rate.py`、`test/win_rate_test.dart`。
- **表示しない台**：幸町の聖闘士星矢 海皇覚醒（1279番台、稼働停止、2026-10-11）は、古い閲覧用ファイルに残っていても出さない（`isHiddenMachine`、PC `core.is_hidden_machine` と同じ）。
- **公開**：`tool/stage_share_viewer.py` が、読むファイルの参照に中身から作った版 `?v=` を付ける（iPhoneが前の版のプログラムを覚えたまま古い画面を出したため、2026-10-10）。
- **数え方**：推定差枚はPC・Androidと同じ規則をJSに移した（`net.mjs`）。実データの閲覧用ファイル15,004台で、PC（`core.meruhen_net_estimate_detail`）と値・※が全件一致。
- **デザイン**：利用者の指定したApple風の参照（白の面と #f5f5f7 の帯、28pxの角丸カード、影なし、#1d1d1f の文字、青 #0066cc・#0071e3 はリンクと小さな操作だけ、ラベルは #b64400）。差枚はプラス #0066cc・マイナス #b64400。
- **日付送り**（2026-10-12 利用者「全部に日付送りが欲しい」）：どの画面も上に固定した帯に「‹ 前の日・日付・次の日 ›」（`RAINBOW.md`「見やすさ・幸町は1台だけ・日付送り」）。
- **試験**：`tool/test_share_viewer.mjs`（推定差枚・TOP50と10選・イベント・表示）、`tool/test_share_viewer_browser.mjs`（320/393/1280px、GETだけ、自分用の保存に触れない、# を消す、P-STATIONの表記、11位からの折りたたみ、台一覧・台のデータ・戻る、ボタンの帯に表が透けない）。
- **アクセスの記録**（利用者「誰がアクセスしたかわかるように私だけで把握することって可能？」「記録していることは伝えなくていいよ」）：相手ごとにリンクへ呼び名を付ける（`#s=<デプロイID>&u=<呼び名>`、英数字と - _ だけ）。ページは呼び名を覚え、最初の読み込み（メルヘンの閲覧用ファイル）にだけ `?u=` を付ける。読むだけのスクリプトは `console.log('閲覧：<呼び名>')` を書くので、閲覧専用プロジェクトの「実行数」で、いつ・どのリンクで開かれたかを持ち主だけが見られる（Driveには書かない）。呼び名の無い読み込みは「名前なし」。分かるのは「どのリンクで開いたか」で、本人確認ではない（リンクを転送されれば元の呼び名で残る）。読み込みが再試行されると同じ呼び名が続けて残ることがある。

## 宮城県の店舗周年日（2026-12-28、共有ページ）

利用者「共有ページのカレンダーに宮城県内に存在するパチンコ店舗の各店舗の周年日をdeepsearchして誕生日と並列して記載してください」。まずは**共有ページ（`share_viewer/`）だけ**に表示し、データはキャラ誕生日と同じ配置（`database_android/assets/miyagi_store_anniversaries.json`）に置いて将来ほかの画面へ広げやすくした。

- **調査母集団と採用基準**：2026-12-28 時点で P-WORLD 宮城県に掲載されている現行営業 **132店舗** を全数確認し、閉店済み店舗は除外した。企業公式沿革・公式ニュース・店舗公式（ダイナム公式・P-WORLD公式告知等）を最優先し、公式に日付が出ない店舗は DMMぱちタウン基本情報・みんパチ・6確・取材記事・宮城周年まとめ各サイトの複数照合で裏付けが取れた日付だけを採用した。推測や月のみ判明（10店舗）・不明（20店舗）はカレンダーへ載せていない。全132店舗の根拠・訂正履歴は `ai_collaboration/miyagi_anniversaries_20261228/research_miyagi_132.md`。
- **収録件数**：**102店舗／104件**（複数候補①②の併記2店舗を含む）。
  - **スーパーメルヘンワールド幸町店**：① `4/27`（2019年・屋号変更）、② `11/3`（2011年・グランドオープン。いずれも公式沿革に記載）。
  - **ベガスベガス名掛丁店**：① `4/26`（2010年・グランドオープン。企業沿革・公式X引用・みんパチ・6確一致）、② `5/1`（一部まとめサイトで広く流通する別説）。
- **形式と読み方**：`database_android/assets/miyagi_store_anniversaries.json`（`entries` の各件は `month`・`day`・`name`・`city` と、判明分のみ `year`・`note`、出典 `source`）。イベント（`date_events`）とは別管理で、共有ページ公開時に `tool/stage_share_viewer.py` が `miyagi_store_anniversaries.json` を作って一緒に置く（版 `?v=` 付き、オフライン用にも保存）。`share_viewer/data.mjs` の `parseStoreAnniversaries` で読み、ファイルが無い・壊れている・形が違うときは周年日を出さないだけでカレンダー表示を止めない。
- **うるう日の扱い**：キャラ誕生日と同じく、2/29 の店舗（例：マルハン名取店 2008/2/29）はうるう年は 2/29 に、それ以外の年は 3/1 に「2/29」の注記付きで出す。
- **表示（誕生日と並列）**：
  - **カレンダーのマス**：誕生日の行（🎂、紫）のすぐ下に、周年日の行（🎉、深緑 `#0f6d5c`）を並べる。表記は誕生日と同じく最大2店舗＋「ほか○店」を最大2行（例：`🎉 スーパーメルヘンワールド幸町店・ベガビック1000仙台店`）。
  - **日付を押したシート**：台データのある日・HTMLの勝率集計だけの日・イベントだけの日（同じイベントの結果比較）・データが無い日のいずれでも、キャラ誕生日の枠と並列して「宮城県の店舗周年日（イベントとは別）」の枠で全店を表示する。各行は `店舗名（市区町村・○○周年／○○年〜・注記）` の形で、表示中の年が開店年より後のときは自動で「○周年」を出す。
  - **台データも集計もイベントも誕生日も無い日**：周年日だけがある日もカレンダーから押せて、詳細シートでその日の周年店舗を確認できる。
  - **凡例**：カレンダー下の凡例に「🎉＝宮城県の店舗周年日（イベントとは別。押すと詳細が見られる）」を追加。
- **試験**：`tool/test_share_viewer.mjs`（`parseStoreAnniversaries`・うるう日・周年数計算・マス短縮・壊れたJSONの無視）、`tool/test_share_android_entry.mjs`（公開物の一覧とJSON検証）、`tool/test_share_viewer_browser.mjs`（320/393/1280px での誕生日と並列表示・周年日のみの日のシート・HTMLエスケープ・404時のフォールバック）。

