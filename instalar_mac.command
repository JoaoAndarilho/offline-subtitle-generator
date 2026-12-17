#!/bin/bash
# Instala o Gerador de Legendas no macOS (Apple Silicon ou Intel). Rode uma vez:
# dois cliques neste arquivo (ou, no Terminal: ./instalar_mac.command).
cd "$(dirname "$0")" || exit 1

DADOS="$HOME/Library/Application Support/GeradorLegendas"
VENV="$DADOS/venv"   # fora da pasta do projeto: não colide com o .venv do Windows
                     # nem é sincronizado pelo OneDrive/iCloud

fechar() { echo; read -r -p "Tecle Enter para fechar." _; exit "$1"; }

# Pythons do python.org e do Homebrew, mesmo se o PATH do Terminal não os tiver
export PATH="/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:$PATH"

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
    p=$(command -v "$c" 2>/dev/null) || continue
    # O python3 da Apple (/usr/bin) vem com Tk 8.5, que não funciona bem com o app.
    [ "$p" = /usr/bin/python3 ] && continue
    if "$p" -c 'import sys, tkinter; assert sys.version_info >= (3, 10) and tkinter.TkVersion >= 8.6' 2>/dev/null; then
        PY="$p"; break
    fi
done

if [ -z "$PY" ]; then
    echo "Não encontrei um Python 3.10 ou mais novo com Tk 8.6."
    echo
    echo "Instale um destes e rode este instalador de novo:"
    echo "  - Python de https://www.python.org/downloads/macos/ (já vem com Tk), ou"
    echo "  - Homebrew:  brew install python@3.12 python-tk@3.12"
    fechar 1
fi

echo "Usando $PY ($("$PY" -V 2>&1))"
if [ "$(uname -m)" = arm64 ] && [ "$("$PY" -c 'import platform; print(platform.machine())')" != arm64 ]; then
    echo "Aviso: este Python é para Intel e vai rodar emulado (Rosetta), bem mais lento."
    echo "Prefira o instalador universal do python.org ou o Homebrew em /opt/homebrew."
fi

mkdir -p "$DADOS" || fechar 1
if [ ! -x "$VENV/bin/python" ]; then
    echo "Criando o ambiente em $VENV ..."
    "$PY" -m venv "$VENV" || fechar 1
fi
echo "Instalando dependências (alguns minutos na primeira vez)..."
"$VENV/bin/python" -m pip install --upgrade pip || fechar 1
"$VENV/bin/python" -m pip install -r requirements.txt || fechar 1
chmod +x ./*.command

echo
echo "Pronto! Abra o app com dois cliques em app_legendas.command."
echo "Os modelos são baixados uma vez, no primeiro uso, para:"
echo "  $DADOS/modelos"
fechar 0
