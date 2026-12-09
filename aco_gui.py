"""
Interface desktop em Python (Tkinter + NumPy + Pillow) para visualizar o
Ant System clássico percorrendo as 27 capitais do Brasil.
"""

from __future__ import annotations

import ctypes
import math
import time
import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
import numpy as np

from aco_capitais import (
    CAPITAIS,
    LAT,
    LON,
    NOMES,
    SIGLAS,
    ColoniaDeFormigas,
    matriz_distancias,
    rotacionar_rota,
)
from brasil_geo import BRASIL_CONTORNO

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageTk

    TEM_PIL = True
except Exception:
    TEM_PIL = False


# ------------------------------------------------------------------ Paleta visual escura
BG_DEEP = "#05070D"
BG_PANEL = "#141822"
BG_CARD = "#1A202E"
BORDER = "#3A4152"
AMBER = "#FF8C26"
AMBER_LIGHT = "#FFC28A"
TEXT_PRI = "#F5F6F8"
TEXT_SEC = "#C9CED8"
TEXT_MUTED = "#8B93A3"
CYAN = "#38BDF8"
GREEN = "#34D399"

FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"

# Deslocamentos (dx, dy) em pixels para evitar sobreposição entre siglas próximas
LABEL_OFFSETS = {
    "RN": (8, -8), "PB": (9, -2), "PE": (10, 5), "AL": (9, 8), "SE": (8, 9),
    "DF": (7, -8), "GO": (-24, 9), "PR": (-22, -6), "SC": (8, 7), "RS": (8, 7),
    "MG": (-6, -12), "ES": (8, 4), "RJ": (8, 5), "SP": (-20, -9), "AC": (-18, -9),
    "RO": (-18, -9), "RR": (8, -6), "AP": (8, -6), "PA": (7, -9), "MA": (7, -8),
    "PI": (7, 7), "CE": (7, -8), "BA": (8, 4), "TO": (8, -4), "MT": (-22, -7),
    "MS": (8, 4), "AM": (8, -4),
}


def _fmt_km(valor: float) -> str:
    if not np.isfinite(valor):
        return "—"
    return f"{valor:,.0f} km".replace(",", ".")


