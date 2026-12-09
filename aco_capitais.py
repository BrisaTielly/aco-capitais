"""
Ant Colony Optimization (Ant System clássico) - rota pelas 27 capitais do Brasil.

Este módulo implementa a versão mais simples e didática do algoritmo ACO:
1. Cada formiga constrói uma rota completa escolhendo a próxima cidade pela roleta
   probabilística ponderada por  (feromônio ^ alpha) * (visibilidade ^ beta),
   onde a visibilidade é o inverso da distância: eta = 1 / distância.
2. Medimos o comprimento total L de cada rota encontrada.
3. Todo o feromônio do grafo evapora um pouco: tau *= (1 - rho).
4. Cada formiga deposita Q / L nas arestas que usou (rotas menores depositam mais).

Uso:
    python aco_capitais.py                   # abre a animação desktop interativa
    python aco_capitais.py --inicio SP       # inicia a busca em São Paulo
    python aco_capitais.py --iter 300        # define o número de iterações
    python aco_capitais.py --sem-animacao    # executa apenas no terminal
"""

from __future__ import annotations

import argparse
import numpy as np

# ------------------------------------------------------------------ Dados das 27 capitais
# Cada tupla guarda: (sigla, nome da capital, latitude, longitude)
CAPITAIS = [
    ("AC", "Rio Branco", -9.97, -67.81), ("AL", "Maceió", -9.67, -35.74),
    ("AP", "Macapá", 0.03, -51.07), ("AM", "Manaus", -3.12, -60.02),
    ("BA", "Salvador", -12.97, -38.50), ("CE", "Fortaleza", -3.73, -38.52),
    ("DF", "Brasília", -15.79, -47.88), ("ES", "Vitória", -20.32, -40.34),
    ("GO", "Goiânia", -16.69, -49.26), ("MA", "São Luís", -2.53, -44.30),
    ("MT", "Cuiabá", -15.60, -56.10), ("MS", "Campo Grande", -20.45, -54.62),
    ("MG", "Belo Horizonte", -19.92, -43.94), ("PA", "Belém", -1.46, -48.49),
    ("PB", "João Pessoa", -7.12, -34.86), ("PR", "Curitiba", -25.43, -49.27),
    ("PE", "Recife", -8.05, -34.88), ("PI", "Teresina", -5.09, -42.80),
    ("RJ", "Rio de Janeiro", -22.91, -43.17), ("RN", "Natal", -5.79, -35.21),
    ("RS", "Porto Alegre", -30.03, -51.23), ("RO", "Porto Velho", -8.76, -63.90),
    ("RR", "Boa Vista", 2.82, -60.67), ("SC", "Florianópolis", -27.59, -48.55),
    ("SP", "São Paulo", -23.55, -46.63), ("SE", "Aracaju", -10.91, -37.07),
    ("TO", "Palmas", -10.18, -48.33),
]
SIGLAS = [c[0] for c in CAPITAIS]
NOMES = [c[1] for c in CAPITAIS]
LAT = np.array([c[2] for c in CAPITAIS], dtype=float)
LON = np.array([c[3] for c in CAPITAIS], dtype=float)


