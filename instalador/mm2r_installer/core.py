"""Confere a ROM japonesa, aplica a tradução e entrega o jogo só depois de reler e conferir o resultado."""
from hashlib import sha256
import json
from os import fstat, fsync, replace
from pathlib import Path
from shutil import copyfile, copytree, disk_usage
from stat import S_IREAD, S_IWRITE
from time import strftime

from . import melonds, windows
from .pacote import MANIFEST_SHA256
from .patch import BLOCK, apply, fingerprint, noop

MANIFEST = 'manifesto.json'
FOLDER = 'Metal Max 2 Reloaded PT-BR'
GAME = 'Metal Max 2 Reloaded PT-BR.nds'
ICON = 'Metal Max 2 Reloaded.ico'
ASSETS = Path(__file__).resolve().parent / 'assets'
LABEL = 'ROM japonesa original'
EXTENSIONS = ('.nds',)
GAME_CODE = b'TMXJ'
MAX_SIZE = 256 << 20                                         # maior que qualquer cartucho do console: não vale a pena ler
RELEASES = {                                                 # jogos já publicados -> versão da tradução; a atual também entra
    '5030aaa8141c6a71e5ef400698d018fd604f9a2423358f26df5a0cce0c82bb8e': '1.0.0 (28/12/2026)',    # nomes grandes demais no teletransporte; trocada sem mudar o número
    '9a4d92eb3f20d58f29aae080def1f3501c45a52e48c05740121ef1d199847057': '1.0.0',
}
CURRENT, UNKNOWN, UNREADABLE = 'atual', 'desconhecido', 'ilegível'    # respostas de inspect(), além do número de uma versão anterior
METAL_DREAMERS = {                                           # tradução inglesa da equipe Metal Dreamers, 69.011.968 bytes
    'ec19e439fa3734a4cc9ef7defb2c7298e39e4f5525ae426e62a8342866c18047': '',
}
METAL_DREAMERS_TEXT = (
    'Esta é a ROM com a tradução em inglês da equipe Metal Dreamers. O patch não pode ser aplicado nela: a nossa tradução foi '
    'feita sobre a versão japonesa, e a tradução em inglês é propriedade da equipe Metal Dreamers. Selecione a ROM japonesa original.')
MISSING = 'Os recursos da tradução estão ausentes. Obtenha novamente o instalador completo.'
OTHER_GAME = 'O jogo nessa pasta não é uma versão conhecida da tradução ou foi modificado. Escolha uma pasta nova.'
BUSY_GAME = 'Não foi possível ler o jogo dessa pasta. Feche os programas que o estejam usando e escolha a pasta de novo.'
CHANGED = 'Os recursos da tradução estão incompletos ou foram modificados. Obtenha novamente o instalador.'


class Cancelled(Exception):
    pass


class KnownROM(ValueError):
    """ROM reconhecida e recusada de propósito; a interface pode mostrar o aviso com destaque."""


def read_package(folder, expected=MANIFEST_SHA256):
    """Lê e confere o manifesto e o patch: (manifesto, bytes do patch)."""
    try:
        raw = (folder / MANIFEST).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(CHANGED)
        manifest = json.loads(raw)
        delta = (folder / manifest['patch']['nome']).read_bytes()
    except OSError as exc:
        raise ValueError(MISSING) from exc
    if sha256(delta).hexdigest() != manifest['patch']['sha256']:
        raise ValueError(CHANGED)
    return manifest, delta


def inspect(folder, manifest, check=noop, progress=noop):
    """O jogo que já está na pasta: None, CURRENT, UNKNOWN, UNREADABLE ou o número da versão anterior, que dá para atualizar."""
    game = folder / GAME
    if not game.is_file():
        return None
    try:
        with game.open('rb') as file:
            size = file.seek(0, 2)
            file.seek(0)
            digest = fingerprint(file, check, lambda done: progress(done, size))[0] if size <= MAX_SIZE else ''
    except OSError:
        return UNREADABLE
    return CURRENT if digest == manifest['traduzida']['sha256'] else RELEASES.get(digest, UNKNOWN)


def stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def explain(header, size, digest, manifest):
    """Mensagem para uma ROM que não é a original japonesa."""
    if digest == manifest['traduzida']['sha256'] or digest in RELEASES:
        return 'Esta ROM já está com esta tradução. Selecione o cartucho japonês original.'
    if header[12:16] == GAME_CODE:
        if size < manifest['original']['bytes']:
            return ('É Metal Max 2 Reloaded, mas o arquivo está menor que o original: foi cortado, está incompleto ou já foi traduzido. '
                    'Use a ROM japonesa original, sem alterações.')
        return ('É Metal Max 2 Reloaded, mas o arquivo foi modificado (outra tradução, trapaças ou cópia com defeito). '
                'Use a ROM japonesa original, sem alterações.')
    return 'Este arquivo não é a ROM japonesa de Metal Max 2 Reloaded.'


def validate_file(path, manifest, check=noop, progress=noop):
    """Compara tamanho e SHA-256 com o original. Devolve a marca do arquivo; ValueError com o motivo se não servir."""
    if path.suffix.lower() not in EXTENSIONS:
        raise ValueError(f'Selecione um arquivo no formato {" ou ".join(EXTENSIONS)}. '
                         'Se a ROM estiver em ZIP, 7z ou RAR, extraia antes.')
    try:
        with path.open('rb') as file:
            mark = stamp(fstat(file.fileno()))
            header = file.read(16)
            size = mark[2]
            digest = ''
            if header[12:16] == GAME_CODE and size <= MAX_SIZE:
                file.seek(0)
                digest, _ = fingerprint(file, check, progress)
            if stamp(fstat(file.fileno())) != mark:
                raise ValueError('O arquivo mudou durante a verificação. Selecione-o novamente.')
    except OSError as exc:
        raise ValueError('Não foi possível ler o arquivo. Confira se ele existe e se pode ser aberto.') from exc
    if digest in METAL_DREAMERS:
        raise KnownROM(METAL_DREAMERS_TEXT)
    if size != manifest['original']['bytes'] or digest != manifest['original']['sha256']:
        raise ValueError(explain(header, size, digest, manifest))
    return mark


def check_game(game, manifest, check=noop, progress=noop):
    expected = manifest['traduzida']
    try:
        with game.open('rb') as file:
            right = file.seek(0, 2) == expected['bytes'] and not file.seek(0) and fingerprint(
                file, check, progress)[0] == expected['sha256']
    except OSError:
        right = False
    if not right:
        raise ValueError(OTHER_GAME)


def make_stage(folder, rom, stage, manifest, delta, emit, progress, check):
    """Monta em stage o jogo e o que o acompanha, relê e confere tudo."""
    original, translated = manifest['original'], manifest['traduzida']
    if disk_usage(stage.parent).free < translated['bytes'] + 64 * BLOCK:
        raise ValueError('Espaço insuficiente no destino. Libere pelo menos 150 MB.')
    emit('Verificando a ROM original...')
    mark = validate_file(rom, manifest, check, lambda n: progress(n, original['bytes']))
    stage.mkdir()
    with rom.open('rb') as source, (stage / GAME).open('x+b') as output:
        if stamp(fstat(source.fileno())) != mark:
            raise ValueError('A ROM original mudou depois da verificação. Selecione-a novamente.')
        emit('Aplicando a tradução...')
        digest = apply(delta, source, output, check, lambda n: progress(n, translated['bytes']))
        output.flush()
        fsync(output.fileno())                                 # no disco de verdade antes de tomar o lugar do jogo antigo
    if digest != translated['sha256']:
        raise ValueError('O jogo traduzido diverge do SHA-256 esperado. Obtenha novamente o instalador.')
    emit('Verificando o jogo traduzido...')
    check_game(stage / GAME, manifest, check, lambda n: progress(n, translated['bytes']))
    for name in manifest.get('acompanham', ()):
        (copytree if (folder / name).is_dir() else copyfile)(folder / name, stage / name)
    check()


def build_game(folder, rom, destination, manifest, delta, emit, progress, check):
    """Gera destination com o jogo. Nada aparece no destino antes de o resultado ser relido e conferido."""
    if destination.exists():
        raise ValueError('Já existe uma pasta com esse nome no destino. Escolha outro local para preservar o que está nela.')
    if not destination.parent.is_dir():
        raise ValueError('Escolha uma pasta nova dentro de um local existente.')
    with windows.scratch_folder(destination.parent, '.mm2r-') as scratch:
        stage = Path(scratch) / 'resultado'
        make_stage(folder, rom, stage, manifest, delta, emit, progress, check)
        if destination.exists():
            raise ValueError('A pasta de destino foi ocupada durante a instalação.')
        stage.rename(destination)