def _ativar_dpi_windows() -> None:
    """Melhora a nitidez de fontes e canvas em telas de alta densidade no Windows."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


@dataclass
class SnapshotIteracao:
    """Guarda o estado resumido de uma iteração para permitir navegar na linha do tempo."""

    iteracao: int
    tau_triu: np.ndarray
    melhor_rota: list[int] | None
    melhor_L: float
    media_L: float


# ------------------------------------------------------------------ Projeção Geográfica
class MapProjector:
    """Converte (longitude, latitude) para coordenadas de pixel no Canvas."""

    def __init__(self, width: int = 760, height: int = 700, pad: int = 48):
        self.cos_lat0 = math.cos(math.radians(-14.0))
        xs_geo = np.array([p[0] for p in BRASIL_CONTORNO] + list(LON)) * self.cos_lat0
        ys_geo = np.array([p[1] for p in BRASIL_CONTORNO] + list(LAT))
        self.min_x, self.max_x = float(xs_geo.min()), float(xs_geo.max())
        self.min_y, self.max_y = float(ys_geo.min()), float(ys_geo.max())
        self.width = max(200, width)
        self.height = max(200, height)
        self.pad = pad
        self.scale = 1.0
        self.off_x = 0.0
        self.off_y = 0.0
        self.coords_cidades: list[tuple[float, float]] = []
        self.contorno_px: list[tuple[float, float]] = []
        self.resize(self.width, self.height)

    def resize(self, width: int, height: int) -> None:
        self.width = max(200, width)
        self.height = max(200, height)
        usable_w = max(40.0, self.width - 2 * self.pad)
        usable_h = max(40.0, self.height - 2 * self.pad - 20)
        span_x = max(1e-6, self.max_x - self.min_x)
        span_y = max(1e-6, self.max_y - self.min_y)
        self.scale = min(usable_w / span_x, usable_h / span_y)
        draw_w = span_x * self.scale
        draw_h = span_y * self.scale
        self.off_x = (self.width - draw_w) * 0.5
        self.off_y = (self.height - draw_h) * 0.5 + 6.0
        self.coords_cidades = [self.to_px(float(LON[i]), float(LAT[i])) for i in range(len(CAPITAIS))]
        self.contorno_px = [self.to_px(lon, lat) for lon, lat in BRASIL_CONTORNO]

    def to_px(self, lon: float, lat: float) -> tuple[float, float]:
        gx = lon * self.cos_lat0
        px = self.off_x + (gx - self.min_x) * self.scale
        py = self.off_y + (self.max_y - lat) * self.scale
        return px, py

    def cidade_proxima(self, x: float, y: float, raio: float = 20.0) -> int | None:
        """Retorna o índice da capital mais próxima do clique do mouse."""
        melhor_i, melhor_d2 = None, raio * raio
        for i, (cx, cy) in enumerate(self.coords_cidades):
            d2 = (x - cx) ** 2 + (y - cy) ** 2
            if d2 <= melhor_d2:
                melhor_d2 = d2
                melhor_i = i
        return melhor_i


# ------------------------------------------------------------------ Renderizador das Trilhas
class PheromoneRenderer:
    """
    Desenha o mapa base (contorno do Brasil + malha de arestas) e aplica brilho
    suave nas trilhas proporcionais à quantidade de feromônio em cada aresta.
    """

    def __init__(self, projector: MapProjector, pares: list[tuple[int, int]]):
        self.proj = projector
        self.pares = pares
        self._base_key = None
        self._base_img = None
        self._frame_key = None
        self._photo_ref = None

    def _garantir_base(self, mostrar_brasil: bool) -> "Image.Image":
        key = (self.proj.width, self.proj.height, mostrar_brasil)
        if self._base_key == key and self._base_img is not None:
            return self._base_img

        w, h = self.proj.width, self.proj.height
        img = Image.new("RGB", (w, h), (5, 7, 13))
        draw = ImageDraw.Draw(img, "RGBA")

        if mostrar_brasil and len(self.proj.contorno_px) >= 3:
            draw.polygon(self.proj.contorno_px, fill=(10, 15, 27, 255), outline=(34, 47, 72, 220))

        for i, j in self.pares:
            p1 = self.proj.coords_cidades[i]
            p2 = self.proj.coords_cidades[j]
            draw.line([p1, p2], fill=(26, 36, 58, 70), width=1)

        self._base_key = key
        self._base_img = img
        return img

    def renderizar_pil(
        self,
        tau_norm: np.ndarray,
        mostrar_brasil: bool,
        cache_token: tuple | None = None,
    ) -> "ImageTk.PhotoImage":
        # Reutiliza a imagem pronta quando o feromônio não mudou (sub-quadros das formigas)
        if cache_token is not None:
            fkey = (self.proj.width, self.proj.height, mostrar_brasil, cache_token)
            if self._frame_key == fkey and self._photo_ref is not None:
                return self._photo_ref
        else:
            fkey = None

        base = self._garantir_base(mostrar_brasil)
        w, h = base.size

        glow_layer = Image.new("RGB", (w, h), (0, 0, 0))
        g_draw = ImageDraw.Draw(glow_layer)

        core_layer = Image.new("RGB", (w, h), (0, 0, 0))
        c_draw = ImageDraw.Draw(core_layer)

        # Controla a saturação nas primeiras iterações quando muitas arestas têm feromônio parecido
        densidade = float(np.mean(tau_norm))
        fator_densidade = min(1.0, 0.34 / max(0.18, densidade))

        for idx in np.argsort(tau_norm):
            val = float(tau_norm[idx])
            if val < 0.015:
                continue
            i, j = self.pares[idx]
            p1 = self.proj.coords_cidades[i]
            p2 = self.proj.coords_cidades[j]

            v_pow = min(1.0, val ** 1.45) * fator_densidade
            g_draw.line(
                [p1, p2],
                fill=(int(205 * v_pow), int(95 * (v_pow ** 1.1)), int(18 * (v_pow ** 1.4))),
                width=max(2, int(round(1.4 + 7.2 * (val ** 1.7)))),
            )
            c_draw.line(
                [p1, p2],
                fill=(
                    int(255 * min(1.0, 0.22 + 0.78 * v_pow)),
                    int(128 * v_pow + 52 * (v_pow ** 2.6)),
                    int(28 * v_pow + 90 * (v_pow ** 3.2)),
                ),
                width=max(1, int(round(1.0 + 2.8 * (val ** 1.8)))),
            )

        comp = ImageChops.add(base, glow_layer.filter(ImageFilter.GaussianBlur(radius=4.8)))
        comp = ImageChops.lighter(comp, core_layer)

        # Halo suave nos nós das 27 capitais
        node_glow = Image.new("RGB", (w, h), (0, 0, 0))
        n_draw = ImageDraw.Draw(node_glow)
        for cx, cy in self.proj.coords_cidades:
            n_draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(110, 56, 16))
        comp = ImageChops.add(comp, node_glow.filter(ImageFilter.GaussianBlur(radius=4.2)))

        self._frame_key = fkey
        self._photo_ref = ImageTk.PhotoImage(comp)
        return self._photo_ref


# ------------------------------------------------------------------ Gráfico de Convergência
class ConvergenceChart(tk.Canvas):
    """Exibe a evolução do comprimento da melhor rota e da média da colônia."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER, **kwargs)
        self.bind("<Configure>", lambda _e: self._desenhar_ultimo())
        self._ultimo = None

    def atualizar(self, hist_melhor: list[float], hist_media: list[float], n_iter_alvo: int) -> None:
        self._ultimo = (list(hist_melhor), list(hist_media), n_iter_alvo)
        self._desenhar_ultimo()

    def _desenhar_ultimo(self) -> None:
        self.delete("all")
        w = max(220, self.winfo_width())
        h = max(120, self.winfo_height())
        pad_l, pad_r, pad_t, pad_b = 52, 16, 26, 26
        pw = max(40, w - pad_l - pad_r)
        ph = max(40, h - pad_t - pad_b)

        self.create_text(
            12, 11, anchor="w",
            text="CONVERGÊNCIA DA COLÔNIA (KM)",
            fill=TEXT_SEC, font=(FONT_UI, 9, "bold"),
        )

        if not self._ultimo or not self._ultimo[0]:
            self.create_text(w / 2, h / 2, text="Aguardando iterações...", fill=TEXT_MUTED, font=(FONT_UI, 10))
            return

        hist_melhor, hist_media, n_iter_alvo = self._ultimo
        n_pts = len(hist_melhor)
        x_max = max(n_iter_alvo, n_pts, 10)

        vals = [v for v in hist_melhor + hist_media if np.isfinite(v)]
        y_min = min(vals) * 0.94
        y_max = max(vals) * 1.04
        if y_max - y_min < 100:
            y_max = y_min + 1000

        def map_x(it_idx: int) -> float:
            return pad_l + (it_idx / x_max) * pw

        def map_y(val: float) -> float:
            frac = (val - y_min) / max(1e-6, y_max - y_min)
            return pad_t + ph * (1.0 - max(0.0, min(1.0, frac)))

        for step in range(4):
            y_val = y_min + (step / 3.0) * (y_max - y_min)
            yy = map_y(y_val)
            self.create_line(pad_l, yy, pad_l + pw, yy, fill="#242C3D", width=1)
            self.create_text(pad_l - 6, yy, anchor="e", text=f"{y_val / 1000:.0f}k", fill=TEXT_MUTED, font=(FONT_MONO, 8))

        if n_pts >= 2:
            pts_med = [v for k, val in enumerate(hist_media, start=1) if np.isfinite(val) for v in (map_x(k), map_y(val))]
            if len(pts_med) >= 4:
                self.create_line(*pts_med, fill=TEXT_MUTED, width=1.4)

            pts_best = [v for k, val in enumerate(hist_melhor, start=1) if np.isfinite(val) for v in (map_x(k), map_y(val))]
            if len(pts_best) >= 4:
                self.create_line(*pts_best, fill=AMBER, width=2.4)
        elif np.isfinite(hist_melhor[0]):
            self.create_oval(
                map_x(1) - 3, map_y(hist_melhor[0]) - 3,
                map_x(1) + 3, map_y(hist_melhor[0]) + 3,
                fill=AMBER, outline="",
            )

        self.create_line(pad_l, pad_t + ph, pad_l + pw, pad_t + ph, fill=BORDER)
        self.create_text(pad_l, pad_t + ph + 13, anchor="w", text="1", fill=TEXT_MUTED, font=(FONT_MONO, 8))
        self.create_text(pad_l + pw, pad_t + ph + 13, anchor="e", text=f"{x_max} iter", fill=TEXT_MUTED, font=(FONT_MONO, 8))

        self.create_line(w - 175, 11, w - 160, 11, fill=AMBER, width=2.5)
        self.create_text(w - 156, 11, anchor="w", text="Melhor", fill=TEXT_SEC, font=(FONT_UI, 8))
        self.create_line(w - 98, 11, w - 83, 11, fill=TEXT_MUTED, width=1.6)
        self.create_text(w - 79, 11, anchor="w", text="Média", fill=TEXT_MUTED, font=(FONT_UI, 8))


