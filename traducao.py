"""
Tradução offline de legendas para português (pt-BR).

Usa o modelo NLLB-200 (Meta), versão 600M já convertida para CTranslate2/int8,
rodando na CPU. O modelo (~620 MB) é baixado uma única vez para o cache do
Hugging Face; depois disso tudo funciona sem internet.

Obs.: a licença do NLLB-200 é CC-BY-NC 4.0 (uso não comercial).
"""
import re

from textos import t

REPO_MODELO = "JustFrederik/nllb-200-distilled-600M-ct2-int8"
DESTINO = "por_Latn"

# código do Whisper -> código NLLB
IDIOMAS_NLLB = {
    "en": "eng_Latn", "es": "spa_Latn", "fr": "fra_Latn", "it": "ita_Latn",
    "de": "deu_Latn", "nl": "nld_Latn", "pl": "pol_Latn", "ru": "rus_Cyrl",
    "uk": "ukr_Cyrl", "tr": "tur_Latn", "sv": "swe_Latn", "da": "dan_Latn",
    "no": "nob_Latn", "fi": "fin_Latn", "cs": "ces_Latn", "ro": "ron_Latn",
    "hu": "hun_Latn", "el": "ell_Grek", "he": "heb_Hebr", "ar": "arb_Arab",
    "hi": "hin_Deva", "ja": "jpn_Jpan", "ko": "kor_Hang", "zh": "zho_Hans",
    "th": "tha_Thai", "vi": "vie_Latn", "id": "ind_Latn", "ca": "cat_Latn",
    "pt": "por_Latn",
}

# Ajustes de português europeu -> brasileiro (o NLLB mistura as duas variantes).
# Formas de "tu" -> "você" (3ª pessoa).
_VERBOS_TU = {
    "estás": "está", "és": "é", "vais": "vai", "tens": "tem", "podes": "pode",
    "queres": "quer", "sabes": "sabe", "fazes": "faz", "precisas": "precisa",
    "consegues": "consegue", "dizes": "diz", "vês": "vê", "achas": "acha",
    "pensas": "pensa", "gostas": "gosta", "conheces": "conhece", "lembras": "lembra",
    "deves": "deve", "falas": "fala", "sentes": "sente", "ficas": "fica",
    "estavas": "estava", "eras": "era", "tinhas": "tinha", "foste": "foi",
    "fizeste": "fez", "disseste": "disse", "viste": "viu", "tiveste": "teve",
    "colocas": "coloca", "tocas": "toca", "trabalhas": "trabalha", "confía": "confia",
    "acreditas": "acredita", "entendes": "entende", "percebes": "entende",
    "tu": "você", "teu": "seu", "tua": "sua", "teus": "seus", "tuas": "suas",
    "contigo": "com você",
    "ouves": "ouve", "vens": "vem", "dás": "dá", "chegas": "chega", "esperas": "espera",
    "ouviste": "ouviu", "mataste": "matou", "vieste": "veio", "ficaste": "ficou",
    "chegaste": "chegou", "deixaste": "deixou", "encontraste": "encontrou",
    "estiveste": "esteve", "pudeste": "pôde", "quiseste": "quis", "soubeste": "soube",
    # vocabulário (só trocas que mantêm o gênero)
    "equipa": "equipe", "equipas": "equipes", "autocarro": "ônibus", "autocarros": "ônibus",
    "comboio": "trem", "comboios": "trens", "telemóvel": "celular", "telemóveis": "celulares",
    "camião": "caminhão", "camiões": "caminhões", "miúdo": "menino", "miúda": "menina",
    "miúdos": "meninos", "miúdas": "meninas", "rapariga": "garota", "raparigas": "garotas",
    "fixe": "legal", "fixes": "legais", "duche": "banho", "ficheiro": "arquivo",
    "ficheiros": "arquivos", "pequeno-almoço": "café da manhã", "guarda-redes": "goleiro",
    "golo": "gol", "golos": "gols", "facto": "fato", "factos": "fatos",
    "contacto": "contato", "contactos": "contatos", "registo": "registro",
    "registos": "registros",
}
_RX_TU = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _VERBOS_TU), key=len, reverse=True))
                    + r")\b", re.IGNORECASE)


