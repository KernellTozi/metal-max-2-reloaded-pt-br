"""Testes com arquivos pequenos inventados: python -m unittest discover -s tests (dentro de 14_INSTALADOR)."""
import ctypes
from hashlib import sha256
from io import BytesIO
from urllib.error import URLError
import json
from os import environ
from pathlib import Path
from random import Random
from shutil import copyfile
from stat import S_IREAD, S_IWRITE
from subprocess import DEVNULL, Popen, run
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest import mock as mock_module
from unittest.mock import patch as mock
from zipfile import ZipFile
from zlib import crc32

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mm2r_installer import core, gui, melonds  # noqa: E402
from mm2r_installer.novidades import NEWS  # noqa: E402
from mm2r_installer.patch import apply  # noqa: E402


def number(value):
    out = bytearray()
    while value >= 128:
        out.append(value & 127)
        value = (value >> 7) - 1
    return bytes(out) + bytes([value | 128])


def bps(source, target, operations):
    """operations: ('igual', n) | ('novo', bytes) | ('origem', salto, n) | ('destino', salto, n)"""
    out = b'BPS1' + number(len(source)) + number(len(target)) + number(4) + b'meta'
    for kind, *args in operations:
        code = ('igual', 'novo', 'origem', 'destino').index(kind)
        length = len(args[0]) if code == 1 else args[-1]
        out += number((length - 1) << 2 | code)
        if code == 1:
            out += args[0]
        elif code > 1:
            out += number(abs(args[0]) << 1 | (args[0] < 0))
    out += crc32(source).to_bytes(4, 'little') + crc32(target).to_bytes(4, 'little')
    return out + crc32(out).to_bytes(4, 'little')


SOURCE = b'METALMAX2R\0\0TMXJ' + Random(3).randbytes(5000)
TARGET = SOURCE[:300] + b'PT-BR' + SOURCE[4000:4500] + SOURCE[1000:1200] + b'ab' * 50 + b'a'
DELTA = bps(SOURCE, TARGET, [('igual', 300), ('novo', b'PT-BR'), ('origem', 4000, 500), ('origem', -3500, 200),
                             ('novo', b'ab'), ('destino', 1005, 99)])


CreateFile = ctypes.windll.kernel32.CreateFileW
CreateFile.restype = ctypes.c_void_p
ctypes.windll.kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


class PatchTests(unittest.TestCase):
    def run_patch(self, delta, source=SOURCE):
        out = BytesIO()
        return apply(delta, BytesIO(source), out), out.getvalue()

    def test_all_operations(self):
        self.assertEqual(self.run_patch(DELTA), (sha256(TARGET).hexdigest(), TARGET))

    def test_every_damaged_byte_is_refused(self):
        for i in range(len(DELTA)):
            bad = DELTA[:i] + bytes([DELTA[i] ^ 1]) + DELTA[i + 1:]
            with self.assertRaises(ValueError):
                self.run_patch(bad)

    def test_truncated_and_out_of_range(self):
        for cut in range(len(DELTA)):
            with self.assertRaises(ValueError):
                self.run_patch(DELTA[:cut])
        for operations in ([('origem', 5010, 50)], [('origem', -1, 5)], [('destino', 0, 5)], [('igual', 9999)], [('igual', 5)]):
            with self.assertRaises(ValueError):
                self.run_patch(bps(SOURCE, TARGET, operations))

    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            self.run_patch(DELTA, SOURCE[:-1])
        with self.assertRaises(ValueError):
            self.run_patch(DELTA, b'X' + SOURCE[1:])


