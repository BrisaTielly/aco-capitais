<div align="center">

# 🐜 Ant Colony Optimization
### Rota pelas 27 capitais do Brasil

*Nenhuma formiga sabe o caminho. Mas a colônia sabe.*

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557c)
![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)

<img src="img/aco_animacao.gif" alt="Animação do ACO: o feromônio se concentra na melhor rota pelas capitais" width="100%">

</div>

---

## 📍 O problema

Partindo de **Rio Branco (AC)**, qual é o menor caminho que passa por **todas as 27 capitais** e volta ao início?

Esse é o clássico **Problema do Caixeiro-Viajante**. Com 27 cidades existem **26!/2 ≈ 2 × 10²⁶** rotas possíveis, então testar todas é inviável. Em vez disso, deixamos uma colônia de formigas virtuais descobrir um bom caminho.

## 🧠 Como o algoritmo funciona

Esta é a versão clássica e didática do método, o **Ant System** (Dorigo, 1992). A cada iteração:

| Passo | O que acontece | Fórmula |
|:---:|---|---|
| **1** | Cada formiga monta uma rota completa, sorteando a próxima cidade por roleta | P(i→j) ∝ τ<sub>ij</sub><sup>α</sup> · η<sub>ij</sub><sup>β</sup>,  com η = 1/distância |
| **2** | Mede-se o comprimento total de cada rota | L = Σ d<sub>ij</sub> |
| **3** | Todo o feromônio do mapa evapora um pouco | τ ← (1 − ρ) · τ |
| **4** | Cada formiga deposita feromônio nas arestas que usou | τ<sub>ij</sub> ← τ<sub>ij</sub> + Q / L |

Rotas curtas depositam mais feromônio, atraem mais formigas e são reforçadas. Rotas ruins evaporam e são esquecidas. **Ninguém coordena nada:** o caminho bom aparece da soma de decisões simples e locais.

### Parâmetros

| Símbolo | Significado | Padrão |
|:---:|---|:---:|
| α | peso do feromônio (a memória coletiva) | 1 |
| β | peso da distância (a visão local) | 3 |
| ρ | taxa de evaporação | 0,1 |
| m | formigas por iteração | 27 |

## 📊 Resultados

Os resultados abaixo usam semente 42 e 150 iterações. Rode `aco_capitais.ipynb` para reproduzir.

| Configuração | Melhor rota | Média final das formigas |
|---|:---:|:---:|
| **ACO padrão** (α = 1, β = 3) | **13.790 km** ✅ | 14.327 km |
| Vizinho mais próximo (referência) | 14.238 km | — |
| Sem distância (β = 0) | 34.083 km | 46.855 km |
| Sem feromônio (α = 0) | 14.527 km | 22.387 km |

A tabela mostra três coisas:
- **O ACO supera a heurística gulosa** do vizinho mais próximo em quase 450 km.
- **Sem a distância (β = 0)**, as formigas andam praticamente às cegas e a rota fica 2,5 vezes maior.
- **Sem o feromônio (α = 0)**, não há aprendizado coletivo. Cada formiga decide sozinha e a média não converge.

<div align="center">
<img src="img/aco_final.png" alt="Melhor rota encontrada e curva de convergência" width="100%">

**Melhor rota:** AC → RO → AM → RR → AP → PA → MA → PI → CE → RN → PB → PE → AL → SE → BA → TO → DF → GO → MG → ES → RJ → SP → PR → SC → RS → MS → MT → AC
</div>

## 🚀 Como executar

```bash
git clone https://github.com/BrisaTielly/aco-capitais.git
cd aco-capitais
pip install -r requirements.txt
```

| Comando | O que faz |
|---|---|
| `python aco_gui.py` | ✨ Interface **Mapa Brilhante** (Tkinter) |
| `python aco_capitais.py` | Animação interativa |
| `python aco_capitais.py --sem-animacao` | Só o resultado no terminal |
| `python aco_capitais.py --inicio SP --iter 300` | Começa em São Paulo, com 300 iterações |
| `python aco_capitais.py --alpha 1 --beta 5 --rho 0.2` | Troca os parâmetros |

> 💡 **No Google Colab:** envie `aco_capitais.py` para a mesma pasta do notebook e execute as células.

## 📁 Estrutura

```
aco-capitais/
├── aco_capitais.ipynb   # notebook: animação + experimentos (comece por aqui)
├── aco_capitais.py      # algoritmo Ant System e dados das 27 capitais
├── aco_gui.py           # interface desktop "Mapa Brilhante"
├── brasil_geo.py        # contorno simplificado do Brasil
└── img/                 # animação e figuras deste README
```

## 📚 Referências

- DORIGO, M.; MANIEZZO, V.; COLORNI, A. *Ant System: optimization by a colony of cooperating agents*. IEEE Transactions on Systems, Man, and Cybernetics, Part B, v. 26, n. 1, p. 29–41, 1996.
- DORIGO, M.; STÜTZLE, T. *Ant Colony Optimization*. MIT Press, 2004.
- GOSS, S. et al. *Self-organized shortcuts in the Argentine ant*. Naturwissenschaften, v. 76, p. 579–581, 1989. (o experimento da ponte dupla)

---

<div align="center"><sub>Seminário · ACO, tema 3: Mapa Brilhante</sub></div>