# ------------------------------------------------------------------ Aplicação Principal
class AcoDesktopApp:
    """Janela principal de simulação e controle do ACO clássico."""

    OPCAO_ALEATORIA = "Aleatória (qualquer capital)"

    def __init__(
        self,
        alpha: float = 1.0,
        beta: float = 3.0,
        rho: float = 0.1,
        n_formigas: int = 27,
        n_iter: int = 300,
        seed: int = 42,
        capital_inicial: int | None = 0,
    ):
        _ativar_dpi_windows()
        self.D = matriz_distancias(LAT, LON)
        self.pares = [(i, j) for i in range(len(CAPITAIS)) for j in range(i + 1, len(CAPITAIS))]
        self.triu_i = np.array([i for i, _ in self.pares], dtype=int)
        self.triu_j = np.array([j for _, j in self.pares], dtype=int)

        self.seed_inicial = seed
        self.capital_inicial = capital_inicial

        self.root = tk.Tk()
        self.root.title("ACO · Mapa Brilhante — 27 Capitais do Brasil")
        self.root.configure(bg=BG_DEEP)
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        w = min(1400, max(1080, int(sw * 0.88)))
        h = min(860, max(680, int(sh * 0.86)))
        self.root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")
        self.root.minsize(1040, 660)

        # Estado da animação
        self.rodando = True
        self.sub_progresso = 0.0
        self.sub_em_andamento = False
        self.onda_progresso = 0.0
        self.snapshots: list[SnapshotIteracao] = []
        self.timeline_idx: int | None = None
        self._ultimo_tick = time.perf_counter()
        self._after_id = None
        self._fechando = False

        # Variáveis de interface
        self.var_alpha = tk.DoubleVar(value=alpha)
        self.var_beta = tk.DoubleVar(value=beta)
        self.var_rho = tk.DoubleVar(value=rho)
        self.var_m = tk.IntVar(value=n_formigas)
        self.var_n_iter = tk.IntVar(value=n_iter)
        self.var_vel = tk.DoubleVar(value=0.50)
        self.var_formigas_vis = tk.BooleanVar(value=True)
        self.var_destacar_melhor = tk.BooleanVar(value=True)
        self.var_brasil = tk.BooleanVar(value=True)
        self.var_capital_combo = tk.StringVar(value=self._texto_capital(capital_inicial))

        self.projector = MapProjector()
        self.renderer = PheromoneRenderer(self.projector, self.pares)

        self._configurar_estilos()
        self._construir_ui()
        self._criar_colonia()
        self._atalhos_teclado()

        self.root.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        self.root.bind("<Destroy>", self._on_destroy)
        self._after_id = self.root.after(20, self._tick)

    def _texto_capital(self, idx: int | None) -> str:
        if idx is None:
            return self.OPCAO_ALEATORIA
        return f"{SIGLAS[idx]} · {NOMES[idx]}"

    def _configurar_estilos(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=BG_CARD,
            background=BG_CARD,
            foreground=TEXT_PRI,
            arrowcolor=AMBER_LIGHT,
            bordercolor=BORDER,
        )

    def _construir_ui(self) -> None:
        # ---- Cabeçalho superior
        header = tk.Frame(self.root, bg=BG_PANEL, height=56, highlightthickness=1, highlightbackground=BORDER)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)

        title_box = tk.Frame(header, bg=BG_PANEL)
        title_box.pack(side="left", padx=14, pady=7)
        tk.Label(
            title_box,
            text="ANT COLONY OPTIMIZATION (ANT SYSTEM)",
            bg=BG_PANEL, fg=TEXT_PRI, font=(FONT_UI, 11, "bold"),
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Busca da menor rota entre as 27 capitais do Brasil · Clique em uma capital para escolhê-la como início",
            bg=BG_PANEL, fg=TEXT_MUTED, font=(FONT_UI, 8),
        ).pack(anchor="w")

        # Seletor da capital de partida no topo direito
        ini_box = tk.Frame(header, bg=BG_PANEL)
        ini_box.pack(side="right", padx=14, pady=10)
        tk.Label(
            ini_box, text="Capital inicial:", bg=BG_PANEL, fg=AMBER_LIGHT, font=(FONT_UI, 9, "bold")
        ).pack(side="left", padx=(0, 8))
        opcoes = [self.OPCAO_ALEATORIA] + [f"{SIGLAS[i]} · {NOMES[i]}" for i in range(len(CAPITAIS))]
        self.combo_inicio = ttk.Combobox(
            ini_box, textvariable=self.var_capital_combo, values=opcoes,
            state="readonly", width=26, style="Dark.TCombobox", font=(FONT_UI, 9),
        )
        self.combo_inicio.pack(side="left")
        self.combo_inicio.bind("<<ComboboxSelected>>", self._on_combo_capital)

        # ---- Área principal: Mapa à esquerda + Painel à direita
        main = tk.Frame(self.root, bg=BG_DEEP)
        main.pack(side="top", fill="both", expand=True)
        main.grid_columnconfigure(0, weight=15)
        main.grid_columnconfigure(1, weight=10)
        main.grid_rowconfigure(0, weight=1)

        # Coluna esquerda (Mapa + Barra de reprodução)
        left = tk.Frame(main, bg=BG_DEEP)
        left.grid(row=0, column=0, sticky="nsew", padx=(10, 6), pady=10)
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        self.map_canvas = tk.Canvas(
            left, bg=BG_DEEP, highlightthickness=1, highlightbackground=BORDER, cursor="hand2"
        )
        self.map_canvas.grid(row=0, column=0, sticky="nsew")
        self.map_canvas.bind("<Configure>", self._on_map_resize)
        self.map_canvas.bind("<Button-1>", self._on_map_click)

        transport = tk.Frame(left, bg=BG_PANEL, highlightthickness=1, highlightbackground=BORDER)
        transport.grid(row=1, column=0, sticky="ew", pady=(8, 0))

        row_ctrl = tk.Frame(transport, bg=BG_PANEL)
        row_ctrl.pack(fill="x", padx=10, pady=(7, 4))

        self.btn_play = tk.Button(
            row_ctrl, text="⏸ Pausar (Contínuo)", command=self.toggle_play,
            bg=AMBER, fg="#05070D", activebackground=AMBER_LIGHT,
            relief="flat", font=(FONT_UI, 9, "bold"), padx=12, pady=4, cursor="hand2",
        )
        self.btn_play.pack(side="left", padx=(0, 6))

        tk.Button(
            row_ctrl, text="⏭ +1 Iteração", command=self.avancar_uma_iteracao,
            bg=BG_CARD, fg=TEXT_PRI, activebackground=BORDER,
            relief="flat", font=(FONT_UI, 9), padx=10, pady=4, cursor="hand2",
        ).pack(side="left", padx=3)

        tk.Button(
            row_ctrl, text="↺ Reiniciar", command=self.reiniciar_simulacao,
            bg=BG_CARD, fg=TEXT_SEC, activebackground=BORDER,
            relief="flat", font=(FONT_UI, 9), padx=10, pady=4, cursor="hand2",
        ).pack(side="left", padx=3)

        # Controle simples de velocidade (0.05 = câmera lenta até 10.0 = rápido)
        vel_box = tk.Frame(row_ctrl, bg=BG_PANEL)
        vel_box.pack(side="right")
        tk.Label(vel_box, text="Velocidade (iter/s):", bg=BG_PANEL, fg=TEXT_MUTED, font=(FONT_UI, 8)).pack(side="left", padx=(0, 4))
        tk.Scale(
            vel_box, from_=0.05, to=10.0, resolution=0.05, orient="horizontal",
            variable=self.var_vel, showvalue=True, length=135,
            bg=BG_PANEL, fg=AMBER_LIGHT, troughcolor=BG_CARD, highlightthickness=0,
            activebackground=AMBER, sliderrelief="flat", font=(FONT_MONO, 8),
        ).pack(side="left")

        # Linha do tempo navegável
        row_tl = tk.Frame(transport, bg=BG_PANEL)
        row_tl.pack(fill="x", padx=10, pady=(0, 7))
        self.lbl_tl = tk.Label(
            row_tl, text="Iteração: 0 / 300", bg=BG_PANEL, fg=TEXT_MUTED, font=(FONT_MONO, 8), width=20, anchor="w"
        )
        self.lbl_tl.pack(side="left")
        self.scrubber = tk.Scale(
            row_tl, from_=0, to=1, orient="horizontal", showvalue=False,
            bg=BG_PANEL, fg=AMBER, troughcolor=BG_CARD, highlightthickness=0,
            activebackground=AMBER_LIGHT, sliderrelief="flat",
        )
        self.scrubber.bind("<B1-Motion>", lambda _e: self.root.after_idle(self._on_scrub_usuario))
        self.scrubber.bind("<ButtonRelease-1>", lambda _e: self.root.after_idle(self._on_scrub_usuario))
        self.scrubber.pack(side="left", fill="x", expand=True, padx=(6, 0))

        # Coluna direita (KPIs + Gráfico + Parâmetros + Rota)
        right = tk.Frame(main, bg=BG_DEEP)
        right.grid(row=0, column=1, sticky="nsew", padx=(4, 10), pady=10)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        # 3 Cartões de resumo
        kpi_frame = tk.Frame(right, bg=BG_DEEP)
        kpi_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for c in range(3):
            kpi_frame.grid_columnconfigure(c, weight=1)

        self.kpi_iter = self._criar_kpi_card(kpi_frame, 0, "ITERAÇÃO", "0 / 300", AMBER_LIGHT)
        self.kpi_best = self._criar_kpi_card(kpi_frame, 1, "MELHOR ROTA", "—", AMBER)
        self.kpi_media = self._criar_kpi_card(kpi_frame, 2, "MÉDIA DAS FORMIGAS", "—", TEXT_SEC)

        # Gráfico de convergência
        self.chart = ConvergenceChart(right, height=210)
        self.chart.grid(row=1, column=0, sticky="nsew", pady=(0, 8))

        # Painel único de parâmetros do ACO
        ctrl_card = tk.Frame(right, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        ctrl_card.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        tk.Label(
            ctrl_card, text="PARÂMETROS DO ALGORITMO", bg=BG_CARD, fg=TEXT_SEC, font=(FONT_UI, 9, "bold")
        ).pack(anchor="w", padx=12, pady=(8, 4))

        sliders_box = tk.Frame(ctrl_card, bg=BG_CARD)
        sliders_box.pack(fill="x", padx=12, pady=2)
        sliders_box.grid_columnconfigure(1, weight=1)

        self._add_slider(sliders_box, 0, "α (Feromônio)", self.var_alpha, 0.0, 4.0, 0.1)
        self._add_slider(sliders_box, 1, "β (Distância)", self.var_beta, 0.0, 6.0, 0.1)
        self._add_slider(sliders_box, 2, "ρ (Evaporação)", self.var_rho, 0.01, 0.50, 0.01)
        self._add_slider(sliders_box, 3, "m (Formigas)", self.var_m, 5, 60, 1, is_int=True)
        self._add_slider(sliders_box, 4, "Iterações", self.var_n_iter, 50, 600, 10, is_int=True)

        vis_row = tk.Frame(ctrl_card, bg=BG_CARD)
        vis_row.pack(fill="x", padx=12, pady=(4, 8))
        for txt, var in [
            ("Formigas animadas", self.var_formigas_vis),
            ("Destacar melhor rota", self.var_destacar_melhor),
            ("Contorno do Brasil", self.var_brasil),
        ]:
            tk.Checkbutton(
                vis_row, text=txt, variable=var, command=self._desenhar_mapa,
                bg=BG_CARD, fg=TEXT_SEC, selectcolor=BG_DEEP,
                activebackground=BG_CARD, activeforeground=TEXT_PRI,
                font=(FONT_UI, 8), cursor="hand2",
            ).pack(side="left", padx=(0, 10))

        # Sequência da melhor rota encontrada
        rota_card = tk.Frame(right, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        rota_card.grid(row=3, column=0, sticky="ew")

        self.lbl_rota_titulo = tk.Label(
            rota_card, text="MELHOR ROTA ENCONTRADA", bg=BG_CARD, fg=AMBER_LIGHT, font=(FONT_UI, 8, "bold")
        )
        self.lbl_rota_titulo.pack(anchor="w", padx=12, pady=(8, 4))

        self.txt_rota = tk.Text(
            rota_card, height=3, bg=BG_DEEP, fg=TEXT_PRI, font=(FONT_MONO, 9),
            relief="flat", wrap="word", padx=8, pady=6, highlightthickness=1, highlightbackground=BORDER,
        )
        self.txt_rota.pack(fill="x", padx=12, pady=(0, 8))
        self.txt_rota.config(state="disabled")

    def _criar_kpi_card(self, parent, col: int, titulo: str, valor: str, cor: str) -> tk.Label:
        card = tk.Frame(parent, bg=BG_CARD, highlightthickness=1, highlightbackground=BORDER)
        card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 5, 0))
        tk.Label(card, text=titulo, bg=BG_CARD, fg=TEXT_MUTED, font=(FONT_UI, 7, "bold")).pack(anchor="w", padx=10, pady=(6, 0))
        lbl = tk.Label(card, text=valor, bg=BG_CARD, fg=cor, font=(FONT_MONO, 11, "bold"))
        lbl.pack(anchor="w", padx=10, pady=(1, 6))
        return lbl

    def _add_slider(
        self, parent, row: int, label: str, var: tk.Variable,
        v_min: float, v_max: float, res: float, is_int: bool = False,
    ) -> None:
        tk.Label(parent, text=label, bg=BG_CARD, fg=TEXT_SEC, font=(FONT_UI, 8), width=14, anchor="w").grid(
            row=row, column=0, sticky="w", pady=1
        )
        val_lbl = tk.Label(parent, bg=BG_CARD, fg=AMBER_LIGHT, font=(FONT_MONO, 8, "bold"), width=6, anchor="e")
        val_lbl.grid(row=row, column=2, sticky="e", padx=(6, 0))

        def _upd(_v=None):
            val = var.get()
            val_lbl.config(text=f"{int(val)}" if is_int else f"{val:.2f}")
            self._aplicar_parametros_ao_vivo()

        tk.Scale(
            parent, from_=v_min, to=v_max, resolution=res, orient="horizontal",
            variable=var, showvalue=False, command=_upd,
            bg=BG_CARD, fg=AMBER, troughcolor=BG_DEEP, highlightthickness=0,
            activebackground=AMBER_LIGHT, sliderrelief="flat", width=10,
        ).grid(row=row, column=1, sticky="ew", pady=1)
        val_lbl.config(text=f"{int(var.get())}" if is_int else f"{var.get():.2f}")

    def _atalhos_teclado(self) -> None:
        self.root.bind("<space>", lambda _e: self.toggle_play())
        self.root.bind("<Right>", lambda _e: self.avancar_uma_iteracao())
        self.root.bind("r", lambda _e: self.reiniciar_simulacao())
        self.root.bind("R", lambda _e: self.reiniciar_simulacao())

    # ------------------------------------------------------------------ Controle da Simulação
    def _criar_colonia(self) -> None:
        self.colonia = ColoniaDeFormigas(
            self.D,
            n_formigas=int(self.var_m.get()),
            alpha=float(self.var_alpha.get()),
            beta=float(self.var_beta.get()),
            rho=float(self.var_rho.get()),
            seed=self.seed_inicial,
            capital_inicial=self.capital_inicial,
        )
        self.snapshots = [self._capturar_snapshot()]
        self.timeline_idx = None
        self.sub_progresso = 0.0
        self.sub_em_andamento = False
        self.onda_progresso = 0.0
        self._atualizar_scrubber_range()
        self._atualizar_paineis()
        self._desenhar_mapa()

    def _capturar_snapshot(self) -> SnapshotIteracao:
        triu = self.colonia.tau[self.triu_i, self.triu_j].astype(np.float32).copy()
        media = self.colonia.historico_media[-1] if self.colonia.historico_media else float("nan")
        return SnapshotIteracao(
            iteracao=self.colonia.iteracao,
            tau_triu=triu,
            melhor_rota=list(self.colonia.melhor_rota) if self.colonia.melhor_rota else None,
            melhor_L=self.colonia.melhor_L,
            media_L=media,
        )

    def _aplicar_parametros_ao_vivo(self) -> None:
        if not hasattr(self, "colonia"):
            return
        self.colonia.alpha = float(self.var_alpha.get())
        self.colonia.beta = float(self.var_beta.get())
        self.colonia.rho = float(self.var_rho.get())
        self.colonia.m = int(self.var_m.get())
        self._atualizar_scrubber_range()
        self._atualizar_paineis()

    def definir_capital_inicial(self, idx: int | None) -> None:
        """Altera a capital de partida das formigas e reinicia a busca a partir dela."""
        self.capital_inicial = idx
        self.var_capital_combo.set(self._texto_capital(idx))
        self.reiniciar_simulacao()

    def _on_combo_capital(self, _event=None) -> None:
        sel = self.var_capital_combo.get()
        if sel == self.OPCAO_ALEATORIA:
            self.definir_capital_inicial(None)
        else:
            sigla = sel.split("·")[0].strip()
            if sigla in SIGLAS:
                self.definir_capital_inicial(SIGLAS.index(sigla))

    def toggle_play(self) -> None:
        if self.timeline_idx is not None and self.timeline_idx < len(self.snapshots) - 1:
            self.timeline_idx = None
        if self.colonia.iteracao >= int(self.var_n_iter.get()):
            self.reiniciar_simulacao()
            return
        self.rodando = not self.rodando
        self.btn_play.config(
            text="⏸ Pausar (Contínuo)" if self.rodando else "▶ Modo Contínuo",
            bg=AMBER if self.rodando else GREEN,
        )

    def reiniciar_simulacao(self) -> None:
        self.rodando = True
        self.btn_play.config(text="⏸ Pausar (Contínuo)", bg=AMBER)
        self._criar_colonia()

    def avancar_uma_iteracao(self) -> None:
        self.rodando = False
        self.btn_play.config(text="▶ Modo Contínuo", bg=GREEN)
        self.timeline_idx = None
        self.sub_em_andamento = False
        self.colonia.iterar()
        self.snapshots.append(self._capturar_snapshot())
        self._atualizar_scrubber_range()
        self._atualizar_paineis()
        self._desenhar_mapa()

    def _atualizar_scrubber_range(self) -> None:
        max_s = max(1, len(self.snapshots) - 1)
        self.scrubber.config(to=max_s)
        pos = self.timeline_idx if self.timeline_idx is not None else (len(self.snapshots) - 1)
        self.scrubber.set(pos)
        n_alvo = int(self.var_n_iter.get())
        it_vis = self.snapshots[min(pos, len(self.snapshots) - 1)].iteracao
        self.lbl_tl.config(text=f"Iteração: {it_vis} / {n_alvo}")

    def _on_scrub_usuario(self) -> None:
        self._on_scrub(str(self.scrubber.get()))

    def _on_scrub(self, val_str: str) -> None:
        idx = int(float(val_str))
        if 0 <= idx < len(self.snapshots):
            self.rodando = False
            self.btn_play.config(text="▶ Modo Contínuo", bg=GREEN)
            self.timeline_idx = None if idx == len(self.snapshots) - 1 else idx
            self.sub_em_andamento = False
            self._atualizar_paineis()
            self._desenhar_mapa()

    # ------------------------------------------------------------------ Interação no Mapa
    def _on_map_resize(self, event) -> None:
        self.projector.resize(event.width, event.height)
        self._desenhar_mapa()

    def _on_map_click(self, event) -> None:
        cid = self.projector.cidade_proxima(event.x, event.y, raio=22.0)
        if cid is not None:
            self.definir_capital_inicial(cid)

    # ------------------------------------------------------------------ Loop de Animação 60 FPS
    def _ao_fechar(self) -> None:
        self._fechando = True
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self.root.destroy()

    def _on_destroy(self, event) -> None:
        if event.widget is self.root:
            self._fechando = True
            if self._after_id is not None:
                try:
                    self.root.after_cancel(self._after_id)
                except Exception:
                    pass
                self._after_id = None

    def _tick(self) -> None:
        if self._fechando:
            return
        agora = time.perf_counter()
        dt = min(0.08, max(0.005, agora - self._ultimo_tick))
        self._ultimo_tick = agora

        n_alvo = int(self.var_n_iter.get())
        precisa_redes = False
        vel = float(self.var_vel.get())

        if self.rodando and self.timeline_idx is None:
            if self.colonia.iteracao < n_alvo:
                # Velocidade >= 6 ou formigas ocultas: executa em lotes rápidos para convergir logo
                if vel >= 6.0 or not self.var_formigas_vis.get():
                    lote = max(1, int(round(vel * 0.7)))
                    for _ in range(min(lote, n_alvo - self.colonia.iteracao)):
                        self.colonia.iterar()
                        self.snapshots.append(self._capturar_snapshot())
                    self.sub_em_andamento = False
                    self._atualizar_scrubber_range()
                    self._atualizar_paineis()
                    precisa_redes = True
                else:
                    # Anima as formigas percorrendo as rotas antes de evaporar e depositar
                    if not self.sub_em_andamento:
                        self.colonia.ultimas_rotas = self.colonia.construir_rotas()
                        self.sub_em_andamento = True
                        self.sub_progresso = 0.0

                    self.sub_progresso += dt * vel
                    if self.sub_progresso >= 1.0:
                        self.colonia.finalizar_iteracao(self.colonia.ultimas_rotas)
                        self.sub_em_andamento = False
                        self.sub_progresso = 0.0
                        self.snapshots.append(self._capturar_snapshot())
                        self._atualizar_scrubber_range()
                        self._atualizar_paineis()
                    precisa_redes = True
            else:
                self.rodando = False
                self.btn_play.config(text="↺ Rodar Novamente", bg=GREEN)
                precisa_redes = True

        # Pulso luminoso contínuo na rota ótima quando a busca termina
        if self.colonia.iteracao >= n_alvo and self.colonia.melhor_rota:
            self.onda_progresso = (self.onda_progresso + dt * 0.35) % 1.0
            precisa_redes = True

        if precisa_redes:
            self._desenhar_mapa()

        if not self._fechando:
            self._after_id = self.root.after(16, self._tick)

    # ------------------------------------------------------------------ Atualização Visual
    def _snapshot_visivel(self) -> SnapshotIteracao:
        if self.timeline_idx is not None and 0 <= self.timeline_idx < len(self.snapshots):
            return self.snapshots[self.timeline_idx]
        return self.snapshots[-1]

    def _atualizar_paineis(self) -> None:
        snap = self._snapshot_visivel()
        n_alvo = int(self.var_n_iter.get())

        self.kpi_iter.config(text=f"{snap.iteracao} / {n_alvo}")
        self.kpi_best.config(text=_fmt_km(snap.melhor_L))
        self.kpi_media.config(text=_fmt_km(snap.media_L))

        limite = snap.iteracao
        self.chart.atualizar(
            self.colonia.historico_melhor[:limite],
            self.colonia.historico_media[:limite],
            n_alvo,
        )

        if snap.melhor_rota and np.isfinite(snap.melhor_L):
            rota_exib = rotacionar_rota(snap.melhor_rota, self.capital_inicial) or snap.melhor_rota
            ciclo = rota_exib + [rota_exib[0]]
            seq = " → ".join(SIGLAS[i] for i in ciclo)
            self.lbl_rota_titulo.config(
                text=f"MELHOR ROTA (RECORDE NA ITERAÇÃO {self.colonia.melhor_iteracao} · {_fmt_km(snap.melhor_L)})"
            )
        else:
            seq = "Aguardando primeira iteração..."
            self.lbl_rota_titulo.config(text="MELHOR ROTA ENCONTRADA")

        self.txt_rota.config(state="normal")
        self.txt_rota.delete("1.0", "end")
        self.txt_rota.insert("1.0", seq)
        self.txt_rota.config(state="disabled")

    def _desenhar_mapa(self) -> None:
        c = self.map_canvas
        c.delete("all")
        snap = self._snapshot_visivel()
        tau_triu = snap.tau_triu
        tau_max = max(float(tau_triu.max()), 1e-12)
        tau_norm = tau_triu / tau_max

        if TEM_PIL:
            img = self.renderer.renderizar_pil(
                tau_norm,
                mostrar_brasil=self.var_brasil.get(),
                cache_token=(id(self.colonia), snap.iteracao),
            )
            c.create_image(0, 0, anchor="nw", image=img)
        else:
            self._desenhar_fallback_canvas(tau_norm)

        coords = self.projector.coords_cidades

        # Linha nítida da melhor rota encontrada até aqui
        if self.var_destacar_melhor.get() and snap.melhor_rota:
            ciclo = snap.melhor_rota + [snap.melhor_rota[0]]
            pts_best = [v for k in ciclo for v in coords[k]]
            c.create_line(*pts_best, fill="#FFE6C2", width=1.6, dash=(3, 3))
            if snap.iteracao >= int(self.var_n_iter.get()):
                self._desenhar_onda_otima(ciclo, coords)

        # Formigas animadas percorrendo as arestas
        if self.var_formigas_vis.get() and self.sub_em_andamento and self.colonia.ultimas_rotas:
            self._desenhar_formigas_animadas(coords)

        # Nós e siglas das 27 capitais (destaca a capital inicial em ciano)
        for i, (cx, cy) in enumerate(coords):
            eh_inicio = (i == self.capital_inicial)
            if eh_inicio:
                c.create_oval(cx - 11, cy - 11, cx + 11, cy + 11, outline=CYAN, width=2.0)
            r = 5.0 if eh_inicio else 3.6
            c.create_oval(cx - r - 1.5, cy - r - 1.5, cx + r + 1.5, cy + r + 1.5, fill=AMBER, outline="")
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=CYAN if eh_inicio else TEXT_PRI, outline="")

            dx, dy = LABEL_OFFSETS.get(SIGLAS[i], (7, -6))
            texto = f"{SIGLAS[i]} (Início)" if eh_inicio else SIGLAS[i]
            c.create_text(
                cx + dx, cy + dy,
                text=texto,
                fill=CYAN if eh_inicio else TEXT_SEC,
                font=(FONT_UI, 8, "bold" if eh_inicio else "normal"),
                anchor="w",
            )

        # Badge de estado no canto superior esquerdo do mapa
        ini_txt = "Origem aleatória" if self.capital_inicial is None else f"Partida: {SIGLAS[self.capital_inicial]} ({NOMES[self.capital_inicial]})"
        status_txt = f"{ini_txt}  ·  Iteração {snap.iteracao}/{int(self.var_n_iter.get())}"
        c.create_rectangle(12, 12, 12 + max(250, len(status_txt) * 7 + 16), 36, fill=BG_PANEL, outline=BORDER)
        c.create_text(22, 24, anchor="w", text=status_txt, fill=TEXT_SEC, font=(FONT_UI, 8, "bold"))

    def _desenhar_fallback_canvas(self, tau_norm: np.ndarray) -> None:
        """Renderização alternativa caso Pillow não esteja disponível."""
        c = self.map_canvas
        if self.var_brasil.get() and len(self.projector.contorno_px) >= 3:
            pts = [v for p in self.projector.contorno_px for v in p]
            c.create_polygon(*pts, fill="#0B101B", outline="#243047", width=1.4)
        for idx in np.argsort(tau_norm):
            val = float(tau_norm[idx])
            if val < 0.02:
                continue
            i, j = self.pares[idx]
            x1, y1 = self.projector.coords_cidades[i]
            x2, y2 = self.projector.coords_cidades[j]
            r = int(18 + 237 * (val ** 1.3))
            g = int(24 + 120 * (val ** 1.3))
            b = int(38 + 20 * (val ** 2))
            c.create_line(x1, y1, x2, y2, fill=f"#{r:02x}{g:02x}{b:02x}", width=1.0 + 3.5 * (val ** 1.7))

    def _desenhar_formigas_animadas(self, coords: list[tuple[float, float]]) -> None:
        c = self.map_canvas
        rotas = self.colonia.ultimas_rotas
        n = self.colonia.n
        prog = min(0.999, max(0.0, self.sub_progresso))
        pos_f = prog * n
        seg_idx = int(pos_f)
        t_local = pos_f - seg_idx

        for rota in rotas:
            u = rota[seg_idx % n]
            v = rota[(seg_idx + 1) % n]
            x1, y1 = coords[u]
            x2, y2 = coords[v]
            ax = x1 + (x2 - x1) * t_local
            ay = y1 + (y2 - y1) * t_local
            tx = x1 + (x2 - x1) * max(0.0, t_local - 0.25)
            ty = y1 + (y2 - y1) * max(0.0, t_local - 0.25)
            c.create_line(tx, ty, ax, ay, fill=AMBER_LIGHT, width=1.5)
            c.create_oval(ax - 2.3, ay - 2.3, ax + 2.3, ay + 2.3, fill="#FFF7EB", outline="")

    def _desenhar_onda_otima(self, ciclo: list[int], coords: list[tuple[float, float]]) -> None:
        c = self.map_canvas
        n = len(ciclo) - 1
        idx_f = self.onda_progresso * n
        seg = int(idx_f) % n
        t = idx_f - int(idx_f)
        u, v = ciclo[seg], ciclo[seg + 1]
        x1, y1 = coords[u]
        x2, y2 = coords[v]
        ox = x1 + (x2 - x1) * t
        oy = y1 + (y2 - y1) * t
        c.create_oval(ox - 6, oy - 6, ox + 6, oy + 6, fill=AMBER_LIGHT, outline=TEXT_PRI, width=1.2)

    def executar(self) -> None:
        self.root.mainloop()


def executar_app(**kwargs) -> None:
    app = AcoDesktopApp(**kwargs)
    app.executar()