def _troca_tu(m):
    orig = m.group(0)
    novo = _VERBOS_TU[orig.lower()]
    return novo[0].upper() + novo[1:] if orig[0].isupper() else novo


def _para_gerundio(verbo):
    fim = {"ar": "ando", "er": "endo", "ir": "indo", "or": "ondo", "ôr": "ondo"}
    return verbo[:-2] + fim[verbo[-2:].lower()]


def _gerundio(m):
    return f"{m.group(1)} {_para_gerundio(m.group(3))}{m.group(2) or ''}"


def _proclise(m):
    """'Diz-me' -> 'Me diz', 'contei-te' -> 'te contei'."""
    verbo, pron = m.group(1), m.group(2)
    if verbo[0].isupper():
        return f"{pron.capitalize()} {verbo.lower()}"
    return f"{pron} {verbo}"


def _banheiro(m):
    """'à casa de banho' -> 'ao banheiro' (o gênero muda)."""
    artigo = {"a": "o", "à": "ao", "na": "no", "da": "do", "uma": "um", "numa": "num",
              "pela": "pelo"}
    orig = m.group(1)
    if not orig:
        return "banheiro"
    novo = artigo[orig.lower()]
    return (novo[0].upper() + novo[1:] if orig[0].isupper() else novo) + " banheiro"


# "Senta-te" -> "Sente-se"
_IMPERATIVOS = {"senta": "sente", "cala": "cale", "levanta": "levante",
                "acalma": "acalme", "afasta": "afaste", "despacha": "apresse"}


def _imperativo(m):
    novo = _IMPERATIVOS[m.group(1).lower()] + "-se"
    return novo[0].upper() + novo[1:] if m.group(1)[0].isupper() else novo


_ESTAR = (r"(estou|está|estás|estamos|estão|estava|estavas|estavam|estávamos|estar|estive|esteve"
          r"|estiveram|estarei|estará|estaremos|estarão|esteja|estejam)")
# Infinitivo depois de "a"; exclui substantivos ("está a mulher", "está a colher").
_INFINITIVO = r"((?!(?:mulher|colher|par|lugar|mar|ar)\b)\w+(?:ar|er|ir)|(?:\w*p)[oô]r)"

_REGRAS_PTBR = [
    # limpeza de artefatos do modelo
    (re.compile(r"^\s*-\s*"), ""),
    (re.compile(r"\s+([.,!?…;:])"), r"\1"),
    # expressões
    (re.compile(r"\b(?:(a|à|na|da|uma|numa|pela) )?casa[ -]de[ -]banhos?\b", re.IGNORECASE),
     _banheiro),
    (re.compile(r"\b(" + "|".join(_IMPERATIVOS) + r")-te\b", re.IGNORECASE), _imperativo),
    (re.compile(r"\b([Ff]al\w+) consigo\b"), r"\1 com você"),
    # "quando chegares" -> "quando chegar"
    (re.compile(r"\b(quando|se) (?!mulheres\b)(\w+[aeií]r)es\b", re.IGNORECASE), r"\1 \2"),
    (re.compile(r"\b([Nn])ão te preocupes\b"), r"\1ão se preocupe"),
    (re.compile(r"\b([Nn])ão te preocupe\b"), r"\1ão se preocupe"),
    (re.compile(r"\b(tenho|tem|temos|têm|tinha|tinham|terá|teria) de\b", re.IGNORECASE), r"\1 que"),
    # "estou-te a falar" -> "estou te falando"
    (re.compile(r"\b" + _ESTAR + r"-(me|te) a " + _INFINITIVO + r"\b", re.IGNORECASE),
     lambda m: f"{m.group(1)} {m.group(2)} " + _para_gerundio(m.group(3))),
    # "estou a fazer" / "está aqui a fazer" -> "estou fazendo" / "está fazendo aqui"
    (re.compile(r"\b" + _ESTAR + r"( aqui| ali| lá)? a " + _INFINITIVO + r"\b", re.IGNORECASE),
     _gerundio),
    (re.compile(r"\b(\w+)-(me|te)\b"), _proclise),
    (re.compile(r"\b(de|para|a) ti\b"), r"\1 você"),
    (re.compile(r"\bA minha\b"), "Minha"),
    (re.compile(r"\bO meu\b"), "Meu"),
    (re.compile(r"\bAs minhas\b"), "Minhas"),
    (re.compile(r"\bOs meus\b"), "Meus"),
]


