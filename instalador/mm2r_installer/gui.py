"""Janela do instalador, com o visual do instalador público de Metal Max 4."""

import ctypes
import os
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk
import webbrowser

from . import VERSION
from .appearance import BG, BLUE, BORDER, ERROR, MUTED, NAVY, OK, TEAL, WARNING, WHITE, work_area
from .core import (ASSETS, BUSY_GAME, CURRENT, EXTENSIONS, FOLDER, GAME, LABEL, OTHER_GAME, UNKNOWN, UNREADABLE, Cancelled, KnownROM, inspect, install, read_package,
                   update, validate_file)
from .novidades import NEWS
from .windows import launch

CHECKING = 'verificando'                                    # a pasta ainda está sendo olhada; soma-se às respostas de inspect()
START = 'Selecione a sua ROM japonesa para começar.'
TASKS = {'install': 'Nova instalação', 'update': 'Atualizar o jogo instalado'}
MELONDS_SITE = 'https://melonds.kuribo64.net/'
MELONDS_INFO = (
    'O melonDS é um emulador de Nintendo DS gratuito, de código aberto e em desenvolvimento ativo.\n\n'
    'Ele abre o jogo direto, sem pedir arquivos de BIOS, e funciona em modo portátil: o emulador, as configurações '
    'e os seus saves ficam todos na pasta que você escolher, sem alterar outro melonDS que já exista no computador.\n\n'
    'Foi nele que esta tradução foi feita e testada. Por esses motivos, escolhemos o melonDS como emulador de referência.\n\n'
    'O instalador baixa a versão 1.1 direto da página oficial do projeto no GitHub e confere se o arquivo está íntegro.\n\n'
    'Se preferir outro emulador, use a opção que gera apenas o jogo traduzido.'
)
DREAMERS_INFO = (
    'A ROM selecionada já contém a tradução em inglês feita pela equipe Metal Dreamers.\n\n'
    'A nossa tradução foi feita sobre a versão japonesa, diretamente do japonês, e o patch só funciona nela.\n\n'
    'A tradução em inglês é propriedade da equipe Metal Dreamers. Por respeito ao trabalho deles, não a modificamos '
    'nem a usamos como base.\n\nSelecione a ROM japonesa original, sem alterações, para continuar.'
)


def older(found):
    """A pasta tem uma versão anterior, que dá para atualizar?"""
    return found not in (None, CHECKING, CURRENT, UNKNOWN, UNREADABLE)


def new_root():
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('KernellTozi.MM2RPTBR.Instalador')
    register = ctypes.windll.gdi32.AddFontResourceExW
    register.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    for name in ('Cabin-Medium.ttf', 'Cabin-Bold.ttf'):
        register(str(ASSETS / name), 0x10, None)
    return tk.Tk()


