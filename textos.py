"""
Textos da interface em português e inglês.

O texto em português é a própria chave: t("Abrir pasta"). Para acrescentar uma
mensagem, use t("...") no código e inclua a tradução em EN. Sem tradução, o
texto aparece em português.
"""
import json
import os
import sys
from pathlib import Path

IDIOMAS_UI = {"pt": "Português", "en": "English"}


def _pasta_dados():
    """Pasta do app fora de pastas sincronizadas (OneDrive/iCloud): config e modelos."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "GeradorLegendas"


PASTA_DADOS = _pasta_dados()
ARQ_CONFIG = PASTA_DADOS / "config.json"

EN = {
    # janela
    "Gerador de Legendas — offline": "Subtitle Generator — offline",
    "Vídeos": "Videos",
    "Arquivo": "File",
    "Status": "Status",
    "Adicionar vídeos…": "Add videos…",
    "Adicionar pasta…": "Add folder…",
    "Remover": "Remove",
    "Limpar": "Clear",
    "Abrir pasta": "Open folder",
    "Opções": "Options",
    "Modelo:": "Model:",
    "Idioma falado:": "Spoken language:",
    "Gerar também .txt (só o texto)": "Also create .txt (text only)",
    "Sobrescrever .srt existentes": "Overwrite existing .srt files",
    "Traduzir para português (gera NOME.pt.srt)": "Translate to Portuguese (creates NAME.pt.srt)",
    "Dica: adicione um .srt pronto para só traduzir.": "Tip: add an existing .srt to translate it only.",
    "▶  Gerar legendas": "▶  Generate subtitles",
    "Cancelar": "Cancel",
    "Registro": "Log",
    "Pronto. 100% local — nada é enviado para a internet.":
        "Ready. 100% local — nothing is sent to the internet.",
    # idiomas falados
    "Detectar automaticamente": "Detect automatically",
    "Inglês (en)": "English (en)",
    "Português (pt)": "Portuguese (pt)",
    "Espanhol (es)": "Spanish (es)",
    "Francês (fr)": "French (fr)",
    "Italiano (it)": "Italian (it)",
    "Alemão (de)": "German (de)",
    "Japonês (ja)": "Japanese (ja)",
    "Coreano (ko)": "Korean (ko)",
    "Chinês (zh)": "Chinese (zh)",
    "Russo (ru)": "Russian (ru)",
    # dicas dos modelos
    "mais rápido, menos preciso (~75 MB)": "fastest, least accurate (~75 MB)",
    "rápido (~145 MB)": "fast (~145 MB)",
    "equilíbrio recomendado p/ CPU (~480 MB)": "recommended balance for CPU (~480 MB)",
    "mais preciso, ~2-3x mais lento (~1.5 GB)": "more accurate, ~2-3x slower (~1.5 GB)",
    "o mais preciso, bem lento em CPU (~3 GB)": "most accurate, very slow on CPU (~3 GB)",
    "quase large-v3, mais rápido (~1.6 GB)": "close to large-v3, faster (~1.6 GB)",
    # diálogos
    "Escolha os vídeos (ou legendas .srt para traduzir)": "Choose videos (or .srt subtitles to translate)",
    "Escolha a pasta com vídeos": "Choose the folder with videos",
    "Vídeos e áudios": "Video and audio",
    "Legendas": "Subtitles",
    "Todos os arquivos": "All files",
    "Nada para fazer": "Nothing to do",
    "Adicione pelo menos um vídeo.": "Add at least one video.",
    "Erro": "Error",
    "Sair": "Quit",
    "Há uma transcrição em andamento. Sair mesmo assim?": "A transcription is in progress. Quit anyway?",
    # status e andamento
    "legenda (só traduzir)": "subtitle (translate only)",
    "já tem .srt": "already has .srt",
    "aguardando": "waiting",
    "processando…": "processing…",
    "transcrevendo": "transcribing",
    "traduzindo": "translating",
    "cancelado": "cancelled",
    "ERRO": "ERROR",
    "ERRO: {erro}": "ERROR: {erro}",
    "pronto: {itens}": "done: {itens}",
    "pulado (já tem .srt)": "skipped (already has .srt)",
    "nada a fazer": "nothing to do",
    "falta ~{tempo}": "~{tempo} left",
    "Cancelando… (termina o trecho atual)": "Cancelling… (finishing the current part)",
    "Cancelado.": "Cancelled.",
    "Concluído.": "Finished.",
    "cancelado — o arquivo em andamento não foi salvo.": "cancelled — the file in progress was not saved.",
    "Carregando modelo de transcrição '{nome}'…": "Loading transcription model '{nome}'…",
    "Carregando modelo de tradução…": "Loading translation model…",
    "Modelo '{nome}': {texto}": "Model '{nome}': {texto}",
    "Tradutor: {texto}": "Translator: {texto}",
    # motor
    "[pulado] {nome} já existe (marque sobrescrever)": "[skipped] {nome} already exists (tick overwrite)",
    "[pulado] {nome} já existe": "[skipped] {nome} already exists",
    "usando {nome} existente ({n} legendas, idioma: {idioma})":
        "using existing {nome} ({n} subtitles, language: {idioma})",
    "idioma detectado: {idioma} ({prob})": "detected language: {idioma} ({prob})",
    "OK: {nome} — {n} legendas": "OK: {nome} — {n} subtitles",
    "já está em português — tradução desnecessária": "already in Portuguese — no translation needed",
    "Modelo '{nome}' não está no computador.": "Model '{nome}' is not on this computer.",
    "Modelo de tradução não está no computador (~620 MB).":
        "The translation model is not on this computer (~620 MB).",
    # download
    "Baixando {repo} para {pasta} (só desta vez)...": "Downloading {repo} to {pasta} (one time only)...",
    "baixando {arquivo}: {feito} de {total} MB": "downloading {arquivo}: {feito} of {total} MB",
    "Download concluído.": "Download finished.",
    "Servidor ocupado ({codigo}). Tentando de novo em {s}s ({n}/{max})...":
        "Server busy ({codigo}). Retrying in {s}s ({n}/{max})...",
    "Conexão falhou ({erro}). Tentando de novo em {s}s...": "Connection failed ({erro}). Retrying in {s}s...",
    "Falha ao baixar {arquivo}: HTTP {codigo}": "Failed to download {arquivo}: HTTP {codigo}",
    "Sem conexão para baixar {arquivo}: {erro}": "No connection to download {arquivo}: {erro}",
    "Arquivo {arquivo} não encontrado em {repo}": "File {arquivo} not found in {repo}",
}

_atual = "pt"


class Msg(str):
    """Texto já traduzido que lembra a chave, para poder trocar de idioma depois."""
    chave: str
    dados: dict


def t(chave, **dados):
    modelo = EN.get(chave, chave) if _atual == "en" else chave
    msg = Msg(modelo.format(**dados) if dados else modelo)
    msg.chave, msg.dados = chave, dados
    return msg


def retraduzir(msg):
    """Refaz uma Msg no idioma atual; textos comuns voltam como estão."""
    if isinstance(msg, Msg):
        return t(msg.chave, **{k: retraduzir(v) for k, v in msg.dados.items()})
    return msg


def idioma_atual():
    return _atual


def definir_idioma(codigo):
    global _atual
    _atual = codigo if codigo in IDIOMAS_UI else "pt"


def carregar_preferencia():
    try:
        definir_idioma(json.loads(ARQ_CONFIG.read_text(encoding="utf-8")).get("idioma_ui"))
    except (OSError, ValueError, AttributeError):
        definir_idioma("pt")


def salvar_preferencia():
    try:
        ARQ_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        ARQ_CONFIG.write_text(json.dumps({"idioma_ui": _atual}), encoding="utf-8")
    except OSError:
        pass  # sem gravar a preferência o app continua funcionando
