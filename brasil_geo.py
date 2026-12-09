"""
Contorno geográfico simplificado do Brasil em coordenadas (longitude, latitude)
para renderização offline em segundo plano na visualização "Mapa Brilhante".
"""

# Polígono simplificado do território brasileiro (sentido horário a partir de RR)
BRASIL_CONTORNO = [
    (-60.21, 5.27),   # Monte Caburaí (RR)
    (-59.80, 4.20),
    (-56.50, 2.20),   # Fronteira PA/Suriname
    (-54.00, 2.10),
    (-52.30, 3.80),
    (-51.55, 4.43),   # Oiapoque (AP)
    (-49.90, 2.00),
    (-50.60, 0.20),   # Foz do Amazonas / Macapá
    (-48.40, -0.60),  # Ilha de Marajó
    (-48.10, -1.30),  # Belém
    (-46.00, -1.05),
    (-44.15, -2.45),  # São Luís
    (-41.80, -2.75),  # Delta do Parnaíba
    (-38.50, -3.72),  # Fortaleza
    (-37.10, -4.75),
    (-35.20, -5.78),  # Natal
    (-34.79, -7.15),  # Ponta do Seixas / João Pessoa
    (-34.86, -8.06),  # Recife
    (-35.72, -9.68),  # Maceió
    (-37.04, -10.92), # Aracaju
    (-38.48, -12.98), # Salvador
    (-39.02, -14.80), # Ilhéus
    (-39.20, -17.90), # Caravelas
    (-40.30, -20.32), # Vitória
    (-41.00, -21.95), # Cabo de São Tomé
    (-42.02, -22.97), # Arraial do Cabo
    (-43.17, -22.92), # Rio de Janeiro
    (-46.30, -23.98), # Santos
    (-48.48, -25.55), # Paranaguá
    (-48.45, -27.60), # Florianópolis
    (-49.70, -29.35), # Torres
    (-52.10, -32.15), # Rio Grande
    (-53.37, -33.74), # Chuí (RS)
    (-55.55, -30.90),
    (-57.60, -30.18), # Barra do Quaraí
    (-55.65, -27.95),
    (-53.65, -27.15),
    (-54.59, -25.54), # Foz do Iguaçu
    (-54.25, -24.05), # Guaíra
    (-55.72, -22.53), # Ponta Porã
    (-57.95, -22.10),
    (-57.65, -19.01), # Corumbá
    (-58.35, -16.40),
    (-60.35, -15.10),
    (-60.40, -13.50),
    (-63.10, -12.60),
    (-65.34, -10.78), # Guajará-Mirim
    (-67.20, -10.20),
    (-69.55, -10.95), # Assis Brasil (AC)
    (-70.60, -9.40),
    (-73.99, -7.55),  # Extremo oeste (Mâncio Lima)
    (-72.80, -6.20),
    (-69.94, -4.23),  # Tabatinga
    (-69.20, -1.60),
    (-67.05, 1.25),   # Cabeça do Cachorro
    (-65.95, 0.80),   # Pico da Neblina
    (-63.50, 2.30),
    (-61.15, 4.48),   # Pacaraima
]

# Divisores regionais sutis (linhas internas opcionais para referência visual leve)
BRASIL_REGIOES_LINHAS = [
    # Arco Norte-Centro-Oeste (aproximado)
    [(-60.35, -15.10), (-57.60, -17.50), (-54.20, -22.00)],
]