class Window:
    def __init__(self, root, package_dir):
        self.root, self.package_dir = root, package_dir
        self.events, self.cancel, self.token, self.place = Queue(), Event(), Event(), Event()
        self.running = self.closing = self.auto = False
        self.result = self.validation = self.found = None
        self.action = 'install'                               # ou 'resume' e 'update', conforme o que já está na pasta
        self.rom = tk.StringVar()
        self.destination = tk.StringVar(value=str(Path.home() / FOLDER))
        self.mode = tk.StringVar(value='full')
        self.status = tk.StringVar(value=START)
        self.task = tk.StringVar(value='install')             # a escolha do alto da janela: 'install' ou 'update'
        self.controls, self.modes, self.swaps = [], [], []
        self.family = 'Cabin' if 'Cabin' in font.families(root) else 'Segoe UI'
        try:
            self.manifest, _ = read_package(package_dir)
        except (ValueError, OSError) as exc:
            self.manifest = None
            self.status.set(str(exc))

        root.title('Metal Max 2 Reloaded — Instalador PT-BR')
        root.configure(bg=BG)
        root.iconbitmap(default=str(ASSETS / 'jogo.ico'))
        root.protocol('WM_DELETE_WINDOW', self.close)
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('.', font=(self.family, 10), foreground=NAVY, background=WHITE)
        style.configure('TButton', padding=(12, 6), bordercolor=BORDER, lightcolor=WHITE, darkcolor=WHITE)
        style.map('TButton', background=[('active', WHITE), ('pressed', WHITE)],
                  bordercolor=[('focus', BLUE), ('active', BLUE)])
        style.configure('Primary.TButton', background=BLUE, foreground=WHITE, padding=(17, 8),
                        font=(self.family, 11, 'bold'), lightcolor=BLUE, darkcolor=BLUE)
        style.map('Primary.TButton', background=[('disabled', '#DFE9F2'), ('active', BLUE), ('pressed', BLUE)],
                  foreground=[('disabled', MUTED)], bordercolor=[('focus', TEAL)])
        style.configure('Info.TButton', padding=(13, 8), font=(self.family, 11, 'bold'), foreground=BLUE)
        style.map('TRadiobutton', background=[('disabled', WHITE)], foreground=[('disabled', BORDER)])
        style.configure('Horizontal.TProgressbar', background=TEAL, troughcolor='#DFE9F2')
        style.configure('TEntry', fieldbackground=WHITE)
        style.map('TEntry', fieldbackground=[('readonly', WHITE)])

        page = tk.Frame(root, bg=BG, padx=20, pady=14)
        page.pack(fill='both', expand=True)
        header = tk.Frame(page, bg=BG)
        header.pack(fill='x', pady=(0, 9))
        shape = (ASSETS / 'mascote.txt').read_text(encoding='utf-8').splitlines()
        icon = tk.PhotoImage(width=len(shape[0]), height=len(shape))
        for row, line in enumerate(shape):
            for col, cell in enumerate(line):
                if cell == '#':
                    icon.put(TEAL, (col, row))
        self.mascot = icon.zoom(2, 2)
        ttk.Button(header, text='Por que escolhemos o melonDS?', style='Info.TButton',
                   command=lambda: self.show_info('Por que escolhemos o melonDS?', MELONDS_INFO, MELONDS_SITE)).pack(side='right')
        ttk.Button(header, text='Novidades', style='Info.TButton', command=self.show_news).pack(side='right', padx=(0, 7))
        tk.Label(header, image=self.mascot, bg=BG).pack(side='left', padx=(0, 9))
        self.label(header, 'Metal Max 2 Reloaded', 21, True, bg=BG).pack(anchor='w')
        self.label(header, f'Instalador da tradução PT-BR v{VERSION}', 11, bg=BG).pack(anchor='w')

        footer = tk.Frame(page, bg=BG)
        footer.pack(fill='x', side='bottom', pady=(8, 0))
        self.label(footer, '', bg=BG, textvariable=self.status, wraplength=685).pack(fill='x')
        self.progress = ttk.Progressbar(footer, maximum=100, mode='determinate')
        self.progress.pack(fill='x', pady=(4, 7))
        row = tk.Frame(footer, bg=BG)
        row.pack(fill='x')
        self.label(row, 'Kernell Tozi — 2026', 9, bg=BG).pack(side='left')
        self.go = ttk.Button(row, text='Continuar', style='Primary.TButton', command=self.start)
        self.go.pack(side='right')
        self.stop = ttk.Button(row, text='Cancelar', command=self.cancel_build)
        self.open_output = ttk.Button(row, text='Abrir pasta', command=self.show_output)
        self.open_output.pack(side='right', padx=(0, 7))
        self.open_output.state(['disabled'])
        self.open_emulator = ttk.Button(row, text='Abrir jogo', command=self.start_emulator)

        # O rodapé fica fixo; o meio rola se a tela for pequena ou a escala do Windows for grande.
        body = tk.Frame(page, bg=BG)
        body.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(body, bd=0, highlightthickness=0, bg=BG)
        self.scroll = ttk.Scrollbar(body, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        content = tk.Frame(self.canvas, bg=BG)
        content_window = self.canvas.create_window(0, 0, window=content, anchor='nw')
        self.canvas.bind('<Configure>', lambda event: self.canvas.itemconfigure(content_window, width=event.width))
        content.bind('<Configure>', lambda _: self.sync_scroll(content))
        self.canvas.bind_all('<MouseWheel>', lambda e: self.canvas.yview_scroll(-int(e.delta / 120), 'units'))
        tasks = tk.Frame(content, bg=BG)
        tasks.pack(fill='x', pady=(0, 7))
        self.tasks = {}
        for column, (value, title) in enumerate(TASKS.items()):
            edge = tk.Frame(tasks, bg=BORDER, padx=1, pady=1)
            button = tk.Radiobutton(edge, text=title, value=value, variable=self.task, command=self.choose_task, indicatoron=False, bd=0, pady=8,
                                    font=(self.family, 11, 'bold'), relief='flat', offrelief='flat', overrelief='flat', bg=WHITE,
                                    activebackground='#DFE9F2', selectcolor=BLUE, highlightthickness=1, highlightbackground=BORDER,
                                    highlightcolor=TEAL, cursor='hand2')
            tasks.columnconfigure(column, weight=1, uniform='task')
            edge.grid(row=0, column=column, sticky='ew', padx=(4 * column, 3 * (1 - column)))
            button.pack(fill='x')
            self.tasks[value] = button

        fields = tk.Frame(content, bg=WHITE, padx=12, pady=7, highlightbackground=BORDER, highlightthickness=1)
        fields.pack(fill='x')
        head, section = self.field(fields, LABEL, ('Selecione o cartucho original japonês de Metal Max 2 Reloaded em formato .nds.',
                                                   'Para atualizar também é preciso a ROM japonesa original de Metal Max 2 Reloaded, em formato .nds.'),
                                   self.rom, self.choose_rom)
        self.badge = self.label(head, 'Aguardando arquivo.', 10, fg=MUTED)
        self.badge.pack(side='right')
        self.message = tk.Frame(section, bg=WHITE)
        self.error = self.label(self.message, '', 9, fg=ERROR, wraplength=560)
        self.error.pack(side='left', fill='x', expand=True)
        self.more = ttk.Button(self.message, text='Mais informações',
                               command=lambda: self.show_info('Por que esta ROM não é compatível?', DREAMERS_INFO))
        self.field(fields, ('Pasta de destino', 'Pasta onde o jogo está instalado'),
                   ('Escolha onde deseja salvar o jogo. A sua ROM não é alterada.', 'Escolha a pasta que tem a versão anterior da tradução.'),
                   self.destination, self.choose_folder)

        modes = tk.Frame(content, bg=WHITE, padx=12, pady=6, highlightbackground=BORDER, highlightthickness=1)
        self.radio(modes, 'full', 'Instalação completa para Windows (recomendado)',
                   'Baixa o melonDS oficial (19 MB), configura o emulador e cria um atalho na área de trabalho.')
        self.radio(modes, 'rom', 'Gerar apenas o jogo traduzido (.nds)',
                   'Para usar com outro emulador ou levar para outra plataforma. Funciona sem internet.')
        about = tk.Frame(content, bg=WHITE, padx=12, pady=9, highlightbackground=BORDER, highlightthickness=1)
        self.label(about, 'O que muda na atualização', 11, True).pack(fill='x')
        self.label(about, 'Só o jogo é trocado. O seu save, os controles, o melonDS e o atalho ficam como estão.\n'
                   'O instalador ainda faz uma cópia de segurança do save, na mesma pasta.', fg=MUTED).pack(fill='x', pady=(2, 0))
        self.cards = {'install': modes, 'update': about}
        self.task.trace_add('write', lambda *_: self.dress())
        self.dress()
        self.destination.trace_add('write', lambda *_: self.look())
        self.mode.trace_add('write', lambda *_: self.refresh())
        self.look()
        root.after(50, self.poll)
        root.update_idletasks()
        left, top, right, bottom = work_area(root)
        width = min(right-left-18, max(775, header.winfo_reqwidth()+48))
        # sobra para o aviso mais longo da ROM, para a janela não ganhar rolagem quando ele aparece
        height = min(bottom-top-42, content.winfo_reqheight()+header.winfo_reqheight()+footer.winfo_reqheight()+118)
        root.minsize(min(width, 650), min(height, 400))
        root.geometry(f'{width}x{height}+{left+(right-left-width)//2}+{top+(bottom-top-height)//2}')

    def sync_scroll(self, content):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        if content.winfo_reqheight() > self.canvas.winfo_height():
            self.scroll.pack(side='right', fill='y')
        else:
            self.scroll.pack_forget()
            self.canvas.yview_moveto(0)

    def label(self, parent, text, size=10, bold=False, *, bg=WHITE, fg=NAVY, **options):
        widget = tk.Label(parent, bg=bg, fg=fg, font=(self.family, size, 'bold' if bold else 'normal'), anchor='w', justify='left', **options)
        if isinstance(text, tuple):                            # (ao instalar, ao atualizar)
            self.swaps.append((widget, text))
        else:
            widget.configure(text=text)
        return widget

    def dress(self):
        """Veste a janela para a escolha do alto: instalar ou atualizar."""
        task = self.task.get()
        for value, button in self.tasks.items():
            color = WHITE if value == task else BLUE
            button.configure(fg=color, activeforeground=BLUE, disabledforeground=color if value == task else MUTED)
        for widget, texts in self.swaps:
            widget.configure(text=texts[task == 'update'])
        for value, card in self.cards.items():
            if value == task:
                card.pack(fill='x', pady=(7, 0))
            else:
                card.pack_forget()

    def field(self, parent, title, description, value, choose):
        section = tk.Frame(parent, bg=WHITE)
        section.pack(fill='x', pady=2)
        head = tk.Frame(section, bg=WHITE)
        head.pack(fill='x')
        self.label(head, title, 11, True).pack(side='left')
        self.label(section, description, 9, fg=MUTED).pack(fill='x')
        row = tk.Frame(section, bg=WHITE)
        row.pack(fill='x')
        button = ttk.Button(row, text='Escolher…', command=choose)
        button.pack(side='right', padx=(7, 0))
        ttk.Entry(row, textvariable=value, state='readonly').pack(side='left', fill='x', expand=True)
        self.controls.append(button)
        return head, section

    def radio(self, parent, value, title, description):
        widget = ttk.Radiobutton(parent, text=title, value=value, variable=self.mode)
        widget.pack(anchor='w')
        self.modes.append(widget)
        text = self.label(parent, description, 9, fg=MUTED, wraplength=680)
        text.pack(fill='x', padx=(21, 0), pady=(0, 4))
        text.bind('<Configure>', lambda e: text.configure(wraplength=e.width-3))

    def show_news(self):
        """O que mudou em cada versão, da mais nova para a primeira. Rola, porque a lista cresce a cada versão."""
        def fill(popup):
            frame = tk.Frame(popup, bg=WHITE)
            frame.pack(fill='both', expand=True)
            text = tk.Text(frame, width=78, height=16, wrap='word', bg=WHITE, fg=NAVY, font=(self.family, 10), bd=0, highlightthickness=0,
                           cursor='arrow', padx=2)
            scroll = ttk.Scrollbar(frame, orient='vertical', command=text.yview)

            def moved(first, last):                          # a barra só aparece quando a lista não cabe
                scroll.set(first, last)
                if text.winfo_height() > 1 and (float(first) > 0 or float(last) < 1):   # antes de a janela abrir, a medida não vale
                    scroll.pack(side='right', fill='y', before=text)
            text.configure(yscrollcommand=moved)
            text.pack(side='left', fill='both', expand=True)
            step = round(self.root.winfo_fpixels('1i') / 7)
            text.tag_configure('version', font=(self.family, 12, 'bold'), foreground=BLUE, spacing1=step // 2, spacing3=step // 4)
            text.tag_configure('item', lmargin2=font.Font(self.root, font=text.cget('font')).measure('•  '), spacing3=step // 5)
            for version, items in NEWS.items():
                text.insert('end', f'Versão {version}\n', 'version')
                for item in items:
                    text.insert('end', f'•  {item}\n', 'item')
            text.delete('end-2c', 'end')
            text.configure(state='disabled')
        return self.popup('Novidades', fill)

    def show_info(self, title, text, site=None):
        def fill(popup):
            self.label(popup, text, wraplength=490).pack(fill='both', expand=True)
            if site:
                ttk.Button(popup, text=site, command=lambda: webbrowser.open(site)).pack(anchor='w', pady=7)
        return self.popup(title, fill)

    def popup(self, title, fill):
        popup = tk.Toplevel(self.root)
        popup.withdraw()
        popup.title(title)
        popup.transient(self.root)
        popup.configure(bg=WHITE, padx=18, pady=13)
        self.label(popup, title, 14, True).pack(fill='x', pady=(0, 8))
        fill(popup)
        ttk.Button(popup, text='Fechar', command=popup.destroy).pack(anchor='e', pady=(8, 0))
        popup.bind('<Escape>', lambda _: popup.destroy())
        popup.update_idletasks()
        left, top, right, bottom = work_area(self.root)
        w, h = popup.winfo_reqwidth(), popup.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
        popup.geometry(f'+{max(left, min(x, right - w))}+{max(top, min(y, bottom - h - 40))}')
        popup.deiconify()
        popup.grab_set()
        return popup

    def choose_folder(self):
        path = filedialog.askdirectory(parent=self.root, mustexist=True)
        if path:
            self.select_folder(Path(path))

    def select_folder(self, folder):
        updating = self.task.get() == 'update'
        if updating:
            self.auto = False
        inside = folder / FOLDER                               # a pasta com o nome que o instalador dá
        self.destination.set(str(folder if (folder / GAME).is_file() or updating and not (inside / GAME).is_file() else inside))

    def choose_task(self):
        """Clique numa das duas escolhas do alto."""
        self.auto = False
        here = self.target()
        if not here or not (here / GAME).is_file():
            usual = Path.home() / FOLDER
            self.destination.set(str(usual) if self.task.get() == 'install' or (usual / GAME).is_file() else '')
        self.refresh()

    def target(self):
        return Path(self.destination.get()) if self.destination.get() else None

    def follow(self):
        """Se a pasta tem uma versão anterior, a janela passa sozinha para Atualizar; se ela deixa de ter, volta."""
        if older(self.found):
            if self.task.get() == 'install':
                self.auto = True
                self.task.set('update')
        elif self.auto and self.found is None:
            self.auto = False
            self.task.set('install')

    def look(self):
        """Descobre, sem travar a janela, se o jogo que está na pasta é o desta versão ou um anterior."""
        self.place.set()
        token, folder = Event(), self.target()
        self.place = token
        self.found = CHECKING if self.manifest and folder and (folder / GAME).is_file() else None
        if self.found:
            Thread(target=self.check_folder, args=(folder, token), daemon=True).start()
        else:
            self.follow()
        self.refresh()

    def check_folder(self, folder, token):
        def check():
            if token.is_set():
                raise Cancelled
        try:
            self.events.put(('folder', (token, inspect(folder, self.manifest, check))))
        except Cancelled:
            pass

    def choose_rom(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[
            (LABEL, ' '.join('*' + suffix for suffix in EXTENSIONS)), ('Todos os arquivos', '*')])
        if path:
            self.select_rom(Path(path))

    def select_rom(self, path):
        self.token.set()
        token = self.token = Event()
        self.rom.set(str(path))
        self.update_validation('checking')
        Thread(target=self.check_rom, args=(path, token), daemon=True).start()

    def check_rom(self, path, token):
        def check():
            if token.is_set():
                raise Cancelled
        state, detail = 'valid', ''
        try:
            if self.manifest is None:
                raise ValueError('Os recursos da tradução estão ausentes ou foram modificados.')
            validate_file(path, self.manifest, check)
        except Cancelled:
            return
        except KnownROM as exc:
            state, detail = 'known', str(exc)
        except (ValueError, OSError) as exc:
            state, detail = 'invalid', str(exc)
        self.events.put(('validation', (token, state, detail)))

    def update_validation(self, state, detail=''):
        self.validation = state
        title, color = {
            'checking': ('Verificando...', MUTED), 'valid': ('✓ Arquivo válido.', OK),
            'invalid': ('✗ Arquivo incompatível.', ERROR), 'known': ('✗ Tradução em inglês da equipe Metal Dreamers', WARNING),
        }[state]
        self.badge.configure(text=title, fg=color)
        self.error.configure(text=detail)
        if detail:
            self.message.pack(fill='x')
        else:
            self.message.pack_forget()
        if state == 'known':
            self.more.pack(side='right', padx=(8, 0))
        else:
            self.more.pack_forget()
        self.refresh()

    def refresh(self):
        target, full = self.target(), self.mode.get() == 'full'
        exists, game = bool(target and target.exists()), bool(target and (target / GAME).is_file())
        if not self.running and not self.result:
            if not game and self.found not in (None, CHECKING):    # o jogo saiu da pasta depois da verificação
                self.found = None
                self.follow()
            self.action = 'update' if self.task.get() == 'update' else 'resume' if self.found == CURRENT else 'install'
        if self.action == 'update':
            ready = self.validation == 'valid' and older(self.found)
        elif self.action == 'resume':
            ready = full and self.validation not in ('checking', 'known', 'invalid')
        else:
            ready = self.validation == 'valid' and self.found is None and not exists and target.parent.is_dir()
        ready = bool(ready and self.manifest)
        self.go.configure(text='Concluir' if self.result else 'Atualizar' if self.action == 'update' else
                          'Gerar jogo' if not full else 'Retomar' if self.action == 'resume' else 'Instalar')
        self.go.state(['!disabled'] if not self.running and (ready or self.result) else ['disabled'])
        for button in self.tasks.values():
            button.configure(state='disabled' if self.running or self.result else 'normal')
        for widget in self.modes:                              # atualizar não muda o que já está instalado
            widget.state(['disabled'] if self.running or self.result or self.action == 'update' else ['!disabled'])
        if self.running or self.result or not self.manifest:
            return
        if self.found == CHECKING:
            text = 'Verificando o jogo que está na pasta...'
        elif self.found == UNREADABLE:
            text = BUSY_GAME
        elif self.action == 'update':
            text = (f'Tudo pronto para atualizar da {self.found} para a {VERSION}. Feche o jogo antes. O save, o melonDS e o atalho ficam como estão.'
                    if ready else
                    f'A versão {self.found} da tradução está nessa pasta. Selecione a sua ROM japonesa para atualizar para a {VERSION}.'
                    if older(self.found) else
                    f'O jogo nessa pasta já é a versão {VERSION}. Não há nada para atualizar.' if self.found == CURRENT else
                    'O jogo nessa pasta não é uma versão conhecida da tradução ou foi modificado, e por isso não pode ser atualizado. '
                    'Use Nova instalação.' if self.found == UNKNOWN else
                    'O jogo traduzido não foi encontrado nessa pasta. Escolha a pasta onde ele está instalado.' if target else
                    'Escolha a pasta onde o jogo está instalado.')
        elif self.action == 'resume':
            text = ('O jogo traduzido já está nessa pasta. Use Retomar para instalar o melonDS e o atalho.' if full else
                    'O jogo traduzido já está nessa pasta. Para gerar outro, escolha outra pasta.')
        else:
            text = (OTHER_GAME if self.found == UNKNOWN else
                    f'A versão {self.found} já está nessa pasta. Use Atualizar o jogo instalado ou escolha outra pasta.' if older(self.found) else
                    'A pasta de destino já existe. Escolha outro local para preservar o que está nela.' if exists else
                    'Tudo pronto para começar.' if ready else START)
        self.status.set(text)

    def start(self):
        if self.result:
            self.close()
            return
        if self.running or self.go.instate(['disabled']):
            return
        self.running = True
        self.cancel.clear()
        for widget in self.controls:
            widget.state(['disabled'])
        self.place.set()
        self.open_output.state(['disabled'])
        self.stop.pack(side='right', padx=(0, 7))
        self.stop.state(['!disabled'])
        self.refresh()
        Thread(target=self.worker, args=(Path(self.rom.get()), Path(self.destination.get()), self.mode.get() == 'full',
                                         self.action), daemon=True).start()

    def worker(self, rom, target, full, action):
        previous = -1

        def emit(message):
            nonlocal previous
            previous = -1
            self.events.put(('stage', message))

        def progress(done, total):
            nonlocal previous
            percent = min(100, 100 * done // total)
            if percent != previous:
                self.events.put(('progress', percent))
                previous = percent

        try:
            options = {'emit': emit, 'progress': progress, 'cancelled': self.cancel.is_set}
            if action == 'update':
                result = update(self.package_dir, rom, target, **options)
            else:
                result = install(self.package_dir, rom, target, full=full, resume=action == 'resume', desktop=self.desktop, **options)
        except (ValueError, OSError, Cancelled) as exc:
            self.events.put(('finished', (None, str(exc), inspect(target, self.manifest))))
        else:
            self.events.put(('finished', (result, '', CURRENT)))

    desktop = None                                            # os testes trocam, para não criar atalho na área de trabalho

    def poll(self):
        closed = False
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == 'validation':
                    token, state, detail = value
                    if token is self.token:
                        self.update_validation(state, detail)
                elif event == 'folder':
                    token, found = value
                    if token is self.place and not self.running:
                        self.found = found
                        self.follow()
                        self.refresh()
                elif event == 'stage':
                    self.progress.stop()
                    self.progress.configure(mode='indeterminate')
                    self.progress.start(14)
                    self.stage = value
                    self.status.set(value)
                elif event == 'progress':
                    self.progress.stop()
                    self.progress.configure(mode='determinate', value=value)
                    self.status.set(f'{self.stage} {value}%')
                elif self.finish(*value):
                    closed = True
                    return
        except Empty:
            pass
        finally:                                               # um erro num evento não pode deixar a janela sem resposta
            if not closed:
                self.root.after(50, self.poll)

    def finish(self, result, error, found):
        self.running, self.found = False, found
        self.progress.stop()
        self.progress.configure(mode='determinate', value=100 if result else 0)
        self.stop.pack_forget()
        if self.closing:
            self.root.destroy()
            return True
        self.result = result
        if not result:
            for widget in self.controls:
                widget.state(['!disabled'])
        self.refresh()
        if result:
            self.open_output.state(['!disabled'])
            if result[1]:
                self.open_emulator.pack(side='right', padx=(0, 7))
            if self.action == 'update':
                self.status.set('Atualização concluída!' + (' O save continua na pasta, com uma cópia de segurança ao lado.' if result[2] else ''))
            elif result[1]:
                self.status.set('Instalação concluída! Use o atalho na área de trabalho para jogar.')
            else:
                self.status.set('Jogo traduzido gerado e conferido. Ele está na pasta de destino.')
        else:
            if found:
                self.open_output.state(['!disabled'])
            if found == CURRENT and self.action != 'update':
                error += ' O jogo traduzido está salvo na pasta. Use Retomar para continuar.'
            elif older(found) or found == UNREADABLE:
                error += ' O jogo anterior e o save continuam na pasta.'
            self.status.set(error)
        return False

    def cancel_build(self):
        self.cancel.set()
        self.stop.state(['disabled'])
        self.status.set('Cancelando a operação...')

    def show_output(self):
        os.startfile(self.result[0] if self.result else self.destination.get())

    def start_emulator(self):
        try:
            launch(self.result[1], self.result[0] / GAME)
        except OSError as exc:
            messagebox.showerror('melonDS', f'Não foi possível iniciar o melonDS.\n{exc}', parent=self.root)

    def close(self):
        if self.running:
            self.closing = True
            self.cancel_build()
        else:
            self.token.set()
            self.place.set()
            self.root.destroy()