def write_package(folder, names=('LEIA-ME.txt',)):
    card = lambda b: {'bytes': len(b), 'sha256': sha256(b).hexdigest()}
    raw = json.dumps({'versao': '0', 'original': card(SOURCE), 'traduzida': card(TARGET), 'acompanham': list(names),
                      'patch': {'nome': 'x.bps', 'sha256': sha256(DELTA).hexdigest()}}).encode()
    (folder / 'manifesto.json').write_bytes(raw)
    (folder / 'x.bps').write_bytes(DELTA)
    (folder / 'LEIA-ME.txt').write_bytes(b'oi')
    return sha256(raw).hexdigest()


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package, self.out = self.root / 'pacote', self.root / 'Saída com acento'
        self.package.mkdir()
        self.rom = self.root / 'Metal Max 2 Reloaded (Japão).NDS'
        self.rom.write_bytes(SOURCE)
        self.key = write_package(self.package)

    def install(self, **options):
        return core.install(self.package, self.rom, self.out, expected=self.key, **options)

    def refuses(self, message, error=ValueError, **options):
        before = self.rom.read_bytes() if self.rom.is_file() else None
        with self.assertRaisesRegex(error, message):
            self.install(**options)
        self.assertFalse(self.out.exists())
        self.assertEqual(list(self.root.glob('.mm2r-*')), [])
        self.assertEqual(self.rom.read_bytes() if self.rom.is_file() else None, before)

    def test_installs_and_keeps_the_original(self):
        progress = []
        folder, *extras = self.install(progress=lambda *a: progress.append(a))
        self.assertEqual(extras, [None, None])
        game = folder / core.GAME
        self.assertEqual(game.read_bytes(), TARGET)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ['LEIA-ME.txt', core.GAME])
        self.assertEqual(self.rom.read_bytes(), SOURCE)
        self.assertTrue(progress and all(0 < n <= t for n, t in progress))

    def test_wrong_roms(self):
        for data, message in ((TARGET, 'já está com esta tradução'), (SOURCE[:-1], 'cortado'), (SOURCE[:-1] + b'\0', 'modificado'),
                              (SOURCE + b'\0', 'modificado'), (b'', 'não é a ROM'), (b'\0' * len(SOURCE), 'não é a ROM')):
            self.rom.write_bytes(data)
            self.refuses(message)

    def test_metal_dreamers_is_named_and_refused(self):
        data = SOURCE[:-1] + b'\1'                           # mesmo tamanho do original, como a ROM de verdade
        self.rom.write_bytes(data)
        with mock.dict(core.METAL_DREAMERS, {sha256(data).hexdigest(): 'v1.0'}):
            self.refuses('versão japonesa.*propriedade da equipe Metal Dreamers', core.KnownROM)

    def test_wrong_kind_and_missing(self):
        self.rom = self.rom.rename(self.root / 'rom.zip')
        self.refuses('extraia antes')
        self.rom = self.root / 'sumiu.nds'
        self.refuses('ler o arquivo')

    def test_damaged_package(self):
        for name in ('x.bps', 'manifesto.json'):
            path = self.package / name
            good = path.read_bytes()
            path.write_bytes(good + b' ')
            self.refuses('modificados')
            path.unlink()
            self.refuses('ausentes')
            path.write_bytes(good)

    def test_existing_folder_is_preserved(self):
        self.out.mkdir()
        (self.out / 'meu.sav').write_bytes(b'save')
        with self.assertRaisesRegex(ValueError, 'Já existe'):
            self.install()
        self.assertEqual((self.out / 'meu.sav').read_bytes(), b'save')

    def test_no_space(self):
        with mock.object(core, 'disk_usage') as usage:
            usage.return_value.free = 1
            self.refuses('Espaço')

    def test_cancel_at_any_moment(self):
        calls = 0

        def count():
            nonlocal calls
            calls += 1
            return False
        self.install(cancelled=count)
        for p in self.out.iterdir():
            p.unlink()
        self.out.rmdir()
        for stop in range(1, calls + 1):
            left = stop

            def cancelled():
                nonlocal left
                left -= 1
                return left <= 0
            self.refuses('cancelada', core.Cancelled, cancelled=cancelled)

    def test_rom_changed_after_check(self):
        real = core.validate_file

        def swap(path, *args):
            mark = real(path, *args)
            path.write_bytes(SOURCE + b'!')
            return mark
        with mock.object(core, 'validate_file', swap), self.assertRaisesRegex(ValueError, 'mudou depois'):
            self.install()
        self.assertFalse(self.out.exists())