def ajustar_ptbr(texto: str) -> str:
    texto = _RX_TU.sub(_troca_tu, texto)
    for rx, sub in _REGRAS_PTBR:
        texto = rx.sub(sub, texto)
    return texto


# Marcas de português europeu na saída crua do modelo. As frases que as contêm
# são traduzidas de novo com essas formas proibidas: o modelo então escolhe a
# forma brasileira já com a concordância certa, o que a troca de palavras não faz.
_RX_PTPT = re.compile(
    _RX_TU.pattern
    + r"|\bcasa[ -]de[ -]banhos?\b|\becrãs?\b|\b(?:[mts]eu|vestir o) fato\b"
    + r"|\b(?:um|o|de|quer|queres|comer) gelados?\b"
    + r"|\b" + _ESTAR + r"(?:-\w+)?(?: aqui| ali| lá)? a " + _INFINITIVO + r"\b",
    re.IGNORECASE)

_PROIBIDAS = [p for p in _VERBOS_TU if p != "tu"] + [  # "tu" também inicia "tubarão"
    "casa de banho", "casa-de-banho", "ecrã", "fato", "gelado", "gelados",
    "estou a", "está a", "estamos a", "estão a", "estava a", "estavam a",
]


def _marcas_ptpt(texto):
    return sum(1 for _ in _RX_PTPT.finditer(texto))


FIM_FRASE = tuple('.?!…"♪')
TAMANHO_LOTE = 16
MAX_LEGENDAS_GRUPO = 4


_RX_FRASES = re.compile(r"(?<=[.?!…])\s+")


class Tradutor:
    def __init__(self, log=print, progresso=None, cancelar=None):
        import ctranslate2
        import sentencepiece as spm
        import baixar
        if baixar.ja_baixado(REPO_MODELO):
            pasta = str(baixar.pasta_do_repo(REPO_MODELO))
        else:
            try:  # cache antigo do Hugging Face (downloads anteriores)
                from huggingface_hub import snapshot_download
                pasta = snapshot_download(REPO_MODELO, local_files_only=True)
            except Exception:
                log(t("Modelo de tradução não está no computador (~620 MB)."))
                pasta = str(baixar.baixar_repo(
                    REPO_MODELO,
                    obrigatorios=["config.json", "model.bin", "shared_vocabulary.txt",
                                  "sentencepiece.bpe.model"],
                    progresso=progresso, cancelar=cancelar, log=log))
        self.sp = spm.SentencePieceProcessor(model_file=f"{pasta}/sentencepiece.bpe.model")
        self.modelo = ctranslate2.Translator(pasta, device="cpu", compute_type="int8")

        self.proibidas = [self.sp.encode(f, out_type=str)
                          for p in _PROIBIDAS for f in (p, p[0].upper() + p[1:])]

    def _gerar(self, textos, origem, proibidas=None):
        cod = IDIOMAS_NLLB.get(origem, "eng_Latn")
        src = [[cod] + self.sp.encode(txt, out_type=str) + ["</s>"] for txt in textos]
        res = self.modelo.translate_batch(
            src, target_prefix=[[DESTINO]] * len(src), beam_size=4,
            max_decoding_length=256, repetition_penalty=1.1,
            suppress_sequences=proibidas)
        return [self.sp.decode(r.hypotheses[0][1:]).strip() for r in res]

    def traduzir_textos(self, textos, origem="en"):
        saida = self._gerar(textos, origem)
        refazer = [i for i, txt in enumerate(saida) if _marcas_ptpt(txt)]
        if refazer:
            novas = self._gerar([textos[i] for i in refazer], origem, self.proibidas)
            for i, nova in zip(refazer, novas):
                if nova and _marcas_ptpt(nova) < _marcas_ptpt(saida[i]):
                    saida[i] = nova
        return [ajustar_ptbr(txt) for txt in saida]

    def traduzir_legendas(self, legendas, origem="en", progresso=None, cancelar=None):
        """Traduz frases inteiras (que podem ocupar várias legendas) e
        redistribui o texto traduzido nos tempos originais."""
        grupos = _agrupar_frases(legendas)
        # O NLLB às vezes omite frases quando recebe várias juntas:
        # cada frase é traduzida separadamente e depois reagrupada.
        frases, dono = [], []
        for gi, g in enumerate(grupos):
            for f in _RX_FRASES.split(" ".join(legendas[i][2] for i in g)):
                if f.strip():
                    frases.append(f.strip())
                    dono.append(gi)

        frases_trad = []
        for ini in range(0, len(frases), TAMANHO_LOTE):
            if cancelar and cancelar():
                from gerar_legenda import Cancelado
                raise Cancelado()
            frases_trad += self.traduzir_textos(frases[ini:ini + TAMANHO_LOTE], origem)
            if progresso:
                progresso(min(100.0, (ini + TAMANHO_LOTE) / len(frases) * 100))

        traduzidos = [""] * len(grupos)
        for gi, frase in zip(dono, frases_trad):
            traduzidos[gi] = f"{traduzidos[gi]} {frase}".strip()

        saida = []
        for g, trad in zip(grupos, traduzidos):
            originais = [legendas[i][2] for i in g]
            for i, pedaco in zip(g, _distribuir(trad, originais)):
                saida.append((legendas[i][0], legendas[i][1], pedaco))
        return saida


