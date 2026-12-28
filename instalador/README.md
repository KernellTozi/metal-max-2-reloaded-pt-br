# Metal Max 2 Reloaded — Instalador da tradução PT-BR

Código do instalador para Windows x64. Kernell Tozi, 2026. GPL-3.0-only (`LICENSE`); outras licenças em `licencas/`.

- `main.py`: entrada e diagnósticos. `mm2r_installer/gui.py`: janela. `core.py`: verificação e montagem. `patch.py`: leitor de BPS.
- `melonds.py`: baixa o melonDS oficial com versão, tamanho e SHA-256 fixos, e grava um perfil portátil. `windows.py`: atalho.
- `pacote.py`: SHA-256 do único manifesto de tradução que o instalador aceita.

A ROM é conferida por tamanho e SHA-256 antes de tudo. O resultado é relido e conferido antes de aparecer no destino.

## Compilar

Windows x64 e Python 3.13 com Tcl/Tk. A pasta `pacote/` precisa ter `manifesto.json`, o `.bps` da mesma versão, `LEIA-ME.txt` e `licencas/`.
Na versão publicada do código só falta o `.bps`, que é distribuído ao lado.

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary :all: -r requirements-build.txt
& .\.venv\Scripts\python.exe -m unittest discover -s tests
.\compilar.ps1
```

Para abrir sem compilar: `python main.py --pacotes pacote`.

O resultado fica em `dist/`. Para conferir o executável sem abrir a janela:

```powershell
.\dist\Instalador_MetalMax2R_PTBR.exe --diagnostico instalar --modo rom --rom ROM.nds --saida PASTA_NOVA --relatorio relatorio.json
```