class FullTests(InstallTests):
    """Instalação completa com um "emulador" inventado, sem internet. Repete também todos os testes do modo simples."""
    EXE = b'emulador' * 500                                  # sem cara de programa: o Windows lê o arquivo ao criar o atalho

    def setUp(self):
        super().setUp()
        pack = BytesIO()
        with ZipFile(pack, 'w') as archive:
            archive.writestr(melonds.EXE, self.EXE)
        self.zip = pack.getvalue()
        self.desktop = self.root / 'mesa'
        self.desktop.mkdir()
        for name, value in (('SIZE', len(self.zip)), ('SHA256', sha256(self.zip).hexdigest()), ('EXE_SIZE', len(self.EXE)),
                            ('EXE_SHA256', sha256(self.EXE).hexdigest()), ('request', lambda: BytesIO(self.zip))):
            patcher = mock.object(melonds, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def full(self, **options):
        return self.install(full=True, desktop=self.desktop, **options)

    def left(self):
        return sorted(p.name for p in self.out.iterdir())

    def test_game_argument_has_no_folder_names(self):
        folder = self.root / 'João'
        self.assertEqual(core.windows.game_argument(folder / 'melonDS/melonDS.exe', folder / core.GAME), '..\\' + core.GAME)
        self.assertTrue(core.GAME.isascii())

    def test_config_declares_every_parent_group(self):
        groups = [line[1:-1] for line in melonds.CONFIG.splitlines() if line.startswith('[')]
        for i, group in enumerate(groups):
            if '.' in group:
                self.assertIn(group.rpartition('.')[0], groups[:i])

    def test_everything_in_one_folder(self):
        folder, exe, link = self.full()
        self.assertEqual(exe.read_bytes(), self.EXE)
        self.assertIn('ExternalBIOSEnable = false', (exe.parent / 'portable/melonDS.toml').read_text())
        self.assertEqual([p.name for p in self.desktop.iterdir()], [link.name])
        self.assertEqual(self.left(), ['LEIA-ME.txt', core.GAME, core.ICON, 'melonDS'])
        self.assertEqual(self.full(resume=True)[2], link)     # repetir não estraga nada

    def test_failed_download_keeps_the_game_and_resumes(self):
        def offline():
            raise URLError('sem rede')
        for request, message in ((offline, 'internet'), (lambda: BytesIO(self.zip[:-1]), 'incompleto'),
                                 (lambda: BytesIO(self.zip[:-1] + b'!'), 'difere'), (lambda: BytesIO(self.zip + b'!'), 'difere')):
            with mock.object(melonds, 'request', request), self.assertRaisesRegex(ValueError, message):
                self.full(resume=self.out.exists())
            self.assertEqual(self.left(), ['LEIA-ME.txt', core.GAME])
        save = self.out / 'Metal Max 2 Reloaded PT-BR.sav'
        save.write_bytes(b'save')
        self.assertTrue(self.full(resume=True)[1].is_file())
        self.assertEqual(save.read_bytes(), b'save')

    def test_resume_refuses_another_game(self):
        self.install()
        (self.out / core.GAME).write_bytes(SOURCE)
        with self.assertRaisesRegex(ValueError, 'não é uma versão conhecida'):
            self.full(resume=True)

    def test_shortcut_of_another_install_is_preserved(self):
        self.full()
        link = next(self.desktop.iterdir())
        before = link.read_bytes()
        self.out = self.root / 'outra'
        with self.assertRaisesRegex(ValueError, 'Já existe um atalho'):
            self.full()
        self.assertEqual(link.read_bytes(), before)


class UpdateTests(unittest.TestCase):
    """Uma instalação 0.9.0 inventada, com save, emulador e configuração, atualizada para a versão do pacote."""
    OLD, SAVE = SOURCE[:16] + b'antigo', b'progresso' * 900

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package, self.out = self.root / 'pacote', self.root / 'Pasta que a pessoa renomeou'
        (self.package / 'licencas').mkdir(parents=True)
        (self.package / 'licencas/x.txt').write_bytes(b'x')
        self.key = write_package(self.package, ('LEIA-ME.txt', 'licencas'))
        self.manifest = json.loads((self.package / 'manifesto.json').read_bytes())
        self.rom = self.root / 'rom.nds'
        self.rom.write_bytes(SOURCE)
        self.game = self.out / core.GAME
        self.save = self.game.with_suffix('.sav')
        for name, data in ((core.GAME, self.OLD), (self.save.name, self.SAVE), ('LEIA-ME.txt', b'velho'), ('minhas notas.txt', b'n'),
                           ('melonDS/melonDS.exe', b'exe'), ('melonDS/portable/melonDS.toml', b'teclas dele')):
            (self.out / name).parent.mkdir(parents=True, exist_ok=True)
            (self.out / name).write_bytes(data)
        patcher = mock.dict(core.RELEASES, {sha256(self.OLD).hexdigest(): '0.9.0'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def files(self):
        return {str(p.relative_to(self.out)): p.read_bytes() for p in self.out.rglob('*') if p.is_file()}

    def update(self, **options):
        return core.update(self.package, self.rom, self.out, expected=self.key, **options)

    def unchanged(self, message, error=ValueError, **options):
        before = self.files()
        with self.assertRaisesRegex(error, message):
            self.update(**options)
        self.assertEqual(self.files(), before)

    def test_replaces_only_the_game_and_keeps_the_save(self):
        before = self.files()
        self.assertEqual(core.inspect(self.out, self.manifest), '0.9.0')
        folder, exe, backup = self.update()
        self.assertEqual((folder, exe), (self.out.resolve(), self.out.resolve() / 'melonDS/melonDS.exe'))
        after = self.files()
        self.assertEqual(after.pop(backup.name), self.SAVE)
        self.assertEqual(after, before | {core.GAME: TARGET, 'LEIA-ME.txt': b'oi', 'licencas\\x.txt': b'x'})
        self.assertEqual(self.rom.read_bytes(), SOURCE)
        self.assertEqual(core.inspect(self.out, self.manifest), core.CURRENT)

    def test_without_save_or_emulator(self):
        self.save.unlink()
        (self.out / 'melonDS/melonDS.exe').unlink()
        self.assertEqual(self.update()[1:], (None, None))

    def test_backup_never_replaces_another_file(self):
        (self.out / f'{self.game.stem} (backup agora).sav').write_bytes(b'outra')
        with mock.object(core, 'strftime', lambda _: 'agora'):
            self.unchanged('', FileExistsError)

    def test_unknown_current_and_missing_games_are_not_touched(self):
        self.rom.write_bytes(self.OLD)
        self.unchanged('já está com esta tradução')
        self.rom.write_bytes(SOURCE)
        for data, found in ((TARGET, core.CURRENT), (b'outro jogo', core.UNKNOWN)):
            self.game.write_bytes(data)
            self.assertEqual(core.inspect(self.out, self.manifest), found)
            self.unchanged('não é uma versão conhecida')
        self.game.unlink()
        self.assertIsNone(core.inspect(self.out, self.manifest))
        self.unchanged('não é uma versão conhecida')

    def test_damaged_package_and_no_space(self):
        with mock.object(core, 'disk_usage') as usage:
            usage.return_value.free = 1
            self.unchanged('Espaço')
        (self.package / 'x.bps').write_bytes(b'x')
        self.unchanged('modificados')

    def test_cancel_at_any_moment(self):
        calls = 0

        def count():
            nonlocal calls
            calls += 1
            return False
        self.update(cancelled=count)
        self.assertGreater(calls, 5)
        self.game.write_bytes(self.OLD)
        for stop in range(1, calls + 1):
            left = stop

            def cancelled():
                nonlocal left
                left -= 1
                return left <= 0
            self.unchanged('cancelada', core.Cancelled, cancelled=cancelled)

    def test_failure_in_any_exchange_keeps_the_old_game_and_the_save(self):
        for turn in range(3):
            left, real = turn, core.replace

            def broken(source, target):
                nonlocal left
                if not left:
                    raise PermissionError('em uso')
                left -= 1
                real(source, target)
            with mock.object(core, 'replace', broken), self.assertRaises(PermissionError):
                self.update()
            self.assertEqual((self.game.read_bytes(), self.save.read_bytes()), (self.OLD, self.SAVE))
            self.assertEqual(list(self.out.glob('.mm2r-*')), [])
            for path in self.out.glob('*backup*'):
                self.assertEqual(path.read_bytes(), self.SAVE)
                path.unlink()
        self.update()
        self.assertEqual(self.game.read_bytes(), TARGET)

    def test_read_only_files_do_not_stop_the_update(self):
        for path in (self.game, self.save, self.out / 'LEIA-ME.txt', self.out / 'melonDS/melonDS.exe'):
            path.chmod(S_IREAD)
            self.addCleanup(lambda path=path: path.chmod(S_IREAD | S_IWRITE))
        backup = self.update()[2]
        backup.chmod(S_IREAD | S_IWRITE)
        self.assertEqual((self.game.read_bytes(), backup.read_bytes()), (TARGET, self.SAVE))

    def test_new_files_keep_the_permissions_of_the_folder(self):
        run(['icacls', self.out, '/grant', '*S-1-5-32-545:(OI)(CI)M'], check=True, stdout=DEVNULL)      # grupo Usuários
        backup = self.update()[2]
        for path in (self.game, backup, self.out / 'LEIA-ME.txt'):
            listed = run(['icacls', path, '/findsid', '*S-1-5-32-545'], check=True, capture_output=True).stdout
            self.assertIn(path.name.encode('ascii'), listed)

    def test_cleaning_problem_is_not_an_update_failure(self):
        real = core.replace

        def hold(source, target):                            # um antivírus abre o rascunho logo antes do fim
            real(source, target)
            if target == self.game.resolve():
                held = (source.parent / 'preso').open('xb')
                self.addCleanup(held.close)
        with mock.object(core, 'replace', hold):
            self.update()
        self.assertEqual((self.game.read_bytes(), self.save.read_bytes()), (TARGET, self.SAVE))

    def test_locked_game_is_not_called_unknown(self):
        handle = CreateFile(str(self.game), 0x80000000, 0, None, 3, 0, None)     # leitura, sem compartilhar com ninguém
        try:
            self.assertEqual(core.inspect(self.out, self.manifest), core.UNREADABLE)
            self.assertRaisesRegex(ValueError, 'ler o jogo', self.update)
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
        self.update()

    def test_open_emulator_is_noticed_before_and_during(self):
        copyfile(Path(environ['SystemRoot']) / 'System32/PING.EXE', self.out / 'melonDS/melonDS.exe')
        with Popen([self.out / 'melonDS/melonDS.exe', '-n', '60', '127.0.0.1'], stdout=DEVNULL) as process:
            try:
                self.unchanged('está aberto')
            finally:
                process.kill()
        with mock.object(core, 'check_closed', mock_module.Mock(side_effect=(None, ValueError('está aberto')))):
            self.unchanged('está aberto')
        self.update()

    # ---- pela janela de verdade, escondida

    def window(self):
        root = gui.new_root()
        read, install, update = core.read_package, core.install, core.update
        for name, value in (('read_package', lambda folder: read(folder, self.key)), ('install', lambda *a, **k: install(*a, expected=self.key, **k)),
                            ('update', lambda *a, **k: update(*a, expected=self.key, **k))):
            patcher = mock.object(gui, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for target, name, value in ((core.melonds, 'request', mock_module.Mock(side_effect=AssertionError('teste foi à rede'))),
                                    (core.windows, 'desktop_path', mock_module.Mock(side_effect=AssertionError('teste foi à área de trabalho')))):
            patcher = mock.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app = gui.Window(root, self.package)
        root.withdraw()

        def finish():
            for task in root.tk.splitlist(root.tk.call('after', 'info')):
                root.after_cancel(task)
            root.destroy()
        self.addCleanup(finish)
        self.app.destination.set(str(self.out))
        self.settle()

    def settle(self):
        end = monotonic() + 20
        while self.app.running or self.app.validation == 'checking' or self.app.found == gui.CHECKING:
            self.assertLess(monotonic(), end)
            self.app.root.update()
            sleep(0.01)

    def state(self):
        return self.app.go.cget('text'), self.app.go.instate(['!disabled']), self.app.status.get()

    def test_window_updates_the_chosen_folder(self):
        self.window()
        go, ready, status = self.state()
        self.assertEqual((go, ready), ('Atualizar', False))
        self.assertIn('A versão 0.9.0 da tradução está nessa pasta', status)
        self.assertTrue(all(w.instate(['disabled']) for w in self.app.modes))
        self.app.select_rom(self.rom)
        self.settle()
        go, ready, status = self.state()
        self.assertEqual((go, ready), ('Atualizar', True))
        self.assertIn('atualizar da 0.9.0 para a ' + gui.VERSION, status)
        with mock.object(core, 'check_closed', mock_module.Mock(side_effect=ValueError('O melonDS está aberto.'))):
            self.app.start()
            self.settle()
        self.assertEqual(self.state(), ('Atualizar', True, 'O melonDS está aberto. O jogo anterior e o save continuam na pasta.'))
        self.app.start()
        self.settle()
        go, ready, status = self.state()
        self.assertEqual((go, ready), ('Concluir', True))
        self.assertIn('Atualização concluída! O save continua', status)
        self.assertEqual(self.game.read_bytes(), TARGET)

    def test_window_refuses_an_unknown_game_and_installs_in_a_new_folder(self):
        self.game.write_bytes(b'modificado')
        self.window()
        self.app.select_rom(self.rom)
        self.settle()
        self.assertEqual(self.state(), ('Instalar', False, core.OTHER_GAME))
        self.app.destination.set(str(self.root / 'nova'))
        self.settle()
        self.assertEqual(self.state()[:2], ('Instalar', True))
        self.assertTrue(all(w.instate(['!disabled']) for w in self.app.modes))
        self.app.mode.set('rom')
        self.app.start()
        self.settle()
        self.assertEqual((self.root / 'nova' / core.GAME).read_bytes(), TARGET)

    def test_folder_that_vanishes_does_not_freeze_the_window(self):
        self.window()
        self.out.rename(self.root / 'outro lugar')
        self.app.select_rom(self.rom)
        self.settle()
        self.assertEqual(self.state()[:2], ('Instalar', True))

    def pick(self, task):
        self.app.tasks[task].invoke()
        self.settle()

    def test_window_dresses_for_each_choice(self):
        self.window()
        app = self.app
        cards = lambda: [c.winfo_manager() for c in app.cards.values()]
        titles = lambda: [w.cget('text') for w, _ in app.swaps]
        self.assertEqual((app.task.get(), cards()), ('update', ['', 'pack']))        # a pasta já tem a versão anterior
        self.assertIn('Pasta onde o jogo está instalado', titles())
        self.pick('install')
        self.assertEqual((cards(), 'Pasta de destino' in titles()), (['pack', ''], True))
        app.select_rom(self.rom)
        self.settle()
        self.assertEqual(self.state(), ('Instalar', False, 'A versão 0.9.0 já está nessa pasta. Use Atualizar o jogo instalado ou escolha outra pasta.'))
        app.select_folder(self.root)
        self.settle()
        with mock.object(gui.Path, 'home', lambda: self.root):
            self.pick('update')                              # sem jogo na pasta escolhida nem na de costume
            self.assertEqual(self.state(), ('Atualizar', False, 'Escolha a pasta onde o jogo está instalado.'))
            app.select_folder(self.root)
            self.settle()
            self.assertIn('não foi encontrado nessa pasta', self.state()[2])
            self.out.rename(self.root / core.FOLDER)
            self.pick('install')
            self.pick('update')                              # agora está na pasta de costume
        self.assertEqual((app.destination.get(), self.state()[:2]), (str(self.root / core.FOLDER), ('Atualizar', True)))
        app.start()
        self.assertTrue(all(b.cget('state') == 'disabled' for b in app.tasks.values()))
        self.settle()
        self.assertEqual((self.root / core.FOLDER / core.GAME).read_bytes(), TARGET)

    def test_window_update_with_a_current_or_unknown_game(self):
        self.game.write_bytes(TARGET)
        self.window()
        self.app.select_rom(self.rom)
        self.settle()
        self.assertEqual(self.state()[0], 'Retomar')
        self.pick('update')
        self.assertEqual(self.state(), ('Atualizar', False, f'O jogo nessa pasta já é a versão {gui.VERSION}. Não há nada para atualizar.'))
        self.game.write_bytes(b'modificado')
        self.app.select_folder(self.out)
        self.settle()
        self.assertEqual(self.state()[:2], ('Atualizar', False))
        self.assertIn('não pode ser atualizado', self.state()[2])

    def test_window_lists_the_news(self):
        self.window()
        popup = self.app.show_news()
        text = next(w for frame in popup.winfo_children() for w in frame.winfo_children() if isinstance(w, gui.tk.Text))
        self.assertEqual(text.get('1.0', 'end').strip().split('\n'),
                         [line for version, items in NEWS.items() for line in (f'Versão {version}', *('•  ' + item for item in items))])


class PublishedTests(unittest.TestCase):
    """A versão publicada precisa estar na lista, para a próxima saber atualizá-la."""

    def test_package_version_is_known_and_has_news(self):
        self.assertEqual(next(iter(NEWS)), gui.VERSION)
        # com data: arquivo trocado sem mudar o número
        self.assertEqual(sorted(r for r in core.RELEASES.values() if ' ' not in r), sorted(NEWS))
        path = ROOT.parent / '09_DISTRIBUICAO/instalador/manifesto.json'
        if not path.is_file():
            self.skipTest('sem pacote')
        manifest = json.loads(path.read_bytes())
        self.assertEqual(manifest['versao'], gui.VERSION)
        self.assertEqual(core.RELEASES[manifest['traduzida']['sha256']], gui.VERSION)


if __name__ == '__main__':
    unittest.main()
