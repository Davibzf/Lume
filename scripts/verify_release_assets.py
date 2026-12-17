"""Confere os anexos de release antes da publicação, sem rede.

Uso: python scripts/verify_release_assets.py PASTA_DOS_ANEXOS

Falha (código 1) se faltar arquivo, se SHA256SUMS.txt não listar exatamente
os pacotes esperados, se algum hash divergir ou se o runtime do FFmpeg não
corresponder a runtime-lock.json.
"""
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
FFMPEG_SOURCE = 'ffmpeg-8.0.1-source.tar.xz'
FFMPEG_SOURCE_SHA256 = '05ee0b03119b45c0bdb4df654b96802e909e0a752f72e4fe3794f487229e5a41'
SUMMED = {'Lume-Setup.exe', 'Lume-Windows-x64.msi', 'Lume-Windows-x64.zip', 'ffmpeg.exe', FFMPEG_SOURCE}
PUBLISHED = SUMMED | {'SHA256SUMS.txt', 'FFmpeg-build.txt', 'FFmpeg-LGPL-2.1.txt'}
LINE = re.compile(r'^([0-9a-f]{64})  ([^/\\]+)$')


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_sums(path):
    sums = {}
    for number, raw in enumerate(path.read_text(encoding='ascii').splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        match = LINE.match(line)
        if not match:
            raise ValueError(f'SHA256SUMS.txt: linha {number} fora do formato esperado.')
        digest, name = match.groups()
        if name in sums:
            raise ValueError(f'SHA256SUMS.txt: arquivo repetido: {name}')
        sums[name] = digest
    return sums


def verify(folder, lock_path=ROOT / 'runtime-lock.json'):
    folder = Path(folder)
    errors = []
    missing = sorted(name for name in PUBLISHED if not (folder / name).is_file())
    if missing:
        return [f'Arquivo ausente: {name}' for name in missing]
    sums = read_sums(folder / 'SHA256SUMS.txt')
    if set(sums) != SUMMED:
        errors.append(f'SHA256SUMS.txt deve listar exatamente: {", ".join(sorted(SUMMED))}')
    for name, expected in sorted(sums.items()):
        if name in SUMMED and sha256(folder / name) != expected:
            errors.append(f'Hash divergente de SHA256SUMS.txt: {name}')
    if sha256(folder / FFMPEG_SOURCE) != FFMPEG_SOURCE_SHA256:
        errors.append(f'Fonte do FFmpeg diferente da oficial fixada: {FFMPEG_SOURCE}')
    lock = json.loads(Path(lock_path).read_text(encoding='utf-8'))
    for entry in lock['files']:
        if sha256(folder / entry['name']) != entry['sha256'].lower():
            errors.append(f'Runtime diferente de runtime-lock.json: {entry["name"]}')
    return errors


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        errors = verify(argv[1])
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        errors = [str(error)]
    for error in errors:
        print(f'ERRO: {error}', file=sys.stderr)
    if errors:
        return 1
    print('Anexos conferidos: SHA256SUMS.txt, runtime-lock.json e fonte do FFmpeg.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
