"""Instalador da tradução PT-BR de Metal Max 2 Reloaded."""

from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from time import monotonic, sleep

from mm2r_installer.core import Cancelled, install, update


def diagnose_interface(package, args):
    from mm2r_installer.gui import Window, new_root

    root = new_root()
    try:
        app = Window(root, package)
        if args.modo:
            app.mode.set(args.modo)
        if args.saida:
            app.destination.set(str(args.saida))
        if args.rom:
            app.select_rom(args.rom)
        deadline = monotonic() + 60
        while (app.validation == 'checking' or app.found == 'verificando') and monotonic() < deadline:
            root.update()
            sleep(0.04)
        root.update()
        return {
            'tamanho': [root.winfo_width(), root.winfo_height()], 'tela': [root.winfo_screenwidth(), root.winfo_screenheight()],
            'fonte': app.family, 'rolagem': bool(app.scroll.winfo_ismapped()),
            'botao': app.go.cget('text'), 'botao_visivel': bool(app.go.winfo_viewable()),
            'botao_habilitado': not app.go.instate(['disabled']), 'validacao': app.validation, 'pasta': app.found, 'selo': app.badge.cget('text'),
            'mensagem': app.error.cget('text'), 'mais_informacoes': bool(app.more.winfo_viewable()), 'situacao': app.status.get(),
        }
    finally:
        root.destroy()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--diagnostico', choices=('interface', 'instalar', 'retomar', 'atualizar'))
    parser.add_argument('--modo', choices=('rom', 'full'))
    for name in ('rom', 'saida', 'relatorio', 'desktop', 'pacotes'):
        parser.add_argument('--' + name, type=Path)
    args = parser.parse_args()
    frozen = getattr(sys, 'frozen', False)
    package = args.pacotes or (Path(sys._MEIPASS) / 'traducao' if frozen else
                              Path(__file__).resolve().parent.parent / '09_DISTRIBUICAO/instalador')
    if args.diagnostico:
        if args.relatorio is None:
            parser.error('Informe --relatorio para o diagnóstico.')
        report = {'empacotado': frozen}
        try:
            if args.diagnostico == 'interface':
                report.update(diagnose_interface(package, args))
            else:
                resume = args.diagnostico == 'retomar'
                if not args.saida or not (resume or args.rom):
                    raise ValueError('Informe o destino e, para uma nova instalação, a ROM original.')
                steps = report['etapas'] = []
                if args.diagnostico == 'atualizar':
                    result = update(package, args.rom, args.saida, emit=steps.append)
                else:
                    result = install(package, args.rom, args.saida, full=args.modo == 'full', resume=resume,
                                     desktop=args.desktop, emit=steps.append)
                last = 'copia_do_save' if args.diagnostico == 'atualizar' else 'atalho'
                report['saida'], report['melonds'], report[last] = (str(p) if p else None for p in result)
        except (ValueError, OSError, Cancelled) as exc:
            report.update(ok=False, erro=str(exc))
        else:
            report['ok'] = True
        args.relatorio.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        return 0 if report['ok'] else 1
    from mm2r_installer.gui import Window, new_root

    root = new_root()
    Window(root, package)
    root.mainloop()
    return 0


if __name__ == '__main__':
    sys.exit(main())
