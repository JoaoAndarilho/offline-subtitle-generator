#!/bin/bash
# Versão de linha de comando no macOS. Dois cliques e arraste vídeos, pastas ou
# .srt para a janela do Terminal; ou rode: ./gerar_legenda.command video.mp4 --traduzir
cd "$(dirname "$0")" || exit 1
PY="$HOME/Library/Application Support/GeradorLegendas/venv/bin/python"
if [ ! -x "$PY" ]; then
    echo "O app ainda não foi instalado: dê dois cliques em instalar_mac.command."
    read -r -p "Tecle Enter para fechar." _
    exit 1
fi

if [ $# -eq 0 ]; then
    echo "Arraste vídeos, pastas ou arquivos .srt para esta janela e tecle Enter:"
    read -r linha
    # O Terminal escreve os caminhos arrastados já com escape do shell.
    eval "set -- $linha"
    [ $# -eq 0 ] && exit 0
    read -r -p "Traduzir para português? [s/N] " resp
    case "$resp" in [sS]*) set -- "$@" --traduzir ;; esac
fi

"$PY" gerar_legenda.py "$@"
echo
read -r -p "Tecle Enter para fechar." _
