"""
Gerador de Legendas — app desktop 100% offline.

Transcreve o áudio de vídeos com faster-whisper rodando na CPU do próprio
computador. Nenhuma API externa, nenhum token, nenhum custo. A internet só é
usada uma única vez, para baixar o modelo escolhido (se ainda não existir).

Executar:  .venv\\Scripts\\pythonw.exe app_legendas.py   (ou app_legendas.bat)
  macOS:   .venv/bin/python app_legendas.py              (ou app_legendas.command)
"""
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import gerar_legenda as motor
import textos
from textos import t

if sys.platform == "win32":
    FONTE_LOG = ("Consolas", 9)
elif sys.platform == "darwin":
    FONTE_LOG = ("Menlo", 11)
else:
    FONTE_LOG = "TkFixedFont"

IDIOMAS = [
    ("Detectar automaticamente", None),
    ("Inglês (en)", "en"),
    ("Português (pt)", "pt"),
    ("Espanhol (es)", "es"),
    ("Francês (fr)", "fr"),
    ("Italiano (it)", "it"),
    ("Alemão (de)", "de"),
    ("Japonês (ja)", "ja"),
    ("Coreano (ko)", "ko"),
    ("Chinês (zh)", "zh"),
    ("Russo (ru)", "ru"),
]

DICAS_MODELO = {
    "tiny": "mais rápido, menos preciso (~75 MB)",
    "base": "rápido (~145 MB)",
    "small": "equilíbrio recomendado p/ CPU (~480 MB)",
    "medium": "mais preciso, ~2-3x mais lento (~1.5 GB)",
    "large-v3": "o mais preciso, bem lento em CPU (~3 GB)",
    "turbo": "quase large-v3, mais rápido (~1.6 GB)",
}


