"""
Download dos modelos (uma única vez), direto dos arquivos no Hugging Face.

Evita a API de listagem do Hub (que tem limite baixo para acesso anônimo e
causava "429 Too Many Requests"), tenta de novo automaticamente, retoma
downloads interrompidos e informa o progresso.

Os modelos ficam em %LOCALAPPDATA%\\GeradorLegendas\\modelos no Windows e em
~/Library/Application Support/GeradorLegendas/modelos no macOS.
"""
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from textos import PASTA_DADOS, t

PASTA_MODELOS = PASTA_DADOS / "modelos"
URL = "https://huggingface.co/{repo}/resolve/main/{arquivo}"
MARCA_COMPLETO = ".completo"
TENTATIVAS = 8
BLOCO = 1024 * 1024


def pasta_do_repo(repo: str) -> Path:
    return PASTA_MODELOS / repo.replace("/", "--")


def ja_baixado(repo: str) -> bool:
    return (pasta_do_repo(repo) / MARCA_COMPLETO).exists()


def _baixar_arquivo(repo, arquivo, destino: Path, progresso, cancelar, log):
    parcial = destino.with_name(destino.name + ".part")
    for tentativa in range(1, TENTATIVAS + 1):
        ja = parcial.stat().st_size if parcial.exists() else 0
        req = urllib.request.Request(URL.format(repo=repo, arquivo=arquivo),
                                     headers={"User-Agent": "gerador-legendas/1.0"})
        if ja:
            req.add_header("Range", f"bytes={ja}-")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                if ja and resp.status != 206:   # servidor ignorou o Range: recomeça
                    ja = 0
                total = ja + int(resp.headers.get("Content-Length") or 0)
                with open(parcial, "ab" if ja else "wb") as f:
                    feito = ja
                    while True:
                        if cancelar and cancelar():
                            from gerar_legenda import Cancelado
                            raise Cancelado()
                        bloco = resp.read(BLOCO)
                        if not bloco:
                            break
                        f.write(bloco)
                        feito += len(bloco)
                        if progresso and total:
                            progresso(arquivo, feito, total)
            parcial.replace(destino)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            if e.code == 416:                    # já estava completo
                parcial.replace(destino)
                return True
            if e.code in (429, 500, 502, 503, 504) and tentativa < TENTATIVAS:
                espera = int(e.headers.get("Retry-After") or 0) or min(300, 10 * 2 ** (tentativa - 1))
                log(t("Servidor ocupado ({codigo}). Tentando de novo em {s}s ({n}/{max})...",
                      codigo=e.code, s=espera, n=tentativa, max=TENTATIVAS - 1))
                _dormir(espera, cancelar)
                continue
            raise RuntimeError(t("Falha ao baixar {arquivo}: HTTP {codigo}",
                                 arquivo=arquivo, codigo=e.code)) from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if tentativa < TENTATIVAS:
                espera = min(120, 5 * 2 ** (tentativa - 1))
                log(t("Conexão falhou ({erro}). Tentando de novo em {s}s...", erro=e, s=espera))
                _dormir(espera, cancelar)
                continue
            raise RuntimeError(t("Sem conexão para baixar {arquivo}: {erro}",
                                 arquivo=arquivo, erro=e)) from e
    return False


def _dormir(segundos, cancelar):
    fim = time.time() + segundos
    while time.time() < fim:
        if cancelar and cancelar():
            from gerar_legenda import Cancelado
            raise Cancelado()
        time.sleep(0.5)


def baixar_repo(repo, obrigatorios, opcionais=(), progresso=None, cancelar=None, log=print):
    """Baixa os arquivos de um repositório e devolve a pasta local.

    progresso(pct, texto) recebe o andamento do download.
    """
    pasta = pasta_do_repo(repo)
    if ja_baixado(repo):
        return pasta
    pasta.mkdir(parents=True, exist_ok=True)
    log(t("Baixando {repo} para {pasta} (só desta vez)...", repo=repo, pasta=pasta))

    def prog_arquivo(arquivo, feito, total):
        if progresso:
            progresso(feito / total * 100,
                      t("baixando {arquivo}: {feito} de {total} MB", arquivo=arquivo,
                        feito=f"{feito / 2**20:.0f}", total=f"{total / 2**20:.0f}"))

    for arq in list(obrigatorios) + list(opcionais):
        destino = pasta / arq
        if destino.exists():
            continue
        ok = _baixar_arquivo(repo, arq, destino, prog_arquivo, cancelar, log)
        if not ok and arq in obrigatorios:
            raise RuntimeError(t("Arquivo {arquivo} não encontrado em {repo}", arquivo=arq, repo=repo))
    (pasta / MARCA_COMPLETO).write_text("ok")
    log(t("Download concluído."))
    return pasta
