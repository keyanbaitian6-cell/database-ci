import 'package:database_android/capture_flow.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('メルヘンの同じページ：日本語の機種名は%の形と元の文字の形を同じとみなし、別のページ・別の日は区別する', () {
    const base =
        'https://example.jp/standlist_slot?kind_code=21&machine_name=';
    const decoded = '${base}L ｽﾏｽﾛ化物語 KH&target_date=2026-10-01';
    final encoded =
        '$base${Uri.encodeComponent('L ｽﾏｽﾛ化物語 KH')}&target_date=2026-10-01';
    expect(meruhenSamePageUrl(decoded, encoded), isTrue);
    expect(meruhenSamePageUrl(encoded, encoded), isTrue);
    expect(
      meruhenSamePageUrl(decoded, decoded.replaceAll('化物語', '北斗')),
      isFalse,
    );
    expect(
      meruhenSamePageUrl(decoded, decoded.replaceAll('10-01', '10-02')),
      isFalse,
    );
    expect(
      meruhenSamePageUrl(
        '$decoded#database_day=2026-10-01',
        '$decoded#database_day=2026-10-02',
      ),
      isFalse,
    );
    expect(meruhenSamePageUrl(null, decoded), isFalse);
    expect(meruhenSamePageUrl(null, null), isTrue);
    expect(meruhenSamePageUrl('%E0%A4%A', '%E0%A4%A'), isTrue);
  });

  test('メルヘンの同じページ：値の中の符号化した区切り（%26 など）と本物の区切りは別（2026-12-17 点検 17）', () {
    const page = 'https://example.jp/standlist_slot?kind_code=21';
    expect(
      meruhenSamePageUrl('$page&n=A%26rack_no%3D2', '$page&n=A&rack_no=2'),
      isFalse,
    );
    expect(meruhenSamePageUrl('$page&n=A%23x', '$page&n=A#x'), isFalse);
    expect(meruhenSamePageUrl('$page&n=A%3Fx', '$page&n=A?x'), isFalse);
    expect(meruhenSamePageUrl('$page&n=100%25', '$page&n=100%'), isFalse);
    // 区切りの符号の大文字・小文字は同じ。日本語・末尾の空白・#以降の日付は今までどおり。
    expect(
      meruhenSamePageUrl('$page&n=A%26B%3d1', '$page&n=A%26B%3D1'),
      isTrue,
    );
    expect(
      meruhenSamePageUrl(
        '$page&machine_name=L ｽﾏｽﾛ化物語 KH ',
        '$page&machine_name=${Uri.encodeComponent('L ｽﾏｽﾛ化物語 KH ')}',
      ),
      isTrue,
    );
    expect(
      meruhenSamePageUrl(
        '$page#database_day=2026-10-01',
        '$page#database_day=2026-10-01',
      ),
      isTrue,
    );
  });

  test('処理の中から処理を呼んでも、いちばん外が終わるまで処理中のまま', () async {
    var changes = 0;
    final flow = CaptureFlow(onChanged: () => changes++);
    flow.ready(flow.page); // 最初のページは読み込み済みとする
    expect(flow.canCapture, isTrue);
    await flow.whileBusy(() async {
      expect(flow.busy, isTrue);
      await flow.whileBusy(() async {});
      expect(flow.busy, isTrue); // 内側が終わっても外側の途中
      expect(flow.canCapture, isFalse);
    });
    expect(flow.busy, isFalse);
    expect(flow.canCapture, isTrue);
    expect(changes, greaterThan(0));
  });

  test('失敗しても処理中が残らず、待っていた人に知らせる', () async {
    final flow = CaptureFlow();
    var idle = false;
    final waiting = Future<void>(() async {
      await Future<void>.delayed(Duration.zero);
      await flow.whenIdle();
      idle = true;
    });
    await expectLater(
      flow.whileBusy(() async {
        await Future<void>.delayed(const Duration(milliseconds: 10));
        throw StateError('x');
      }),
      throwsStateError,
    );
    await waiting;
    expect(idle, isTrue);
    expect(flow.busy, isFalse);
  });

  test('ページが変わると世代が進み、古い世代の完了・表示の整いは無視する', () {
    final flow = CaptureFlow();
    final first = flow.pageStarted('https://x/nagamachiminami/rack_info');
    expect(flow.pageFinished(first), isTrue);
    expect(flow.pageFinished(first), isFalse); // 2回目の完了は無視
    final second = flow.pageStarted('https://x/nagamachiminami/rack_info_kt');
    flow.ready(first);
    expect(flow.loading, isTrue); // 古いページの「整った」では外さない
    flow.ready(second);
    expect(flow.loading, isFalse);
  });

  test('時間切れでは待機表示だけを外し、準備できるまで取り込みを禁止する', () async {
    final flow = CaptureFlow();
    final page = flow.pageStarted('https://x/a');
    await flow.whileBusy(() async {
      flow.loadTimedOut(page);
      expect(flow.loading, isFalse);
    });
    flow.loadTimedOut(page);
    expect(flow.loading, isFalse);
    expect(flow.canCapture, isFalse);
    flow.ready(page);
    expect(flow.canCapture, isTrue);
    final next = flow.pageStarted('https://x/b');
    flow.ready(next);
    flow.loadTimedOut(page);
    expect(flow.canCapture, isTrue);
  });

  test('次のページでの知らせは1回だけ。次の機種へ進む予定は機種一覧を開くときだけ残る', () {
    final flow = CaptureFlow();
    flow.expectPage(notice: '次：12番台', advance: true);
    flow.pageStarted(
      'https://x/saiwaichou/rack_info_kt/?kind_code=21#database_next_machine=1',
    );
    expect(flow.takeAfterLoadNotice(), '次：12番台');
    expect(flow.takeAfterLoadNotice(), isNull);
    expect(flow.takeAdvance(), isTrue);
    expect(flow.takeAdvance(), isFalse);

    flow.expectPage(advance: true);
    flow.pageStarted('https://x/saiwaichou/rack_info/?rack_no=3');
    expect(flow.takeAdvance(), isFalse); // 別のページへ移ったら取りやめ
  });
}
