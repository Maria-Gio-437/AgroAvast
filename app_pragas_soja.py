import threading
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import cv2
import customtkinter as ctk
from PIL import Image
from ultralytics import YOLO

from banco_mip import DB_PATH, analisar_deteccoes, criar_e_popular_banco

# ================= CONFIGURAÇÕES CALIBRADAS (ETAPA 3) =================
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "runs" / "yolo26n_soybean" / "weights" / "best.onnx"

CAMERA_INDEX_PADRAO = 1
CONF_PADRAO = 0.60
FRAMES_CONFIRMACAO = 6
# ======================================================================

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")


class AppPragaSoja(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("PragaSoja — Reconhecimento em Tempo Real e Apoio ao MIP")
        self.geometry("1340x780")
        self.minsize(1140, 700)

        if not DB_PATH.exists():
            criar_e_popular_banco()

        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Modelo ONNX não encontrado em: {MODEL_PATH}")

        self.model = YOLO(str(MODEL_PATH), task="detect")

        # Estado da sessão de vídeo
        self.rodando = False
        self.worker_thread: threading.Thread | None = None
        self.frame_lock = threading.Lock()
        self.ultimo_frame_rgb = None
        self.fps_atual = 0.0
        self.erro_camera: str | None = None
        self._after_id: str | None = None

        self.ids_confirmados_sessao: set[int] = set()
        self.ultimo_relatorio_texto: str = ""
        self._ctk_img = None

        self._montar_layout()
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)

    def _montar_layout(self):
        self.grid_columnconfigure(0, weight=4, minsize=600)
        self.grid_columnconfigure(1, weight=3, minsize=470)
        self.grid_rowconfigure(1, weight=1)

        # ---- Barra superior de controles ----
        top_bar = ctk.CTkFrame(self, corner_radius=10, fg_color="#1e2229")
        top_bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 6))

        ctk.CTkLabel(
            top_bar,
            text="PragaSoja MIP",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#f8fafc",
        ).pack(side="left", padx=(16, 22), pady=10)

        ctk.CTkLabel(top_bar, text="Câmera:", text_color="#cbd5e1").pack(
            side="left", padx=(0, 6)
        )
        self.cam_var = ctk.StringVar(value=str(CAMERA_INDEX_PADRAO))
        self.cam_menu = ctk.CTkOptionMenu(
            top_bar, values=["0", "1", "2"], variable=self.cam_var, width=70
        )
        self.cam_menu.pack(side="left", padx=(0, 18))

        ctk.CTkLabel(top_bar, text="Confiança:", text_color="#cbd5e1").pack(
            side="left", padx=(0, 6)
        )
        self.conf_var = ctk.DoubleVar(value=CONF_PADRAO)
        self.conf_slider = ctk.CTkSlider(
            top_bar,
            from_=0.25,
            to=0.90,
            number_of_steps=13,
            variable=self.conf_var,
            width=140,
            command=self._atualizar_label_conf,
        )
        self.conf_slider.pack(side="left", padx=(0, 8))

        self.lbl_conf = ctk.CTkLabel(
            top_bar,
            text=f"{CONF_PADRAO:.2f}",
            width=42,
            font=ctk.CTkFont(weight="bold"),
        )
        self.lbl_conf.pack(side="left", padx=(0, 20))

        self.btn_iniciar = ctk.CTkButton(
            top_bar,
            text="Iniciar análise",
            command=self.iniciar_analise,
            fg_color="#16a34a",
            hover_color="#15803d",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=150,
            height=34,
        )
        self.btn_iniciar.pack(side="left", padx=6)

        self.btn_finalizar = ctk.CTkButton(
            top_bar,
            text="Finalizar análise",
            command=self.finalizar_analise,
            fg_color="#dc2626",
            hover_color="#b91c1c",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=150,
            height=34,
            state="disabled",
        )
        self.btn_finalizar.pack(side="left", padx=6)

        self.lbl_fps = ctk.CTkLabel(
            top_bar,
            text="FPS: --",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#94a3b8",
        )
        self.lbl_fps.pack(side="right", padx=16)

        # ---- Painel esquerdo: Vídeo ao vivo + Espécies confirmadas ----
        left_panel = ctk.CTkFrame(self, corner_radius=10, fg_color="#1e2229")
        left_panel.grid(row=1, column=0, sticky="nsew", padx=(12, 6), pady=(6, 12))
        left_panel.grid_rowconfigure(0, weight=1)
        left_panel.grid_columnconfigure(0, weight=1)

        self.video_label = ctk.CTkLabel(
            left_panel,
            text="Clique em 'Iniciar análise' para abrir a câmera USB.",
            font=ctk.CTkFont(size=15),
            fg_color="#111317",
            text_color="#94a3b8",
            corner_radius=8,
        )
        self.video_label.grid(row=0, column=0, sticky="nsew", padx=12, pady=(12, 8))

        status_box = ctk.CTkFrame(left_panel, corner_radius=8, fg_color="#15181e")
        status_box.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))

        ctk.CTkLabel(
            status_box,
            text=f"Espécies confirmadas na sessão (mín. {FRAMES_CONFIRMACAO} frames seguidos)",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="#94a3b8",
        ).pack(anchor="w", padx=12, pady=(8, 2))

        self.lbl_confirmadas = self._criar_label_responsiva(
            status_box,
            text="Nenhuma espécie confirmada ainda.",
            margem_horizontal=28,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#cbd5e1",
        )
        self.lbl_confirmadas.pack(fill="x", padx=12, pady=(0, 10))

        # ---- Painel direito: Relatório em duas partes (SQLite / MIP) ----
        self.right_panel = ctk.CTkFrame(self, corner_radius=10, fg_color="#1e2229")
        self.right_panel.grid(row=1, column=1, sticky="nsew", padx=(6, 12), pady=(6, 12))
        self.right_panel.grid_rowconfigure(1, weight=1)
        self.right_panel.grid_columnconfigure(0, weight=1)

        header_relatorio = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        header_relatorio.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))

        ctk.CTkLabel(
            header_relatorio,
            text="Relatório Agronômico MIP",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#f8fafc",
        ).pack(side="left")

        self.btn_exportar = ctk.CTkButton(
            header_relatorio,
            text="Exportar .TXT",
            command=self._exportar_relatorio_txt,
            width=110,
            height=28,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#334155",
            hover_color="#475569",
            state="disabled",
        )
        self.btn_exportar.pack(side="right")

        self.tabs = ctk.CTkTabview(
            self.right_panel,
            fg_color="#15181e",
            segmented_button_fg_color="#0f1115",
            segmented_button_selected_color="#16a34a",
            segmented_button_selected_hover_color="#15803d",
        )
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

        self.tab_fichas = self.tabs.add("1. Fichas Individuais")
        self.tab_mip = self.tabs.add("2. Cruzamento MIP")

        self.scroll_fichas = ctk.CTkScrollableFrame(
            self.tab_fichas, fg_color="transparent"
        )
        self.scroll_fichas.pack(fill="both", expand=True)

        self.scroll_mip = ctk.CTkScrollableFrame(
            self.tab_mip, fg_color="transparent"
        )
        self.scroll_mip.pack(fill="both", expand=True)

        self._mostrar_placeholder_relatorio()

    # ================= UTILITÁRIOS DE LAYOUT RESPONSIVO =================
    def _criar_label_responsiva(
        self, parent, text: str, margem_horizontal: int = 28, **kwargs
    ) -> ctk.CTkLabel:
        kwargs.setdefault("justify", "left")
        kwargs.setdefault("anchor", "w")
        lbl = ctk.CTkLabel(
            parent,
            text=text,
            wraplength=260,
            **kwargs,
        )

        def _ajustar_quebra(event, target=lbl, margem=margem_horizontal):
            if not target.winfo_exists():
                return
            escala = max(self._get_widget_scaling(), 1.0)
            largura_logica = (event.width / escala) - margem
            if largura_logica > 120:
                target.configure(wraplength=int(largura_logica))

        parent.bind("<Configure>", _ajustar_quebra, add="+")
        return lbl

    def _limpar_container(self, container):
        for widget in container.winfo_children():
            widget.destroy()

    def _atualizar_label_conf(self, valor):
        self.lbl_conf.configure(text=f"{float(valor):.2f}")

    def _mostrar_placeholder_relatorio(self, msg: str | None = None):
        texto = (
            msg
            or "Finalize uma análise para visualizar as fichas individuais e o cruzamento MIP."
        )
        for container in (self.scroll_fichas, self.scroll_mip):
            self._limpar_container(container)
            box = ctk.CTkFrame(container, fg_color="#1e2229", corner_radius=8)
            box.pack(fill="x", padx=6, pady=10)
            self._criar_label_responsiva(
                box,
                text=texto,
                margem_horizontal=32,
                font=ctk.CTkFont(size=13),
                text_color="#94a3b8",
            ).pack(fill="x", padx=14, pady=14)

    # ================= CONTROLE DA ANÁLISE =================
    def _limpar_imagem_video(self, texto: str):
        # Desvincula a imagem do widget Tk interno antes de liberar a referência Python
        self.video_label._label.configure(image="")
        self.video_label.configure(image=None, text=texto)
        self._ctk_img = None

    def iniciar_analise(self):
        if self.rodando:
            return

        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

        self.ids_confirmados_sessao.clear()
        self.ultimo_relatorio_texto = ""
        self.btn_exportar.configure(state="disabled")
        self.erro_camera = None
        with self.frame_lock:
            self.ultimo_frame_rgb = None

        self._limpar_imagem_video("Conectando à câmera USB...")

        self.lbl_confirmadas.configure(
            text="Monitorando vídeo... aponte a câmera para as espécies.",
            text_color="#e2e8f0",
        )
        self._mostrar_placeholder_relatorio(
            "Análise em andamento... clique em 'Finalizar análise' para gerar o relatório MIP."
        )

        self.rodando = True
        self.btn_iniciar.configure(state="disabled")
        self.btn_finalizar.configure(state="normal")
        self.cam_menu.configure(state="disabled")

        cam_idx = int(self.cam_var.get())
        self.worker_thread = threading.Thread(
            target=self._loop_captura, args=(cam_idx,), daemon=True
        )
        self.worker_thread.start()
        self._after_id = self.after(30, self._atualizar_interface)

    def finalizar_analise(self):
        if not self.rodando:
            return

        self.rodando = False
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=2.0)

        self.btn_iniciar.configure(state="normal")
        self.btn_finalizar.configure(state="disabled")
        self.cam_menu.configure(state="normal")
        self.lbl_fps.configure(text="FPS: --")

        self._limpar_imagem_video(
            "Análise finalizada.\nConsulte o relatório MIP ao lado ou clique em 'Iniciar análise' para nova sessão."
        )

        self._renderizar_relatorio()

    def _loop_captura(self, camera_index: int):
        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            self.erro_camera = (
                f"Não foi possível abrir a câmera no índice {camera_index}. "
                "Verifique o app USB (Iriun/DroidCam) ou selecione outro índice."
            )
            self.rodando = False
            return

        contagem_consecutiva = defaultdict(int)
        prev_time = time.perf_counter()

        try:
            while self.rodando:
                ret, frame = cap.read()
                if not ret:
                    self.erro_camera = "Falha na leitura do frame da câmera."
                    self.rodando = False
                    break

                conf_atual = float(self.conf_var.get())
                results = self.model.predict(
                    frame, imgsz=640, conf=conf_atual, verbose=False
                )
                res = results[0]

                ids_no_frame = set()
                if res.boxes is not None and len(res.boxes) > 0:
                    for cls_id in res.boxes.cls.tolist():
                        ids_no_frame.add(int(cls_id))

                for cls_id in set(contagem_consecutiva.keys()) | ids_no_frame:
                    if cls_id in ids_no_frame:
                        contagem_consecutiva[cls_id] += 1
                        if contagem_consecutiva[cls_id] >= FRAMES_CONFIRMACAO:
                            self.ids_confirmados_sessao.add(cls_id)
                    else:
                        contagem_consecutiva[cls_id] = 0

                annotated_bgr = res.plot()
                annotated_rgb = cv2.cvtColor(annotated_bgr, cv2.COLOR_BGR2RGB)

                now = time.perf_counter()
                self.fps_atual = 1.0 / max(now - prev_time, 1e-6)
                prev_time = now

                with self.frame_lock:
                    self.ultimo_frame_rgb = annotated_rgb
        finally:
            cap.release()

    def _atualizar_interface(self):
        self._after_id = None

        if self.erro_camera:
            msg = self.erro_camera
            self.erro_camera = None
            self.btn_iniciar.configure(state="normal")
            self.btn_finalizar.configure(state="disabled")
            self.cam_menu.configure(state="normal")
            self._limpar_imagem_video(msg)
            return

        if not self.rodando:
            return

        frame_rgb = None
        with self.frame_lock:
            if self.ultimo_frame_rgb is not None:
                frame_rgb = self.ultimo_frame_rgb

        if frame_rgb is not None:
            target_w = max(self.video_label.winfo_width() - 16, 480)
            target_h = max(self.video_label.winfo_height() - 16, 360)
            h, w = frame_rgb.shape[:2]
            escala = min(target_w / w, target_h / h)
            novo_w, novo_h = max(int(w * escala), 1), max(int(h * escala), 1)

            pil_img = Image.fromarray(frame_rgb)
            nova_img = ctk.CTkImage(
                light_image=pil_img, dark_image=pil_img, size=(novo_w, novo_h)
            )
            self.video_label.configure(image=nova_img, text="")
            self._ctk_img = nova_img

        self.lbl_fps.configure(text=f"FPS: {self.fps_atual:.1f}")

        if self.ids_confirmados_sessao:
            nomes = [
                f"{cid}: {self.model.names[cid]}"
                for cid in sorted(self.ids_confirmados_sessao)
            ]
            self.lbl_confirmadas.configure(
                text="  •  ".join(nomes), text_color="#4ade80"
            )

        if self.rodando:
            self._after_id = self.after(30, self._atualizar_interface)

    # ================= RENDERIZAÇÃO DO RELATÓRIO MIP =================
    def _adicionar_bloco_campo(
        self, parent, titulo: str, conteudo: str, cor_titulo: str = "#94a3b8"
    ):
        bloco = ctk.CTkFrame(parent, fg_color="#161920", corner_radius=6)
        bloco.pack(fill="x", padx=12, pady=(0, 7))

        ctk.CTkLabel(
            bloco,
            text=titulo.upper(),
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=cor_titulo,
            anchor="w",
        ).pack(fill="x", padx=10, pady=(6, 1))

        self._criar_label_responsiva(
            bloco,
            text=conteudo,
            margem_horizontal=24,
            font=ctk.CTkFont(size=12),
            text_color="#e2e8f0",
        ).pack(fill="x", padx=10, pady=(0, 7))

    def _renderizar_relatorio(self):
        self._limpar_container(self.scroll_fichas)
        self._limpar_container(self.scroll_mip)

        if not self.ids_confirmados_sessao:
            self._mostrar_placeholder_relatorio(
                "Nenhuma espécie atingiu o mínimo de frames consecutivos nesta sessão."
            )
            return

        fichas, mip = analisar_deteccoes(self.ids_confirmados_sessao)
        linhas_export = [
            "RELATÓRIO AGRONÔMICO — MANEJO INTEGRADO DE PRAGAS (MIP-SOJA)",
            f"Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            "=" * 64,
            "\nPARTE 1 — FICHAS INDIVIDUAIS\n",
        ]

        # ---- PARTE 1: FICHAS INDIVIDUAIS ----
        for f in fichas:
            eh_benefico = f["tipo"] == "INIMIGO_NATURAL"
            cor_destaque = "#22c55e" if eh_benefico else "#f87171"
            cor_badge_bg = "#14532d" if eh_benefico else "#450a0a"
            cor_badge_txt = "#bbf7d0" if eh_benefico else "#fecaca"
            tag = (
                "INIMIGO NATURAL • PRESERVAR"
                if eh_benefico
                else f"PRAGA • {f['status_praga'].upper()}"
            )

            card = ctk.CTkFrame(
                self.scroll_fichas,
                fg_color="#1e2229",
                corner_radius=10,
                border_width=1,
                border_color=cor_destaque,
            )
            card.pack(fill="x", padx=6, pady=7)

            # Cabeçalho do card com badge e ID
            topo_card = ctk.CTkFrame(card, fg_color="transparent")
            topo_card.pack(fill="x", padx=12, pady=(10, 4))

            badge = ctk.CTkFrame(topo_card, fg_color=cor_badge_bg, corner_radius=6)
            badge.pack(side="left")
            ctk.CTkLabel(
                badge,
                text=tag,
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=cor_badge_txt,
            ).pack(padx=8, pady=2)

            ctk.CTkLabel(
                topo_card,
                text=f"ID #{f['id']}",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#94a3b8",
            ).pack(side="right")

            # Nome popular e científico
            self._criar_label_responsiva(
                card,
                text=f"{f['nome_popular']} ({f['nome_cientifico']})",
                margem_horizontal=28,
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color="#f8fafc",
            ).pack(fill="x", padx=12, pady=(2, 1))

            self._criar_label_responsiva(
                card,
                text=f"Grupo funcional: {f['grupo_funcional']}",
                margem_horizontal=28,
                font=ctk.CTkFont(size=12, slant="italic"),
                text_color="#94a3b8",
            ).pack(fill="x", padx=12, pady=(0, 8))

            self._adicionar_bloco_campo(
                card, "Nível de Ação / Monitoramento", f["nivel_acao"], "#38bdf8"
            )
            self._adicionar_bloco_campo(
                card, "Dano Principal na Cultura", f["dano_principal"], "#fbbf24"
            )
            self._adicionar_bloco_campo(
                card,
                "Orientação de Manejo Individual",
                f["recomendacao_individual"],
                "#4ade80" if eh_benefico else "#f87171",
            )

            ctk.CTkFrame(card, fg_color="transparent", height=4).pack()

            linhas_export.extend([
                f"[{tag}] ID {f['id']} — {f['nome_popular']} ({f['nome_cientifico']})",
                f"Grupo funcional: {f['grupo_funcional']}",
                f"Nível de ação: {f['nivel_acao']}",
                f"Dano principal: {f['dano_principal']}",
                f"Recomendação: {f['recomendacao_individual']}",
                "-" * 64,
            ])

        # ---- PARTE 2: CRUZAMENTO MIP ----
        linhas_export.append("\nPARTE 2 — CRUZAMENTO DE MANEJO INTEGRADO (MIP)\n")

        # Faixa de KPIs resumidos
        kpi_row = ctk.CTkFrame(self.scroll_mip, fg_color="transparent")
        kpi_row.pack(fill="x", padx=6, pady=(6, 4))
        kpi_row.grid_columnconfigure((0, 1, 2), weight=1)

        kpis = [
            ("Identificadas", str(len(fichas)), "#38bdf8"),
            ("Pragas-Alvo", str(mip["total_classes_praga"]), "#f87171"),
            (
                "Passos MIP",
                str(len(mip["plano_combinado_recomendado"])),
                "#4ade80",
            ),
        ]
        for col, (rotulo, valor, cor_val) in enumerate(kpis):
            kpi_box = ctk.CTkFrame(kpi_row, fg_color="#1e2229", corner_radius=8)
            kpi_box.grid(row=0, column=col, sticky="ew", padx=3)
            ctk.CTkLabel(
                kpi_box,
                text=valor,
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color=cor_val,
            ).pack(pady=(6, 0))
            ctk.CTkLabel(
                kpi_box,
                text=rotulo,
                font=ctk.CTkFont(size=11),
                text_color="#94a3b8",
            ).pack(pady=(0, 6))

        if mip["alerta_preservacao"]:
            alerta_card = ctk.CTkFrame(
                self.scroll_mip,
                fg_color="#14532d",
                corner_radius=8,
                border_width=1,
                border_color="#22c55e",
            )
            alerta_card.pack(fill="x", padx=6, pady=6)
            self._criar_label_responsiva(
                alerta_card,
                text=mip["alerta_preservacao"],
                margem_horizontal=28,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#dcfce7",
            ).pack(fill="x", padx=12, pady=10)
            linhas_export.append(f"ALERTA DE PRESERVAÇÃO: {mip['alerta_preservacao']}\n")

        if mip["alerta_multiplos_grupos"]:
            coex_card = ctk.CTkFrame(
                self.scroll_mip,
                fg_color="#422006",
                corner_radius=8,
                border_width=1,
                border_color="#f59e0b",
            )
            coex_card.pack(fill="x", padx=6, pady=6)
            self._criar_label_responsiva(
                coex_card,
                text=mip["alerta_multiplos_grupos"],
                margem_horizontal=28,
                font=ctk.CTkFont(size=12),
                text_color="#fef3c7",
            ).pack(fill="x", padx=12, pady=10)
            linhas_export.append(f"ATENÇÃO COEXISTÊNCIA: {mip['alerta_multiplos_grupos']}\n")

        if mip["total_classes_praga"] == 0:
            ok_box = ctk.CTkFrame(self.scroll_mip, fg_color="#1e2229", corner_radius=8)
            ok_box.pack(fill="x", padx=6, pady=10)
            self._criar_label_responsiva(
                ok_box,
                text="Apenas inimigo(s) natural(is) detectado(s). Nenhuma ação de controle é recomendada.",
                margem_horizontal=28,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#4ade80",
            ).pack(fill="x", padx=12, pady=14)
            linhas_export.append("Apenas inimigos naturais detectados. Nenhuma intervenção necessária.")
            self.ultimo_relatorio_texto = "\n".join(linhas_export)
            self.btn_exportar.configure(state="normal")
            self.update_idletasks()
            self.tabs.set("2. Cruzamento MIP")
            return

        # Plano combinado mínimo (100% de cobertura)
        if mip["plano_combinado_recomendado"]:
            ctk.CTkLabel(
                self.scroll_mip,
                text="Plano Combinado Recomendado (Cobertura Integral)",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color="#f8fafc",
            ).pack(anchor="w", padx=8, pady=(10, 4))

            linhas_export.append("PLANO COMBINADO RECOMENDADO:")
            for idx, passo in enumerate(mip["plano_combinado_recomendado"], start=1):
                p_card = ctk.CTkFrame(
                    self.scroll_mip,
                    fg_color="#1e2229",
                    corner_radius=8,
                    border_width=1,
                    border_color="#0284c7",
                )
                p_card.pack(fill="x", padx=6, pady=5)

                sel = "Sim" if passo["seletivo"] else "Não"
                hdr = ctk.CTkFrame(p_card, fg_color="transparent")
                hdr.pack(fill="x", padx=12, pady=(8, 2))

                pill = ctk.CTkFrame(hdr, fg_color="#0c4a6e", corner_radius=5)
                pill.pack(side="left")
                ctk.CTkLabel(
                    pill,
                    text=f"PASSO {idx} • {passo['categoria'].upper()}",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    text_color="#bae6fd",
                ).pack(padx=8, pady=2)

                self._criar_label_responsiva(
                    p_card,
                    text=passo["estrategia"],
                    margem_horizontal=28,
                    font=ctk.CTkFont(size=13, weight="bold"),
                    text_color="#f8fafc",
                ).pack(fill="x", padx=12, pady=(2, 4))

                detalhes_passo = (
                    f"Grupo / Modo de ação: {passo['grupo_irac']}\n"
                    f"Seletividade: {sel} ({passo['classe_iobc']})  |  IDs cobertos: {passo['ids_cobertos_no_plano']}\n"
                    f"Momento de aplicação: {passo['momento_aplicacao']}"
                )
                self._criar_label_responsiva(
                    p_card,
                    text=detalhes_passo,
                    margem_horizontal=28,
                    font=ctk.CTkFont(size=12),
                    text_color="#cbd5e1",
                ).pack(fill="x", padx=12, pady=(0, 10))

                linhas_export.append(
                    f"  Passo {idx}: {passo['estrategia']} ({passo['categoria']}) | "
                    f"Grupo: {passo['grupo_irac']} | Seletivo: {sel} ({passo['classe_iobc']}) | "
                    f"IDs: {passo['ids_cobertos_no_plano']}"
                )

        # Ranking detalhado de estratégias
        ctk.CTkLabel(
            self.scroll_mip,
            text="Ranking de Estratégias Compatíveis",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#f8fafc",
        ).pack(anchor="w", padx=8, pady=(12, 4))

        linhas_export.append("\nRANKING DE ESTRATÉGIAS COMPATÍVEIS:")
        for idx, est in enumerate(mip["estrategias_prioritarias"], start=1):
            e_card = ctk.CTkFrame(self.scroll_mip, fg_color="#1e2229", corner_radius=8)
            e_card.pack(fill="x", padx=6, pady=5)

            sel = "Sim" if est["seletivo"] else "Não"
            pct = float(est["percentual_cobertura_especies"])

            self._criar_label_responsiva(
                e_card,
                text=f"{idx}. {est['estrategia']} [{est['grupo_irac']}]",
                margem_horizontal=28,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color="#f8fafc",
            ).pack(fill="x", padx=12, pady=(10, 4))

            # Barra visual de cobertura de espécies
            prog_row = ctk.CTkFrame(e_card, fg_color="transparent")
            prog_row.pack(fill="x", padx=12, pady=(0, 6))

            barra = ctk.CTkProgressBar(
                prog_row,
                height=8,
                progress_color="#22c55e" if pct >= 70 else "#38bdf8",
                fg_color="#0f1115",
            )
            barra.set(min(max(pct / 100.0, 0.0), 1.0))
            barra.pack(side="left", fill="x", expand=True, padx=(0, 10))

            ctk.CTkLabel(
                prog_row,
                text=f"{est['cobertura_especies']}/{mip['total_especies_unicas_praga']} ({pct:.0f}%)",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#94a3b8",
            ).pack(side="right")

            corpo = (
                f"Alvos atendidos: {est['pragas_atendidas']}\n"
                f"Seletivo: {sel}  •  IOBC Joaninhas: {est['classe_iobc_coccinellidae']}\n"
                f"Momento: {est['momento_aplicacao']}\n"
                f"Detalhes: {est['descricao']}"
            )
            self._criar_label_responsiva(
                e_card,
                text=corpo,
                margem_horizontal=28,
                font=ctk.CTkFont(size=12),
                text_color="#cbd5e1",
            ).pack(fill="x", padx=12, pady=(0, 10))

            linhas_export.append(
                f"  {idx}. {est['estrategia']} [{est['grupo_irac']}] - "
                f"Cobertura: {est['cobertura_especies']}/{mip['total_especies_unicas_praga']} ({pct:.0f}%) | "
                f"Alvos: {est['pragas_atendidas']}"
            )

        # Lista de estratégias a evitar se houver inimigo natural
        if mip["estrategias_evitar_com_beneficos"]:
            ev_card = ctk.CTkFrame(
                self.scroll_mip,
                fg_color="#450a0a",
                corner_radius=8,
                border_width=1,
                border_color="#ef4444",
            )
            ev_card.pack(fill="x", padx=6, pady=(10, 6))

            ctk.CTkLabel(
                ev_card,
                text="ESTRATÉGIAS A EVITAR (PRESENÇA DE INIMIGO NATURAL)",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#fca5a5",
            ).pack(anchor="w", padx=12, pady=(8, 2))

            lista_evitar = "\n".join(
                f"• {item}" for item in mip["estrategias_evitar_com_beneficos"]
            )
            self._criar_label_responsiva(
                ev_card,
                text=lista_evitar,
                margem_horizontal=28,
                font=ctk.CTkFont(size=12),
                text_color="#fecaca",
            ).pack(fill="x", padx=12, pady=(0, 10))

            linhas_export.append("\nEVITAR (PRESENÇA DE INIMIGO NATURAL):")
            for item in mip["estrategias_evitar_com_beneficos"]:
                linhas_export.append(f"  - {item}")

        linhas_export.append(
            "\nAviso técnico: Ferramenta de apoio à decisão. Validar com engenheiro agrônomo."
        )
        self.ultimo_relatorio_texto = "\n".join(linhas_export)
        self.btn_exportar.configure(state="normal")

        self.update_idletasks()
        self.tabs.set("2. Cruzamento MIP")

    def _exportar_relatorio_txt(self):
        if not self.ultimo_relatorio_texto:
            return
        caminho = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Arquivo de Texto", "*.txt")],
            initialfile=f"relatorio_mip_{datetime.now().strftime('%Y%m%d_%H%M')}.txt",
            title="Salvar Relatório Agronômico MIP",
        )
        if caminho:
            Path(caminho).write_text(self.ultimo_relatorio_texto, encoding="utf-8")
            messagebox.showinfo(
                "Relatório salvo", f"Relatório exportado com sucesso em:\n{caminho}"
            )

    def _ao_fechar(self):
        self.rodando = False
        if self.worker_thread and self.worker_thread.is_alive():
            self.worker_thread.join(timeout=1.5)
        self.destroy()


if __name__ == "__main__":
    app = AppPragaSoja()
    app.mainloop()