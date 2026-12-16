"""tools/prepare_google_updates.py：照合用の SHA-256 が、書いたファイルのバイト列と一致すること（2026-12-17 点検 18）。"""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def load():
    spec = importlib.util.spec_from_file_location('prepare_google_updates', ROOT / 'tools' / 'prepare_google_updates.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PrepareGoogleUpdatesTests(unittest.TestCase):
    def test_manifest_hash_matches_the_written_bytes(self):
        module = load()
        with tempfile.TemporaryDirectory() as tmp:
            existing, output = Path(tmp) / 'existing', Path(tmp) / 'out'
            existing.mkdir()
            for name in module.FILES:
                shutil.copyfile(ROOT / 'database_android' / 'tool' / name, existing / name)
            module.prepare(existing, output)
            manifest = json.loads((output / '内容照合.json').read_text(encoding='utf-8'))
            self.assertEqual(set(manifest), set(module.FILES))
            for name in module.FILES:
                with self.subTest(name=name):
                    data = (output / name).read_bytes()
                    self.assertEqual(manifest[name]['sha256'], hashlib.sha256(data).hexdigest())
                    self.assertNotIn(b'\r\n', data, 'Windows でも改行を変えない')


if __name__ == '__main__':
    unittest.main()
