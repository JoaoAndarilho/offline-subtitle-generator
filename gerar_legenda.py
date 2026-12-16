"""
Gera legendas .srt a partir do áudio de vídeos, usando faster-whisper (offline).
Opcionalmente traduz para português (NLLB, também offline).

Uso:
    python gerar_legenda.py video.mkv [outro.mp4 pasta/ legenda.srt ...] [opções]

Exemplos:
    python gerar_legenda.py "episodio.mkv"
    python gerar_legenda.py pasta_de_videos --modelo medium --idioma en
    python gerar_legenda.py video.mp4 --traduzir --txt
    python gerar_legenda.py legenda_em_ingles.srt --traduzir     (só traduz)
"""
import argparse
import os
import re
import sys
import time
from pathlib import Path

from textos import t

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

EXTENSOES_VIDEO = {".mkv", ".mp4", ".avi", ".mov", ".wmv", ".webm", ".m4v",
                   ".ts", ".flv", ".mp3", ".m4a", ".wav", ".aac", ".flac"}
EXTENSOES_ENTRADA = EXTENSOES_VIDEO | {".srt"}

# Limites de legibilidade de cada legenda
MAX_CHARS_LINHA = 42
MAX_LINHAS = 2
LIMITE_CHARS = MAX_CHARS_LINHA * MAX_LINHAS
MIN_CHARS = 12          # evita legendas com uma palavra solta
MAX_DURACAO = 6.0       # segundos
MIN_DURACAO = 1.0       # tempo mínimo na tela (se não invadir a próxima)
PAUSA_QUEBRA = 0.8      # pausa entre palavras que sempre separa legendas

MODELOS = ["tiny", "base", "small", "medium", "large-v3", "turbo"]


class Cancelado(Exception):
    pass


def _compat_pyav():
    """PyAV >= 15 removeu o argumento 'metadata_errors' que o faster-whisper ainda usa."""
    import av
    if getattr(av.open, "_compat", False):
        return
    original = av.open

    def open_compat(*a, **kw):
        try:
            return original(*a, **kw)
        except TypeError as e:
            if "metadata_errors" not in str(e):
                raise
            kw.pop("metadata_errors", None)
            return original(*a, **kw)

    open_compat._compat = True
    av.open = open_compat


