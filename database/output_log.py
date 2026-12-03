"""PCの書き出し1回を、完了した成果物の容量とともにローカルへ記録する。"""
import json
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from time import perf_counter

import error_log


FILE_NAME = 'output-runs.jsonl'
MAX_BYTES = 512 * 1024


class OutputMetrics:
    def __init__(self):
        self.stages = {}
        self.results = {}
        self.full_backup_completed = False

    @contextmanager
    def stage(self, name):
        stage = self.stages.setdefault(name, {'seconds': 0, 'local_bytes': 0, 'shared_bytes': 0})
        started = perf_counter()

        def written(path, *, shared=False):
            if path is None:
                return
            try:
                size = Path(path).stat().st_size
            except OSError:
                return
            stage['shared_bytes' if shared else 'local_bytes'] += size

        try:
            yield written
        finally:
            stage['seconds'] += perf_counter() - started


@contextmanager
def record_output(data_dir, reasons):
    metrics = OutputMetrics()
    started = perf_counter()
    at = datetime.now().astimezone().isoformat(timespec='seconds')
    failed = False
    try:
        yield metrics
    except Exception:
        failed = True
        raise
    finally:
        if metrics.stages or failed:
            for stage in metrics.stages.values():
                stage['seconds'] = round(stage['seconds'], 3)
            _append(data_dir, dict(at=at, reasons=list(reasons), seconds=round(perf_counter() - started, 3),
                                   failed=failed or 'failed' in metrics.results.values(),
                                   results=metrics.results, stages=metrics.stages))


def _append(data_dir, entry):
    from backup_status import output_lock

    path = Path(data_dir) / FILE_NAME
    line = json.dumps(entry, ensure_ascii=False, separators=(',', ':')) + '\n'
    try:
        # PC本体と取り込み窓は別プロセス。追記と世代交代を同じ鍵で守る。
        with output_lock(data_dir, 'output-log', timeout=2):
            if path.is_file() and path.stat().st_size + len(line.encode('utf-8')) > MAX_BYTES:
                path.replace(path.with_name(FILE_NAME + '.1'))
            with path.open('a', encoding='utf-8', newline='\n') as handle:
                handle.write(line)
    except OSError as error:
        error_log.record(data_dir, 'output_log.append', error)
