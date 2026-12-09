# Ant Colony Optimization: rota pelas 27 capitais do Brasil

Implementação didática do **Ant System** clássico (ACO) aplicada ao problema do caixeiro-viajante
pelas 27 capitais brasileiras. Material do seminário "ACO, tema 3: Mapa Brilhante".

## Como o algoritmo funciona

1. Cada formiga constrói uma rota completa escolhendo a próxima cidade por roleta,
   com probabilidade proporcional a `feromônio^alpha × (1/distância)^beta`.
2. Mede-se o comprimento total `L` de cada rota.
3. Todo o feromônio evapora: `tau *= (1 - rho)`.
4. Cada formiga deposita `Q / L` nas arestas que usou (rotas curtas reforçam mais).

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `aco_capitais.ipynb` | Notebook com a animação e os experimentos (comece por aqui) |
| `aco_capitais.py` | Algoritmo ACO, dados das capitais e animação em matplotlib |
| `aco_gui.py` | Interface desktop "Mapa Brilhante" (Tkinter + Pillow) |
| `brasil_geo.py` | Contorno simplificado do Brasil usado no mapa |

## Como executar

```bash
pip install -r requirements.txt

python aco_capitais.py --sem-animacao      # só terminal
python aco_capitais.py                     # animação
python aco_capitais.py --inicio SP --iter 300
python aco_gui.py                          # interface Mapa Brilhante (requer Tkinter)
```

Parâmetros: `--alpha` (peso do feromônio, padrão 1), `--beta` (peso da distância, padrão 3),
`--rho` (evaporação, padrão 0,1), `--formigas` (padrão 27), `--seed` (padrão 42).

No Google Colab: envie `aco_capitais.py` para a mesma pasta do notebook e execute as células.

## Resultado de referência

Com a semente 42 e 150 iterações, partindo de Rio Branco (AC):

```
ACO (150 iter), melhor rota: 13,790 km
AC -> RO -> AM -> RR -> AP -> PA -> MA -> PI -> CE -> RN -> PB -> PE -> AL -> SE -> BA -> TO -> DF -> GO -> MG -> ES -> RJ -> SP -> PR -> SC -> RS -> MS -> MT -> AC
```