def matriz_distancias(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """
    Calcula a matriz D[i, j] com a distância em linha reta (fórmula de haversine), em km,
    entre todos os pares de capitais considerando a curvatura da Terra.
    """
    raio_terra_km = 6371.0
    la, lo = np.radians(lat), np.radians(lon)
    dla = la[:, None] - la[None, :]
    dlo = lo[:, None] - lo[None, :]
    a = np.sin(dla / 2) ** 2 + np.cos(la[:, None]) * np.cos(la[None, :]) * np.sin(dlo / 2) ** 2
    return 2.0 * raio_terra_km * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def comprimento(rota: list[int], d_mat: np.ndarray) -> float:
    """Soma as distâncias de um ciclo fechado: passa por todas as cidades e volta à origem."""
    n = len(rota)
    return float(sum(d_mat[rota[i], rota[(i + 1) % n]] for i in range(n)))


def vizinho_mais_proximo(d_mat: np.ndarray, inicio: int = 0) -> list[int]:
    """Heurística gulosa simples usada apenas para estimar o feromônio inicial tau_0."""
    n = len(d_mat)
    rota = [inicio]
    livre = set(range(n)) - {inicio}
    while livre:
        atual = rota[-1]
        prox = min(livre, key=lambda j: d_mat[atual, j])
        rota.append(prox)
        livre.remove(prox)
    return rota


def rotacionar_rota(rota: list[int] | None, inicio: int | None) -> list[int] | None:
    """Reordena o ciclo fechado para que comece na capital inicial escolhida."""
    if rota is None or inicio is None or inicio not in rota:
        return rota
    pos = rota.index(inicio)
    return rota[pos:] + rota[:pos]


def resolver_capital(valor: str | None) -> int | None:
    """Converte sigla (ex: 'SP') ou índice ('24') para índice da capital, ou None se 'aleatoria'."""
    if valor is None:
        return 0
    limpo = valor.strip().upper()
    if limpo in ("ALEATORIA", "ALEATÓRIA", "RANDOM", "NONE", "-1"):
        return None
    if limpo in SIGLAS:
        return SIGLAS.index(limpo)
    if limpo.isdigit() and 0 <= int(limpo) < len(CAPITAIS):
        return int(limpo)
    raise ValueError(f"Capital inválida '{valor}'. Use uma sigla (ex: SP, RJ, PE) ou 'aleatoria'.")


# ------------------------------------------------------------------ Algoritmo ACO (Ant System)
class ColoniaDeFormigas:
    """
    Implementação didática do Ant System clássico (ACO).

    Atributos principais:
    - D: matriz simétrica de distâncias entre as n cidades.
    - eta: matriz de visibilidade (1 / D), o conhecimento local do problema.
    - tau: matriz de feromônio, a memória coletiva compartilhada pelas formigas.
    - alpha: peso dado ao feromônio (memória coletiva).
    - beta: peso dado à visibilidade (atração por cidades próximas).
    - rho: taxa de evaporação a cada iteração (0 < rho < 1).
    - capital_inicial: índice da cidade de partida (ou None para sortear a origem).
    """

    def __init__(
        self,
        D: np.ndarray,
        n_formigas: int | None = None,
        alpha: float = 1.0,
        beta: float = 3.0,
        rho: float = 0.1,
        Q: float = 1.0,
        seed: int = 42,
        capital_inicial: int | None = 0,
    ):
        self.D = D
        self.n = len(D)
        self.m = int(n_formigas or self.n)
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.rho = float(rho)
        self.Q = float(Q)
        self.seed = int(seed)
        self.capital_inicial = capital_inicial
        self.rng = np.random.default_rng(self.seed)

        # Passo preparatório: calcula a visibilidade eta = 1 / distância
        with np.errstate(divide="ignore"):
            self.eta = np.where(D > 0, 1.0 / D, 0.0)

        # Feromônio inicial uniforme (tau_0 = m / L_vizinho_mais_proximo)
        ref_inicio = 0 if capital_inicial is None else capital_inicial
        l_nn = comprimento(vizinho_mais_proximo(D, inicio=ref_inicio), D)
        self.tau = np.full((self.n, self.n), self.m / l_nn, dtype=float)
        np.fill_diagonal(self.tau, 0.0)

        self.iteracao = 0
        self.melhor_rota: list[int] | None = None
        self.melhor_L = float("inf")
        self.melhor_iteracao = 0

        self.ultimas_rotas: list[list[int]] = []
        self.ultimos_Ls: list[float] = []
        self.historico_melhor: list[float] = []
        self.historico_media: list[float] = []

    def _matriz_pesos(self) -> np.ndarray:
        """
        Pré-calcula a matriz de atratividade de todas as arestas:
            peso[i, j] = (tau[i, j] ** alpha) * (eta[i, j] ** beta)
        """
        tau_seguro = np.maximum(self.tau, 1e-15)
        return (tau_seguro ** self.alpha) * (self.eta ** self.beta)

    def _construir_rota(self, peso: np.ndarray) -> list[int]:
        """
        Constrói o caminho de uma única formiga passo a passo:
        - Começa na capital escolhida (ou em uma aleatória, se capital_inicial for None).
        - A cada passo, zera as cidades já visitadas e sorteia a próxima por roleta.
        """
        if self.capital_inicial is not None:
            inicio = int(self.capital_inicial)
        else:
            inicio = int(self.rng.integers(self.n))

        rota = [inicio]
        visitado = np.zeros(self.n, dtype=bool)
        visitado[inicio] = True

        for _ in range(self.n - 1):
            atual = rota[-1]
            # Probabilidade proporcional ao peso apenas para cidades ainda não visitadas
            p = np.where(visitado, 0.0, peso[atual])
            soma = float(p.sum())
            if soma <= 0.0 or not np.isfinite(soma):
                # Fallback seguro caso alpha/beta produzam pesos zerados
                livres = np.flatnonzero(~visitado)
                proxima = int(self.rng.choice(livres))
            else:
                p = p / soma
                proxima = int(self.rng.choice(self.n, p=p))
            rota.append(proxima)
            visitado[proxima] = True

        return rota

    def construir_rotas(self) -> list[list[int]]:
        """Etapa 1 do Ant System: todas as m formigas constroem uma rota completa."""
        peso = self._matriz_pesos()
        return [self._construir_rota(peso) for _ in range(self.m)]

    def finalizar_iteracao(self, rotas: list[list[int]]) -> tuple[list[list[int]], list[float]]:
        """
        Etapas 2, 3 e 4 do Ant System sobre rotas já construídas:
        2. Avaliar: mede a distância total L de cada rota.
        3. Evaporar: reduz todo o feromônio pelo fator (1 - rho).
        4. Depositar: cada formiga soma Q / L nas arestas que percorreu.
        """
        # 2. Avaliar todas as rotas e atualizar o melhor recorde global
        ls = [comprimento(r, self.D) for r in rotas]
        k_melhor = int(np.argmin(ls))
        if ls[k_melhor] < self.melhor_L:
            self.melhor_L = ls[k_melhor]
            self.melhor_rota = rotacionar_rota(rotas[k_melhor], self.capital_inicial)
            self.melhor_iteracao = self.iteracao + 1

        # 3. Evaporar todo o feromônio do grafo
        self.tau *= (1.0 - self.rho)

        # 4. Depositar feromônio proporcional à qualidade da rota (Q / L)
        for r, l_val in zip(rotas, ls):
            deposito = self.Q / l_val
            for k in range(self.n):
                a, b = r[k], r[(k + 1) % self.n]
                self.tau[a, b] += deposito
                self.tau[b, a] += deposito  # grafo não direcionado (simétrico)

        self.iteracao += 1
        self.ultimas_rotas = rotas
        self.ultimos_Ls = ls
        self.historico_melhor.append(self.melhor_L)
        self.historico_media.append(float(np.mean(ls)))
        return rotas, ls

    def iterar(self) -> tuple[list[list[int]], list[float]]:
        """Executa uma iteração completa (Construir -> Avaliar -> Evaporar -> Depositar)."""
        rotas = self.construir_rotas()
        return self.finalizar_iteracao(rotas)


# ------------------------------------------------------------------ Animação (Desktop ou Matplotlib)
def animar(colonia: ColoniaDeFormigas, n_iter: int = 300, mostrar: bool = True, passos_por_quadro: int = 1):
    """
    Abre a janela desktop interativa quando mostrar=True.
    Quando mostrar=False, gera a animação em Matplotlib para exportação/notebook.
    """
    if mostrar:
        from aco_gui import executar_app

        executar_app(
            alpha=colonia.alpha,
            beta=colonia.beta,
            rho=colonia.rho,
            n_formigas=colonia.m,
            n_iter=n_iter,
            seed=colonia.seed,
            capital_inicial=colonia.capital_inicial,
        )
        return None

    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation
    from matplotlib.collections import LineCollection

    tinta, ambar, cinza = "#1B1A17", "#D9731A", "#9A958C"
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(13, 6.5), gridspec_kw={"width_ratios": [1.15, 1]})
    fig.patch.set_facecolor("white")
    pares = [(i, j) for i in range(colonia.n) for j in range(i + 1, colonia.n)]
    segs = [[(LON[i], LAT[i]), (LON[j], LAT[j])] for i, j in pares]
    trilhas = LineCollection(segs, colors=ambar, linewidths=0)
    ax.add_collection(trilhas)
    (linha_melhor,) = ax.plot([], [], color=tinta, lw=1.4, ls=(0, (1, 2)))
    ax.scatter(LON, LAT, s=22, color=tinta, zorder=3)
    for s, x, y in zip(SIGLAS, LON, LAT):
        ax.annotate(s, (x, y), xytext=(4, 3), textcoords="offset points", fontsize=8, color=tinta)
    ax.set_aspect("equal")
    ax.axis("off")
    titulo = ax.set_title("", loc="left", fontsize=12, color=tinta)

    (l_media,) = ax2.plot([], [], color=cinza, lw=1, label="média das formigas")
    (l_melhor,) = ax2.plot([], [], color=ambar, lw=2.2, label="melhor até agora")
    ax2.set_xlim(0, n_iter)
    ax2.set_xlabel("iteração")
    ax2.set_ylabel("comprimento da rota (km)")
    ax2.spines[["top", "right"]].set_visible(False)
    ax2.legend(frameon=False)

    def passo(quadro: int):
        for _ in range(passos_por_quadro):
            colonia.iterar()
        it = (quadro + 1) * passos_por_quadro - 1
        t = np.array([colonia.tau[i, j] for i, j in pares])
        t = t / max(float(t.max()), 1e-12)
        trilhas.set_linewidths(4.5 * t ** 2)
        trilhas.set_alpha(None)
        trilhas.set_color([(0.85, 0.45, 0.10, float(min(1, v ** 1.5))) for v in t])
        if colonia.melhor_rota:
            r = colonia.melhor_rota + [colonia.melhor_rota[0]]
            linha_melhor.set_data(LON[r], LAT[r])
        x = np.arange(1, len(colonia.historico_melhor) + 1)
        l_media.set_data(x, colonia.historico_media)
        l_melhor.set_data(x, colonia.historico_melhor)
        ax2.set_ylim(min(colonia.historico_melhor) * 0.95, max(colonia.historico_media[:1] + [1]) * 1.05)
        titulo.set_text(f"iteração {it + 1}   ·   melhor rota: {colonia.melhor_L:,.0f} km".replace(",", "."))
        return trilhas, linha_melhor, l_media, l_melhor, titulo

    anim = FuncAnimation(fig, passo, frames=max(1, n_iter // passos_por_quadro), interval=60, blit=False, repeat=False)
    plt.tight_layout()
    return anim


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="ACO clássico pelas 27 capitais do Brasil")
    ap.add_argument("--iter", type=int, default=300, help="Número de iterações (padrão: 300)")
    ap.add_argument("--alpha", type=float, default=1.0, help="Peso do feromônio (alpha)")
    ap.add_argument("--beta", type=float, default=3.0, help="Peso da distância (beta)")
    ap.add_argument("--rho", type=float, default=0.1, help="Taxa de evaporação (rho)")
    ap.add_argument("--formigas", type=int, default=27, help="Número de formigas por iteração")
    ap.add_argument("--inicio", type=str, default="AC", help="Sigla da capital inicial (ex: SP) ou 'aleatoria'")
    ap.add_argument("--seed", type=int, default=42, help="Semente aleatória")
    ap.add_argument("--sem-animacao", action="store_true", help="Executa apenas no terminal")
    a = ap.parse_args()

    cap_ini = resolver_capital(a.inicio)
    D = matriz_distancias(LAT, LON)

    if a.sem_animacao:
        col = ColoniaDeFormigas(
            D,
            n_formigas=a.formigas,
            alpha=a.alpha,
            beta=a.beta,
            rho=a.rho,
            seed=a.seed,
            capital_inicial=cap_ini,
        )
        nome_ini = "Aleatória" if cap_ini is None else f"{SIGLAS[cap_ini]} ({NOMES[cap_ini]})"
        print(f"Capital inicial: {nome_ini}")
        for _ in range(a.iter):
            col.iterar()
        print(f"ACO ({a.iter} iter), melhor rota: {col.melhor_L:,.0f} km")
        if col.melhor_rota:
            ciclo = col.melhor_rota + [col.melhor_rota[0]]
            print(" -> ".join(SIGLAS[i] for i in ciclo))
    else:
        from aco_gui import executar_app

        executar_app(
            alpha=a.alpha,
            beta=a.beta,
            rho=a.rho,
            n_formigas=a.formigas,
            n_iter=a.iter,
            seed=a.seed,
            capital_inicial=cap_ini,
        )
