# Gerador de legendas

![Subtitle Generator: English interface](docs/screenshot-en.png)

> **English:** a desktop app for Windows and macOS (Apple Silicon or Intel) that creates `.srt` subtitles from the audio of your videos and can
> translate them to Brazilian Portuguese. Everything runs locally on the CPU: no external API, no tokens.
> The interface is available in English and Portuguese.

Gera arquivos `.srt` a partir do **áudio** dos vídeos, usando reconhecimento de fala
([faster-whisper](https://github.com/SYSTRAN/faster-whisper)), totalmente offline.
Funciona mesmo em vídeos que não têm nenhuma legenda embutida.

Funciona no **Windows** e no **macOS** (Apple Silicon M1/M2/M3/M4 ou Intel; macOS 12 ou mais novo).

### Instalação (uma vez)

Requer **Python 3.10+**.

**Windows:**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS:**

1. Instale o Python pelo [python.org](https://www.python.org/downloads/macos/) (já vem com o Tk, usado
   pela janela). Pelo Homebrew também serve: `brew install python@3.12 python-tk@3.12`.
   O `python3` que já vem com o macOS não serve.
2. Dê dois cliques em **`instalar_mac.command`**. Ele cria o ambiente em
   `~/Library/Application Support/GeradorLegendas/venv` (fora da pasta do projeto) e instala as dependências.

> Se o macOS bloquear o arquivo ("desenvolvedor não identificado"), clique nele com o botão direito →
> **Abrir** → **Abrir**. Isso só é preciso na primeira vez. Se ele abrir como texto, rode no Terminal, dentro da pasta:
> `chmod +x *.command`.

Na primeira execução o modelo escolhido é baixado (o `small` tem ~500 MB).

### 100% offline

Tudo roda na CPU do seu computador: nenhuma API, nenhum token, nenhum custo.
A internet é usada **apenas uma vez por modelo**, para baixá-lo (fica em
`%LOCALAPPDATA%\GeradorLegendas\modelos` no Windows e em
`~/Library/Application Support/GeradorLegendas/modelos` no macOS, fora do OneDrive/iCloud). Depois disso o app usa
sempre a cópia local. O download mostra o progresso, tenta de novo sozinho se o
servidor recusar (erro 429) e continua de onde parou se a conexão cair.

| Etapa | Modelo | Tamanho |
|---|---|---|
| Transcrição | Whisper (faster-whisper), padrão `small` | ~480 MB |
| Tradução → português | NLLB-200 600M (Meta), CTranslate2 int8 | ~620 MB |

A tradução gera `NOME.pt.srt` ao lado do `NOME.srt` original (VLC e a maioria
dos players carregam os dois e deixam escolher). As frases são traduzidas inteiras
e redistribuídas nos tempos originais, com ajustes para português do Brasil.
Também é possível **só traduzir** um `.srt` que você já tenha.

> Licença do NLLB-200: CC-BY-NC 4.0 (uso não comercial).

### App (janela)

- **Windows:** dois cliques em **`app_legendas.bat`** (ou arraste vídeos/pastas para cima dele).
- **macOS:** dois cliques em **`app_legendas.command`**. Os vídeos são adicionados pelos botões da janela.

A interface está disponível em **português e inglês**: escolha em *Idioma / Language*, no
canto superior direito. A escolha fica salva. Os textos ficam em `textos.py`.

1. Adicione vídeos, uma pasta, ou arquivos `.srt` (para só traduzir).
2. Escolha o modelo e o idioma falado (ou deixe detectar).
3. Marque **Traduzir para português** se quiser o `.pt.srt`.
4. Clique em **Gerar legendas**. A barra mostra o progresso e o tempo restante; dá para cancelar.

### Linha de comando

- **Arrastar e soltar (Windows):** arraste vídeos (ou uma pasta) para cima de `gerar_legenda.bat`.
- **macOS:** dois cliques em `gerar_legenda.command` e arraste os vídeos para a janela do Terminal.
- **Terminal:** no Windows use os comandos abaixo; no macOS, troque `.\.venv\Scripts\python.exe` por
  `./gerar_legenda.command` (por exemplo, `./gerar_legenda.command video.mkv --traduzir`).

```powershell
.\.venv\Scripts\python.exe gerar_legenda.py "video.mkv"
.\.venv\Scripts\python.exe gerar_legenda.py pasta_de_videos --modelo medium --idioma en --txt
.\.venv\Scripts\python.exe gerar_legenda.py "video.mkv" --traduzir
.\.venv\Scripts\python.exe gerar_legenda.py "legenda.srt" --traduzir --idioma en
```

O `.srt` é salvo ao lado do vídeo, com o mesmo nome.

| Opção | Descrição |
|---|---|
| `--modelo` | `tiny`, `base`, `small` (padrão), `medium`, `large-v3`, `turbo`. Maior = mais preciso e mais lento. |
| `--idioma` | Idioma falado (`en`, `pt`, `es`...). Sem ele, é detectado automaticamente. |
| `--traduzir` | Gera também `NOME.pt.srt` traduzido para português (offline). |
| `--txt` | Gera também um `.txt` só com o texto. |
| `--sobrescrever` | Refaz mesmo se o `.srt` já existir (por padrão, pula). |

------------

### Créditos

- **Projeto de referência:** [shuantsu-zz/srt_extract](https://github.com/shuantsu-zz/srt_extract), que extrai
  com o ffmpeg a legenda já embutida no vídeo. Foi o ponto de partida da ideia; os arquivos dele não estão
  incluídos neste repositório. Se o seu vídeo já tem uma faixa de legenda em texto, use aquele projeto.
- **Transcrição:** [faster-whisper](https://github.com/SYSTRAN/faster-whisper), sobre o Whisper da OpenAI.
- **Tradução:** [NLLB-200](https://huggingface.co/facebook/nllb-200-distilled-600M), da Meta, na
  [conversão para CTranslate2](https://huggingface.co/JustFrederik/nllb-200-distilled-600M-ct2-int8) de JustFrederik.
