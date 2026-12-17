"""Conferência dos anexos de release com arquivos fictícios, sem rede."""
from pathlib import Path
import hashlib
import importlib.util
import json
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('verify_release_assets', ROOT / 'scripts/verify_release_assets.py')
assets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assets)


class ReleaseAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name) / 'dist'
        self.folder.mkdir()
        for name in sorted(assets.PUBLISHED - {'SHA256SUMS.txt'}):
            (self.folder / name).write_bytes(f'conteudo ficticio {name}'.encode())
        self.lock = Path(self.temp.name) / 'runtime-lock.json'
        entries = [{'name': name, 'url': 'https://example.invalid/' + name, 'sha256': self.digest(name).upper()}
                   for name in ('ffmpeg.exe', 'FFmpeg-build.txt', 'FFmpeg-LGPL-2.1.txt')]
        self.lock.write_text(json.dumps({'version': '0.0.0', 'files': entries}), encoding='utf-8')
        self.source_hash = self.digest(assets.FFMPEG_SOURCE)
        self.original_source_hash = assets.FFMPEG_SOURCE_SHA256
        assets.FFMPEG_SOURCE_SHA256 = self.source_hash
        self.write_sums(sorted(assets.SUMMED))

    def tearDown(self):
        assets.FFMPEG_SOURCE_SHA256 = self.original_source_hash
        self.temp.cleanup()

    def digest(self, name):
        return hashlib.sha256((self.folder / name).read_bytes()).hexdigest()

    def write_sums(self, names):
        lines = ''.join(f'{self.digest(name)}  {name}\r\n' for name in names)
        (self.folder / 'SHA256SUMS.txt').write_bytes(lines.encode('ascii'))

    def test_valid_assets_pass(self):
        self.assertEqual(assets.verify(self.folder, self.lock), [])

    def test_tampered_package_fails(self):
        (self.folder / 'Lume-Setup.exe').write_bytes(b'alterado')
        self.assertIn('Hash divergente de SHA256SUMS.txt: Lume-Setup.exe', assets.verify(self.folder, self.lock))

    def test_missing_file_fails(self):
        (self.folder / 'Lume-Windows-x64.msi').unlink()
        self.assertEqual(assets.verify(self.folder, self.lock), ['Arquivo ausente: Lume-Windows-x64.msi'])

    def test_sums_must_cover_every_package(self):
        self.write_sums(sorted(assets.SUMMED - {'Lume-Windows-x64.zip'}))
        self.assertTrue(any('deve listar exatamente' in error for error in assets.verify(self.folder, self.lock)))

    def test_runtime_lock_mismatch_fails(self):
        (self.folder / 'FFmpeg-build.txt').write_bytes(b'outro build')
        self.assertIn('Runtime diferente de runtime-lock.json: FFmpeg-build.txt', assets.verify(self.folder, self.lock))

    def test_malformed_sums_rejected(self):
        (self.folder / 'SHA256SUMS.txt').write_text('abc  ../fora.exe\n', encoding='ascii')
        with self.assertRaises(ValueError):
            assets.verify(self.folder, self.lock)


if __name__ == '__main__':
    unittest.main()