def check_closed(destination):
    """O Windows não deixa abrir para escrita um programa em uso: é assim que se sabe se o emulador desta pasta está aberto."""
    executable = destination / 'melonDS' / melonds.EXE
    if executable.is_file() and executable.stat().st_mode & S_IWRITE:    # somente leitura: não dá para saber, e o aviso na tela já pede para fechar
        try:
            executable.open('r+b').close()
        except PermissionError as exc:
            raise ValueError('O melonDS está aberto. Feche-o e tente novamente.') from exc


def swap(new, old):
    """Põe new no lugar de old de uma vez, mesmo que old esteja marcado como somente leitura."""
    if old.exists():
        old.chmod(S_IREAD | S_IWRITE)
    replace(new, old)


def back_up(save, scratch):
    """Cópia conferida do save, ao lado dele, com a data no nome. Nunca passa por cima de outra cópia."""
    if not save.is_file():
        return None
    data = save.read_bytes()
    draft = scratch / 'save'
    with draft.open('xb') as output:
        output.write(data)
        output.flush()
        fsync(output.fileno())
    if draft.read_bytes() != data:
        raise ValueError('Não foi possível copiar o save, e por isso nada foi alterado.')
    target = save.with_name(f'{save.stem} (backup {strftime("%Y-%m-%d %H-%M-%S")}).sav')
    draft.rename(target)                                       # no Windows, rename recusa se o nome já existir
    return target


def update(folder, rom, destination, *, emit=noop, progress=noop, cancelled=lambda: False, expected=MANIFEST_SHA256):
    """Troca o jogo de uma versão anterior pelo desta. Devolve (pasta, emulador ou None, cópia do save ou None).
    Save, emulador, configurações e atalho não são tocados. O jogo antigo só sai, de uma vez, quando o novo está pronto e conferido."""
    def check():
        if cancelled():
            raise Cancelled('Operação cancelada.')

    destination = destination.resolve()
    check()
    emit('Verificando os recursos da tradução...')
    manifest, delta = read_package(folder, expected)
    found = inspect(destination, manifest, check, progress)
    if found in (None, CURRENT, UNKNOWN, UNREADABLE):
        raise ValueError(BUSY_GAME if found == UNREADABLE else OTHER_GAME)
    check_closed(destination)
    with windows.scratch_folder(destination, '.mm2r-') as scratch:
        stage = Path(scratch) / 'resultado'
        make_stage(folder, rom, stage, manifest, delta, emit, progress, check)
        emit('Copiando o save e trocando o jogo...')
        check_closed(destination)
        backup = back_up((destination / GAME).with_suffix('.sav'), Path(scratch))
        files = [file.relative_to(stage) for file in stage.rglob('*') if file.is_file()]
        for name in sorted(files, key=lambda name: name == Path(GAME)):    # o jogo por último: é a troca que vale
            (destination / name).parent.mkdir(parents=True, exist_ok=True)
            swap(stage / name, destination / name)
    executable = destination / 'melonDS' / melonds.EXE
    return destination, executable if executable.is_file() else None, backup


def install(folder, rom, destination, *, full=False, resume=False, desktop=None, emit=noop, progress=noop,
            cancelled=lambda: False, expected=MANIFEST_SHA256):
    """Devolve (pasta, emulador, atalho). full: também baixa o melonDS e cria o atalho. resume: o jogo já está na pasta."""
    def check():
        if cancelled():
            raise Cancelled('Operação cancelada.')

    destination = destination.resolve()
    check()
    emit('Verificando os recursos da tradução...')
    manifest, delta = read_package(folder, expected)
    if resume:
        emit('Verificando o jogo já traduzido...')
        check_game(destination / GAME, manifest, check, lambda n: progress(n, manifest['traduzida']['bytes']))
    else:
        build_game(folder, rom, destination, manifest, delta, emit, progress, check)
    if not full:
        return destination, None, None
    check()
    emulator = destination / 'melonDS'
    executable = emulator / melonds.EXE
    if not emulator.exists():
        if disk_usage(destination).free < 128 * BLOCK:
            raise ValueError('Libere 128 MB no destino para baixar o melonDS.')
        melonds.fetch_portable(emulator, check, progress, emit)
    elif not executable.is_file():
        raise ValueError('A pasta melonDS que já está no destino não tem o emulador. Mova-a para outro lugar e tente novamente.')
    check()
    emit('Criando o atalho...')
    icon = destination / ICON
    if not icon.is_file():
        copyfile(ASSETS / 'jogo.ico', icon)
    shortcut = windows.write_shortcut(desktop or windows.desktop_path(), executable, destination / GAME, icon)
    return destination, executable, shortcut
