#!/bin/bash
# Abre o Gerador de Legendas no macOS. Instale antes com instalar_mac.command.
cd "$(dirname "$0")" || exit 1
DADOS="$HOME/Library/Application Support/GeradorLegendas"
PY="$DADOS/venv/bin/python"
if [ ! -x "$PY" ]; then
    echo "O app ainda não foi instalado: dê dois cliques em instalar_mac.command."
    read -r -p "Tecle Enter para fechar." _
    exit 1
fi
# Roda solto do Terminal: pode fechar esta janela. Erros vão para app.log.
nohup "$PY" app_legendas.py "$@" >"$DADOS/app.log" 2>&1 &
echo "App aberto. Pode fechar esta janela."