def fmt_dur(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s"


class App(tk.Tk):
    def __init__(self, arquivos_iniciais=()):
        super().__init__()
        textos.carregar_preferencia()

        self.fila = queue.Queue()          # mensagens worker -> interface
        self.cancelar = threading.Event()
        self.worker = None
        self.modelo = None
        self.modelo_nome = None
        self.tradutor = None
        self.itens = {}                    # iid -> Path
        self.status_itens = {}             # iid -> texto do status (retraduzível)
        self.textos_fixos = []             # (função que aplica o texto, chave)

        self._montar_interface()
        self._aplicar_idioma()
        self._tamanho_inicial()
        self._adicionar(arquivos_iniciais)
        self.after(100, self._processar_fila)
        self.protocol("WM_DELETE_WINDOW", self._fechar)

    # ---------------------------------------------------------------- interface
    def _fixo(self, widget, chave):
        """Registra um widget cujo texto muda com o idioma da interface."""
        self.textos_fixos.append((lambda txt: widget.config(text=txt), chave))
        return widget

    def _montar_interface(self):
        pad = {"padx": 8, "pady": 4}
        # Só a lista de vídeos cresce ou encolhe; o resto mantém a altura.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Idioma da interface (rótulo bilíngue para ser achado em qualquer idioma)
        frm_topo = ttk.Frame(self)
        frm_topo.grid(row=0, column=0, sticky="ew", padx=8, pady=(6, 0))
        self.cb_ui = ttk.Combobox(frm_topo, values=list(textos.IDIOMAS_UI.values()),
                                  state="readonly", width=11)
        self.cb_ui.current(list(textos.IDIOMAS_UI).index(textos.idioma_atual()))
        self.cb_ui.pack(side="right")
        ttk.Label(frm_topo, text="Idioma / Language:").pack(side="right", padx=6)
        self.cb_ui.bind("<<ComboboxSelected>>", lambda e: self._trocar_idioma())

        # Lista de arquivos. Os botões são posicionados antes da tabela: no pack,
        # quem vem primeiro garante o espaço, e a tabela fica com o que sobrar.
        frm_lista = self._fixo(ttk.LabelFrame(self), "Vídeos")
        frm_lista.grid(row=1, column=0, sticky="nsew", **pad)

        botoes = ttk.Frame(frm_lista)
        botoes.pack(side="right", fill="y", padx=6, pady=6)
        self.btns_lista = []
        for chave, cmd in [("Adicionar vídeos…", self._escolher_arquivos),
                           ("Adicionar pasta…", self._escolher_pasta),
                           ("Remover", self._remover),
                           ("Limpar", self._limpar)]:
            b = self._fixo(ttk.Button(botoes, command=cmd, width=-18), chave)
            b.pack(fill="x", pady=2)
            self.btns_lista.append(b)
        self._fixo(ttk.Button(botoes, command=self._abrir_pasta, width=-18),
                   "Abrir pasta").pack(fill="x", pady=(14, 2))

        self.tree = ttk.Treeview(frm_lista, columns=("status",), selectmode="extended", height=4)
        self.textos_fixos.append((lambda txt: self.tree.heading("#0", text=txt), "Arquivo"))
        self.textos_fixos.append((lambda txt: self.tree.heading("status", text=txt), "Status"))
        self.tree.column("#0", width=240, minwidth=120, stretch=True)
        self.tree.column("status", width=190, minwidth=120, stretch=False, anchor="w")
        sb = ttk.Scrollbar(frm_lista, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", pady=6)
        self.tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)

        # Opções
        frm_op = self._fixo(ttk.LabelFrame(self), "Opções")
        frm_op.grid(row=2, column=0, sticky="ew", **pad)
        frm_op.columnconfigure(2, weight=1)

        self._fixo(ttk.Label(frm_op), "Modelo:").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        self.var_modelo = tk.StringVar(value="small")
        self.cb_modelo = ttk.Combobox(frm_op, textvariable=self.var_modelo,
                                      values=motor.MODELOS, state="readonly", width=12)
        self.cb_modelo.grid(row=0, column=1, sticky="w", pady=4)
        # largura fixa: trocar de modelo não empurra as opções da direita
        self.lbl_dica = ttk.Label(frm_op, foreground="#666",
                                  width=max(map(len, DICAS_MODELO.values())))
        self.lbl_dica.grid(row=0, column=2, sticky="w", padx=8)
        self.cb_modelo.bind("<<ComboboxSelected>>", lambda e: self._atualizar_dica())

        self._fixo(ttk.Label(frm_op), "Idioma falado:").grid(
            row=1, column=0, sticky="w", padx=6, pady=4)
        self.cb_idioma = ttk.Combobox(frm_op, values=[n for n, _ in IDIOMAS],
                                      state="readonly", width=24)
        self.cb_idioma.current(0)
        self.cb_idioma.grid(row=1, column=1, columnspan=2, sticky="w", pady=4)

        self.var_txt = tk.BooleanVar(value=False)
        self.var_sobrescrever = tk.BooleanVar(value=False)
        self.var_traduzir = tk.BooleanVar(value=False)
        self.chk_txt = self._fixo(ttk.Checkbutton(frm_op, variable=self.var_txt),
                                  "Gerar também .txt (só o texto)")
        self.chk_txt.grid(row=0, column=3, sticky="w", padx=(12, 6))
        self.chk_sob = self._fixo(ttk.Checkbutton(frm_op, variable=self.var_sobrescrever),
                                  "Sobrescrever .srt existentes")
        self.chk_sob.grid(row=1, column=3, sticky="w", padx=(12, 6))
        self.chk_trad = self._fixo(ttk.Checkbutton(frm_op, variable=self.var_traduzir),
                                   "Traduzir para português (gera NOME.pt.srt)")
        self.chk_trad.grid(row=2, column=3, sticky="w", padx=(12, 6), pady=(0, 4))
        self._fixo(ttk.Label(frm_op, foreground="#666"),
                   "Dica: adicione um .srt pronto para só traduzir.").grid(
            row=2, column=0, columnspan=3, sticky="w", padx=6, pady=(0, 4))

        # Progresso
        frm_prog = ttk.Frame(self)
        frm_prog.grid(row=3, column=0, sticky="ew", **pad)
        # width=1 + fill: um nome de arquivo longo não alarga a janela
        self.lbl_status = ttk.Label(frm_prog, width=1)
        self.lbl_status.pack(fill="x")
        self.msg_status = t("Pronto. 100% local — nada é enviado para a internet.")
        self.barra = ttk.Progressbar(frm_prog, maximum=100)
        self.barra.pack(fill="x", pady=4)

        acoes = ttk.Frame(frm_prog)
        acoes.pack(fill="x")
        self.btn_iniciar = self._fixo(ttk.Button(acoes, command=self._iniciar), "▶  Gerar legendas")
        self.btn_iniciar.pack(side="left")
        self.btn_cancelar = self._fixo(
            ttk.Button(acoes, command=self._cancelar, state="disabled"), "Cancelar")
        self.btn_cancelar.pack(side="left", padx=6)

        # Log
        frm_log = self._fixo(ttk.LabelFrame(self), "Registro")
        frm_log.grid(row=4, column=0, sticky="ew", **pad)
        self.log_txt = tk.Text(frm_log, height=6, width=40, state="disabled", wrap="word",
                               font=FONTE_LOG)
        sb_log = ttk.Scrollbar(frm_log, orient="vertical", command=self.log_txt.yview)
        self.log_txt.configure(yscrollcommand=sb_log.set)
        sb_log.pack(side="right", fill="y", pady=6, padx=(0, 6))
        self.log_txt.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)

    def _aplicar_idioma(self):
        """Escreve todos os textos da janela no idioma atual."""
        self.title(t("Gerador de Legendas — offline"))
        for aplicar, chave in self.textos_fixos:
            aplicar(t(chave))
        escolhido = self.cb_idioma.current()
        self.cb_idioma.config(values=[t(n) for n, _ in IDIOMAS])
        self.cb_idioma.current(escolhido)
        self._atualizar_dica()
        self._set_status(textos.retraduzir(self.msg_status))
        for iid, msg in self.status_itens.items():
            self._set_item(iid, textos.retraduzir(msg))
        self._ajustar_minimo()

    def _trocar_idioma(self):
        textos.definir_idioma(list(textos.IDIOMAS_UI)[self.cb_ui.current()])
        textos.salvar_preferencia()
        self.cb_ui.selection_clear()
        self._aplicar_idioma()

    def _ajustar_minimo(self):
        """Não deixa a janela ficar menor do que o necessário para mostrar tudo."""
        self.update_idletasks()
        self.min_l = min(self.winfo_reqwidth(), self.winfo_screenwidth())
        self.min_a = min(self.winfo_reqheight(), self.winfo_screenheight() - 80)
        self.minsize(self.min_l, self.min_a)

    def _tamanho_inicial(self):
        larg = min(max(820, self.min_l + 60), self.winfo_screenwidth())
        alt = min(max(600, self.min_a + 60), self.winfo_screenheight() - 80)
        self.geometry(f"{larg}x{alt}")

    def _atualizar_dica(self):
        self.lbl_dica.config(text=t(DICAS_MODELO.get(self.var_modelo.get(), "")))

    def _set_status(self, msg):
        self.msg_status = msg
        self.lbl_status.config(text=msg)

    def _set_item(self, iid, msg):
        if self.tree.exists(iid):
            self.status_itens[iid] = msg
            self.tree.set(iid, "status", msg)

    def _log(self, msg):
        self.log_txt.config(state="normal")
        self.log_txt.insert("end", msg + "\n")
        self.log_txt.see("end")
        self.log_txt.config(state="disabled")

    # ------------------------------------------------------------------ arquivos
    def _adicionar(self, caminhos):
        existentes = set(self.itens.values())
        for p in motor.coletar_arquivos(caminhos):
            p = p.resolve()
            if p in existentes:
                continue
            if p.suffix.lower() == ".srt":
                status = t("legenda (só traduzir)")
            elif p.with_suffix(".srt").exists():
                status = t("já tem .srt")
            else:
                status = t("aguardando")
            iid = self.tree.insert("", "end", text=f"{p.name}   ({p.parent})")
            self.itens[iid] = p
            self._set_item(iid, status)
            existentes.add(p)

    def _escolher_arquivos(self):
        exts = " ".join(f"*{e}" for e in sorted(motor.EXTENSOES_VIDEO))
        arqs = filedialog.askopenfilenames(
            title=t("Escolha os vídeos (ou legendas .srt para traduzir)"),
            filetypes=[(t("Vídeos e áudios"), exts), (t("Legendas"), "*.srt"),
                       (t("Todos os arquivos"), "*.*")])
        self._adicionar(arqs)

    def _escolher_pasta(self):
        pasta = filedialog.askdirectory(title=t("Escolha a pasta com vídeos"))
        if pasta:
            self._adicionar([pasta])

    def _remover(self):
        for iid in self.tree.selection():
            self.tree.delete(iid)
            self.itens.pop(iid, None)
            self.status_itens.pop(iid, None)

    def _limpar(self):
        for iid in list(self.itens):
            self.tree.delete(iid)
        self.itens.clear()
        self.status_itens.clear()

    def _abrir_pasta(self):
        sel = self.tree.selection() or list(self.itens)
        if sel:
            p = self.itens[sel[0]]
            alvo = str(p.with_suffix(".srt") if p.with_suffix(".srt").exists() else p)
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", alvo])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", alvo])  # mostra o arquivo no Finder
            else:
                subprocess.Popen(["xdg-open", str(p.parent if p.is_file() else p)])

    # ------------------------------------------------------------------ execução
    def _set_rodando(self, rodando):
        estado = "disabled" if rodando else "normal"
        for w in self.btns_lista + [self.btn_iniciar, self.chk_txt, self.chk_sob, self.chk_trad]:
            w.config(state=estado)
        for cb in (self.cb_modelo, self.cb_idioma, self.cb_ui):
            cb.config(state="disabled" if rodando else "readonly")
        self.btn_cancelar.config(state="normal" if rodando else "disabled")

    def _iniciar(self):
        if not self.itens:
            messagebox.showinfo(t("Nada para fazer"), t("Adicione pelo menos um vídeo."))
            return
        idioma = IDIOMAS[self.cb_idioma.current()][1]
        tarefas = [(iid, p) for iid, p in self.itens.items()]
        self.cancelar.clear()
        self._set_rodando(True)
        self.worker = threading.Thread(
            target=self._trabalhar,
            args=(tarefas, self.var_modelo.get(), idioma, self.var_traduzir.get(),
                  self.var_txt.get(), self.var_sobrescrever.get()),
            daemon=True)
        self.worker.start()

    def _cancelar(self):
        self.cancelar.set()
        self._set_status(t("Cancelando… (termina o trecho atual)"))

    def _obter_modelo(self, nome, enviar):
        if self.modelo is None or self.modelo_nome != nome:
            msg = t("Carregando modelo de transcrição '{nome}'…", nome=nome)
            enviar(("status", msg))
            enviar(("log", msg))
            self.modelo = motor.carregar_modelo(
                nome, log=lambda m: enviar(("log", m)),
                progresso=lambda pct, txt: enviar(
                    ("progresso", pct, t("Modelo '{nome}': {texto}", nome=nome, texto=txt))),
                cancelar=self.cancelar.is_set)
            self.modelo_nome = nome
        return self.modelo

    def _obter_tradutor(self, enviar):
        if self.tradutor is None:
            from traducao import Tradutor
            enviar(("status", t("Carregando modelo de tradução…")))
            enviar(("log", t("Carregando modelo de tradução…")))
            self.tradutor = Tradutor(
                log=lambda m: enviar(("log", m)),
                progresso=lambda pct, txt: enviar(
                    ("progresso", pct, t("Tradutor: {texto}", texto=txt))),
                cancelar=self.cancelar.is_set)
        return self.tradutor

    def _trabalhar(self, tarefas, nome_modelo, idioma, traduzir, gerar_txt, sobrescrever):
        """Roda em thread separada. Só conversa com a interface pela fila."""
        enviar = self.fila.put
        interrompido = False
        try:
            total = len(tarefas)
            for n, (iid, arq) in enumerate(tarefas, 1):
                if self.cancelar.is_set():
                    interrompido = True
                    break
                enviar(("item", iid, t("processando…")))
                enviar(("log", f"[{n}/{total}] {arq.name}"))
                t0 = time.time()
                inicio_fase = {}

                def progresso(fase, pct, n=n, nome=arq.name, iid=iid):
                    t_fase = inicio_fase.setdefault(fase, time.time())
                    gasto = time.time() - t_fase
                    resto = gasto * (100 - pct) / pct if 0.5 < pct < 100 else None
                    eta = f" — {t('falta ~{tempo}', tempo=fmt_dur(resto))}" if resto else ""
                    enviar(("item", iid, f"{fase} {pct:.0f}%"))
                    enviar(("progresso", pct, f"[{n}/{total}] {nome} — {fase}: {pct:.0f}%{eta}"))

                try:
                    res = motor.processar(
                        arq, idioma=idioma, traduzir=traduzir, txt=gerar_txt,
                        sobrescrever=sobrescrever,
                        obter_modelo=lambda: self._obter_modelo(nome_modelo, enviar),
                        obter_tradutor=lambda: self._obter_tradutor(enviar),
                        log=lambda m: enviar(("log", f"  {m}")),
                        progresso=progresso, cancelar=self.cancelar.is_set)
                except motor.Cancelado:
                    interrompido = True
                    enviar(("item", iid, t("cancelado")))
                    enviar(("log", "  " + t("cancelado — o arquivo em andamento não foi salvo.")))
                    break
                except Exception as e:
                    enviar(("item", iid, t("ERRO")))
                    enviar(("log", "  " + t("ERRO: {erro}", erro=e)))
                    continue
                enviar(("log", f"  {fmt_dur(time.time() - t0)}"))
                enviar(("item", iid, res))
        except Exception as e:
            enviar(("log", t("ERRO: {erro}", erro=e)))
            enviar(("erro", str(e)))
        finally:
            enviar(("fim", interrompido))

    def _processar_fila(self):
        try:
            while True:
                msg = self.fila.get_nowait()
                tipo = msg[0]
                if tipo == "log":
                    self._log(msg[1])
                elif tipo == "status":
                    self._set_status(msg[1])
                elif tipo == "progresso":
                    self.barra["value"] = msg[1]
                    self._set_status(msg[2])
                elif tipo == "item":
                    self._set_item(msg[1], msg[2])
                elif tipo == "erro":
                    messagebox.showerror(t("Erro"), msg[1])
                elif tipo == "fim":
                    self._set_rodando(False)
                    self.barra["value"] = 0
                    self._set_status(
                        t("Cancelado.") if msg[1] else t("Concluído."))
        except queue.Empty:
            pass
        self.after(100, self._processar_fila)

    def _fechar(self):
        if self.worker and self.worker.is_alive():
            if not messagebox.askyesno(
                    t("Sair"), t("Há uma transcrição em andamento. Sair mesmo assim?")):
                return
        self.destroy()


if __name__ == "__main__":
    App(sys.argv[1:]).mainloop()