def _agrupar_frases(legendas):
    """Junta índices de legendas consecutivas que formam uma frase."""
    grupos, atual = [], []
    for i, (ini, fim, texto) in enumerate(legendas):
        if atual and (ini - legendas[atual[-1]][1] > 1.5 or len(atual) >= MAX_LEGENDAS_GRUPO):
            grupos.append(atual)
            atual = []
        atual.append(i)
        if texto.rstrip().endswith(FIM_FRASE):
            grupos.append(atual)
            atual = []
    if atual:
        grupos.append(atual)
    return grupos


def _distribuir(traducao, originais):
    """Divide o texto traduzido em len(originais) pedaços, proporcionais ao
    tamanho de cada original, quebrando em palavras (de preferência após pontuação)."""
    n = len(originais)
    palavras = traducao.split()
    if n == 1 or len(palavras) <= 1:
        return [traducao] + [""] * (n - 1) if n > 1 else [traducao]
    if len(palavras) < n:  # menos palavras que legendas: uma por legenda
        return palavras + [""] * (n - len(palavras))

    total_orig = sum(len(o) for o in originais) or 1
    total_trad = len(traducao)
    cortes, pos_palavra = [], 0
    acumulado = 0
    for k in range(n - 1):
        acumulado += len(originais[k])
        alvo = acumulado / total_orig * total_trad
        # candidatos: posições após cada palavra (índice j => corte depois da palavra j)
        melhor, melhor_custo = None, None
        chars = 0
        for j, p in enumerate(palavras):
            chars += len(p) + (1 if j else 0)
            if j < pos_palavra or j >= len(palavras) - (n - 1 - k):
                continue
            custo = abs(chars - alvo) / total_trad
            # se o original termina com pontuação, o corte certo quase sempre também
            orig_pont = originais[k].rstrip()[-1:] in tuple(".?!…,;:")
            if p[-1] in ".?!…":
                custo -= 0.35 if orig_pont else 0.2
            elif p[-1] in ",;:":
                custo -= 0.25 if orig_pont else 0.08
            if melhor_custo is None or custo < melhor_custo:
                melhor, melhor_custo = j, custo
        cortes.append(melhor)
        pos_palavra = melhor + 1

    pedacos, ini = [], 0
    for c in cortes:
        pedacos.append(" ".join(palavras[ini:c + 1]))
        ini = c + 1
    pedacos.append(" ".join(palavras[ini:]))
    return pedacos