# ------------------------------------------------------------------ formato SRT
def formatar_tempo(segundos: float) -> str:
    ms = int(round(max(0.0, segundos) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _ler_tempo(t: str) -> float:
    h, m, resto = t.strip().replace(".", ",").split(":")
    s, ms = resto.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def quebrar_linhas(texto: str) -> str:
    """Divide o texto em até 2 linhas equilibradas, preferindo quebrar após pontuação."""
    if len(texto) <= MAX_CHARS_LINHA:
        return texto
    palavras = texto.split()
    melhor, melhor_custo = texto, None
    for i in range(1, len(palavras)):
        a, b = " ".join(palavras[:i]), " ".join(palavras[i:])
        custo = abs(len(a) - len(b))
        if max(len(a), len(b)) > MAX_CHARS_LINHA:
            custo += 100
        if a[-1] in ",;:.?!":
            custo -= 8
        if melhor_custo is None or custo < melhor_custo:
            melhor, melhor_custo = f"{a}\n{b}", custo
    return melhor


def escrever_srt(legendas, caminho: Path):
    n = 0
    with open(caminho, "w", encoding="utf-8") as f:
        for ini, fim, texto in legendas:
            texto = texto.strip()
            if not texto:
                continue
            n += 1
            f.write(f"{n}\n{formatar_tempo(ini)} --> {formatar_tempo(fim)}\n"
                    f"{quebrar_linhas(texto)}\n\n")


def escrever_txt(legendas, caminho: Path):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write("\n".join(t for _, _, t in legendas if t.strip()) + "\n")


def ler_srt(caminho: Path):
    """Lê um .srt e devolve [(inicio, fim, texto_em_uma_linha), ...]."""
    bruto = Path(caminho).read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            conteudo = bruto.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    legendas = []
    for bloco in re.split(r"\r?\n\s*\r?\n", conteudo.strip()):
        linhas = [l for l in bloco.splitlines() if l.strip()]
        idx = next((i for i, l in enumerate(linhas) if "-->" in l), None)
        if idx is None:
            continue
        ini, fim = (_ler_tempo(x.split()[0]) for x in linhas[idx].split("-->"))
        texto = " ".join(re.sub(r"<[^>]+>|\{[^}]+\}", "", l).strip() for l in linhas[idx + 1:])
        if texto.strip():
            legendas.append((ini, fim, texto.strip()))
    return legendas


def caminho_traducao(arq: Path) -> Path:
    return arq.with_name(arq.stem + ".pt.srt")


# ---------------------------------------------------- montagem das legendas
def _texto(ws):
    return " ".join(w[2] for w in ws)


def _dividir(ws):
    """Divide recursivamente uma frase em legendas equilibradas.

    Escolhe o ponto de corte que melhor equilibra os dois lados, preferindo
    pontuação e pausas, e penaliza cortes que deixariam pedaços minúsculos."""
    txt = _texto(ws)
    if len(ws) <= 1 or (len(txt) <= LIMITE_CHARS and ws[-1][1] - ws[0][0] <= MAX_DURACAO):
        return [ws]
    total = len(txt)
    melhor_i, melhor_custo = 0, None
    acc = 0
    for i in range(len(ws) - 1):
        acc += len(ws[i][2]) + (1 if i else 0)
        esq, dir_ = acc, total - acc - 1
        custo = abs(esq - dir_) / total
        fim = ws[i][2][-1]
        if fim in ".?!…":
            custo -= 0.45
        elif fim in ",;:":
            custo -= 0.25
        custo -= min(ws[i + 1][0] - ws[i][1], 1.0) * 0.4   # pausa entre as palavras
        if esq < MIN_CHARS or dir_ < MIN_CHARS:
            custo += 1.0
        if melhor_custo is None or custo < melhor_custo:
            melhor_i, melhor_custo = i, custo
    return _dividir(ws[:melhor_i + 1]) + _dividir(ws[melhor_i + 1:])


def _cabe(a, b):
    return (len(a[2]) + 1 + len(b[2]) <= LIMITE_CHARS
            and max(a[1], b[1]) - min(a[0], b[0]) <= MAX_DURACAO
            and b[0] - a[1] <= PAUSA_QUEBRA)


def _juntar_fragmentos(legendas):
    """Gruda legendas minúsculas (1-2 palavras) na vizinha, quando couber."""
    saida = []
    i = 0
    while i < len(legendas):
        atual = legendas[i]
        pequeno = len(atual[2]) < MIN_CHARS and len(atual[2].split()) <= 2
        if pequeno:
            prox = legendas[i + 1] if i + 1 < len(legendas) else None
            ant = saida[-1] if saida else None
            # sem fim de frase ("Well,", "And"): provavelmente começa a próxima
            if prox and atual[2][-1] not in ".?!…" and _cabe(atual, prox):
                legendas[i + 1] = (atual[0], prox[1], f"{atual[2]} {prox[2]}")
                i += 1
                continue
            if ant and ant[2][-1] not in ".?!…" and _cabe(ant, atual):
                saida[-1] = (ant[0], atual[1], f"{ant[2]} {atual[2]}")
                i += 1
                continue
        saida.append(atual)
        i += 1
    return saida


def _ajustar_tempos(legendas):
    """Garante tempo mínimo na tela sem sobrepor a legenda seguinte."""
    saida = []
    for i, (ini, fim, txt) in enumerate(legendas):
        if fim - ini < MIN_DURACAO:
            limite = legendas[i + 1][0] - 0.05 if i + 1 < len(legendas) else ini + MIN_DURACAO
            fim = max(fim, min(ini + MIN_DURACAO, limite))
        saida.append((ini, fim, txt))
    return saida


def agrupar_palavras(segmentos, duracao_total, progresso=None, cancelar=None):
    """Transforma os segmentos do Whisper em legendas curtas e legíveis.

    progresso(pct, segundos): chamado a cada segmento transcrito.
    cancelar(): se retornar True, interrompe com Cancelado.
    """
    legendas = []
    for seg in segmentos:
        if cancelar and cancelar():
            raise Cancelado()
        if progresso and duracao_total:
            progresso(min(100.0, seg.end / duracao_total * 100), seg.end)

        palavras = [(w.start, w.end, w.word.strip()) for w in (seg.words or []) if w.word.strip()]
        if not palavras:
            if seg.text.strip():
                legendas.append((seg.start, seg.end, seg.text.strip()))
            continue

        # separa em frases nas pausas longas e em fins de frase (quando a legenda
        # ficaria longa — geralmente são falas diferentes); depois divide cada
        # frase de forma equilibrada
        frase = [palavras[0]]
        for i, w in enumerate(palavras[1:], 1):
            resto = len(_texto(palavras[i:]))
            fim_frase = (frase[-1][2][-1] in ".?!…"
                         and len(_texto(frase)) >= 8 and resto >= 8
                         and len(_texto(frase)) + 1 + resto > MAX_CHARS_LINHA)
            if w[0] - frase[-1][1] > PAUSA_QUEBRA or fim_frase:
                legendas += [(p[0][0], p[-1][1], _texto(p)) for p in _dividir(frase)]
                frase = []
            frase.append(w)
        legendas += [(p[0][0], p[-1][1], _texto(p)) for p in _dividir(frase)]

    return _ajustar_tempos(_juntar_fragmentos(legendas))


# ------------------------------------------------------------- transcrição
def carregar_modelo(nome="small", log=print, progresso=None, cancelar=None):
    """Carrega o modelo do computador; só baixa (uma única vez) se não existir.

    progresso(pct, texto): andamento do download, se houver.
    """
    _compat_pyav()
    import baixar
    from faster_whisper import WhisperModel
    from faster_whisper.utils import _MODELS

    def abrir(origem, **kw):
        return WhisperModel(origem, device="cpu", compute_type="int8", **kw)

    repo = _MODELS.get(nome)
    if repo is None:              # caminho de uma pasta com modelo próprio
        return abrir(nome)
    if baixar.ja_baixado(repo):
        return abrir(str(baixar.pasta_do_repo(repo)))
    try:                          # cache antigo do Hugging Face (downloads anteriores)
        return abrir(nome, local_files_only=True)
    except Exception:
        pass
    log(t("Modelo '{nome}' não está no computador.", nome=nome))
    pasta = baixar.baixar_repo(
        repo, obrigatorios=["config.json", "model.bin", "tokenizer.json"],
        opcionais=["vocabulary.txt", "vocabulary.json", "preprocessor_config.json"],
        progresso=progresso, cancelar=cancelar, log=log)
    return abrir(str(pasta))


def transcrever(modelo, arquivo, idioma=None, progresso=None, cancelar=None):
    """Transcreve um vídeo/áudio. Retorna (legendas, info)."""
    segmentos, info = modelo.transcribe(
        str(arquivo),
        language=idioma or None,
        word_timestamps=True,
        vad_filter=True,                   # ignora silêncio/música → menos "alucinação"
        vad_parameters={"min_silence_duration_ms": 500},
        condition_on_previous_text=False,  # evita repetições em loop
    )
    return agrupar_palavras(segmentos, info.duration, progresso, cancelar), info


def coletar_arquivos(entradas):
    arquivos = []
    for e in entradas:
        p = Path(e)
        if p.is_dir():
            arquivos += sorted(x for x in p.iterdir()
                               if x.suffix.lower() in EXTENSOES_VIDEO)
        elif p.is_file() and p.suffix.lower() in EXTENSOES_ENTRADA:
            arquivos.append(p)
        else:
            print(f"Aviso: ignorado: {e}")
    return arquivos


def processar(arq, *, idioma=None, traduzir=False, txt=False, sobrescrever=False,
              obter_modelo, obter_tradutor=None, log=print, progresso=None, cancelar=None):
    """Processa um arquivo (vídeo ou .srt). Usado pelo app e pela linha de comando.

    obter_modelo()/obter_tradutor(): devolvem os modelos (carregados sob demanda).
    progresso(fase, pct): fase é "transcrevendo" ou "traduzindo".
    Retorna um texto curto com o resultado.
    """
    eh_srt = arq.suffix.lower() == ".srt"
    saida = arq if eh_srt else arq.with_suffix(".srt")
    resultado = []

    if eh_srt or (saida.exists() and not sobrescrever):
        if not traduzir:
            log(t("[pulado] {nome} já existe (marque sobrescrever)", nome=saida.name))
            return t("pulado (já tem .srt)")
        legendas = ler_srt(saida)
        idioma = idioma or "en"
        log(t("usando {nome} existente ({n} legendas, idioma: {idioma})",
              nome=saida.name, n=len(legendas), idioma=idioma))
    else:
        legendas, info = transcrever(
            obter_modelo(), arq, idioma,
            (lambda pct, s: progresso(t("transcrevendo"), pct)) if progresso else None,
            cancelar)
        if progresso:
            progresso(t("transcrevendo"), 100)
        if not idioma:
            log(t("idioma detectado: {idioma} ({prob})", idioma=info.language,
                  prob=f"{info.language_probability:.0%}"))
        idioma = info.language
        escrever_srt(legendas, saida)
        if txt:
            escrever_txt(legendas, saida.with_suffix(".txt"))
        log(t("OK: {nome} — {n} legendas", nome=saida.name, n=len(legendas)))
        resultado.append(".srt")

    if traduzir:
        destino = caminho_traducao(saida)
        if idioma == "pt":
            log(t("já está em português — tradução desnecessária"))
        elif destino.exists() and not sobrescrever:
            log(t("[pulado] {nome} já existe", nome=destino.name))
        else:
            trad = obter_tradutor().traduzir_legendas(
                legendas, idioma,
                (lambda pct: progresso(t("traduzindo"), pct)) if progresso else None,
                cancelar)
            escrever_srt(trad, destino)
            if txt:
                escrever_txt(trad, destino.with_suffix(".txt"))
            log(f"OK: {destino.name}")
            resultado.append(".pt.srt")

    return t("pronto: {itens}", itens=" + ".join(resultado)) if resultado else t("nada a fazer")


# ---------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="Gera legendas .srt a partir de vídeos (offline).")
    ap.add_argument("entradas", nargs="+", help="vídeos, pastas ou .srt (para só traduzir)")
    ap.add_argument("--modelo", default="small",
                    help="tiny, base, small, medium, large-v3, turbo (padrão: small)")
    ap.add_argument("--idioma", default=None,
                    help="código do idioma falado (en, pt, es...). Padrão: detectar")
    ap.add_argument("--traduzir", action="store_true",
                    help="gera também NOME.pt.srt traduzido para português")
    ap.add_argument("--txt", action="store_true", help="gera também um .txt só com o texto")
    ap.add_argument("--sobrescrever", action="store_true", help="refaz se o .srt já existir")
    args = ap.parse_args()

    arquivos = coletar_arquivos(args.entradas)
    if not arquivos:
        print("Nenhum arquivo encontrado.")
        return 1

    cache = {}

    def obter_modelo():
        if "modelo" not in cache:
            print(f"Carregando modelo '{args.modelo}'...")
            cache["modelo"] = carregar_modelo(
                args.modelo, progresso=lambda pct, txt: print(f"\r  {txt}   ", end="", flush=True))
            print()
        return cache["modelo"]

    def obter_tradutor():
        if "tradutor" not in cache:
            from traducao import Tradutor
            print("Carregando modelo de tradução...")
            cache["tradutor"] = Tradutor(
                progresso=lambda pct, txt: print(f"\r  {txt}   ", end="", flush=True))
            print()
        return cache["tradutor"]

    def progresso(fase, pct):
        print(f"\r  {fase} {pct:5.1f}%", end="", flush=True)
        if pct >= 100:
            print()

    falhas = 0
    for arq in arquivos:
        print(f"\n>> {arq.name}")
        t0 = time.time()
        try:
            processar(arq, idioma=args.idioma, traduzir=args.traduzir, txt=args.txt,
                      sobrescrever=args.sobrescrever, obter_modelo=obter_modelo,
                      obter_tradutor=obter_tradutor, log=lambda m: print(f"\n  {m}"),
                      progresso=progresso)
            print(f"  tempo: {(time.time() - t0) / 60:.1f} min")
        except Exception as e:
            falhas += 1
            print(f"\n  ERRO em {arq.name}: {e}")

    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
