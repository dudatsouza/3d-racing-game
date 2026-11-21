"""Constantes de configuração do jogo 3D: janela, cores, câmera, iluminação,
física, traçado da pista, tráfego e teclas.

Unidades de mundo: metros. Eixo Y aponta para cima; o carro olha para +Z
no seu próprio sistema de coordenadas local.
"""

import glfw

# --- Janela ---
LARGURA_TELA = 1100
ALTURA_TELA = 700
TITULO_JANELA = "Corrida 3D - Computação Gráfica"

# --- Cores (RGB em 0..1) ---
COR_ASFALTO_2 = (0.27, 0.27, 0.30)
COR_ZEBRA_1 = (0.85, 0.15, 0.15)
COR_ZEBRA_2 = (0.95, 0.95, 0.95)
COR_FAIXA_CENTRAL = (0.95, 0.95, 0.90)
COR_LARGADA_1 = (0.05, 0.05, 0.05)
COR_LARGADA_2 = (0.95, 0.95, 0.95)

COR_CARRO_JOGADOR = (0.80, 0.10, 0.10)
COR_VIDRO = (0.10, 0.12, 0.18)
COR_FAROL = (1.00, 0.95, 0.70)
COR_PNEU = (0.08, 0.08, 0.08)
COR_PNEU_FAIXA = (0.30, 0.30, 0.30)
COR_CALOTA = (0.70, 0.70, 0.75)

COR_TRONCO = (0.40, 0.26, 0.13)
COR_COPA_1 = (0.10, 0.40, 0.15)
COR_COPA_2 = (0.15, 0.48, 0.18)
COR_PORTICO = (0.85, 0.85, 0.85)
COR_FAIXA_PORTICO = (0.80, 0.10, 0.10)

# --- Câmera / projeção perspectiva ---
CAMPO_DE_VISAO_GRAUS = 60.0
PLANO_PERTO = 0.3
PLANO_LONGE = 1500.0
DISTANCIA_CAMERA_ATRAS = 8.0          # câmera de perseguição: metros atrás do carro
ALTURA_CAMERA_PERSEGUICAO = 3.2
SUAVIZACAO_CAMERA = 6.0               # quanto maior, mais rápido a câmera alcança o carro
ALTURA_CAMERA_AEREA = 70.0
DISTANCIA_CAMERA_AEREA = 35.0

# --- Pista ---
# Pontos (x, y=altura, z) por onde a pista passa. Entre cada par vizinho há um trecho de
# Bézier cúbica (pista.py); o último ponto se liga de volta ao primeiro, fechando o circuito.
PONTOS_CONTROLE_PISTA = [
    (0, 0, 0),
    (0, 0, 180),
    (25, 4, 320),
    (120, 12, 400),
    (250, 18, 385),
    (330, 12, 295),
    (300, 4, 185),
    (370, 0, 90),
    (490, 6, 60),
    (560, 18, -60),
    (490, 22, -185),
    (345, 12, -210),
    (225, 3, -130),
    (120, 0, -205),
    (15, 0, -160),
]
CIRCUITOS = (
    ("Serra Alta", PONTOS_CONTROLE_PISTA),
    ("Vale do Sol", [(0,0,0), (0,0,140), (50,2,215), (180,2,230), (255,1,165),
                     (265,0,15), (220,0,-80), (105,0,-115), (20,0,-85)]),
    ("Sete Curvas", [(0,0,0), (0,1,120), (-55,5,190), (-30,10,260), (65,13,270),
                     (120,8,160), (200,5,215), (270,3,175), (235,1,65), (130,0,30),
                     (145,2,-70), (65,1,-125), (5,0,-80)]),
)
# Nome, cor, escala visual da carroceria (largura, altura, comprimento) e comportamento.
# Os atributos multiplicam os valores-base da física: velocidade máxima, aceleração,
# aderência nas curvas e velocidade máxima fora do asfalto.
GARAGEM = (
    ("GT Rubi", COR_CARRO_JOGADOR, (1.0, 1.0, 1.0),
     dict(velocidade=1.00, aceleracao=1.00, aderencia=1.00, terra=1.00, descricao="Equilibrado em tudo")),
    ("Rali Cobalto", (.09, .38, .89), (.96, 1.18, .90),
     dict(velocidade=.94, aceleracao=.97, aderencia=1.12, terra=1.35, descricao="Firme nas curvas e na terra")),
    ("Sprint Âmbar", (.98, .57, .08), (1.05, .80, 1.04),
     dict(velocidade=1.06, aceleracao=1.14, aderencia=.90, terra=.85, descricao="Arrancada forte, traseira solta")),
)

# --- Condições de corrida (hora do dia e clima) ---
# Cada condição é só um conjunto de parâmetros: imagem do céu, cor da neblina, direção e
# cor da luz principal (sol ou lua), intensidades de Phong, força da sombra, chuva, pista
# molhada, luzes artificiais, aderência dos pneus, ritmo dos rivais e sons do ambiente
# (vento, pássaros, grilos e trovões; a chuva usa o próprio valor `chuva`). As cores do céu,
# o disco do sol/lua, as nuvens e as estrelas são usadas só por gerar_texturas.py,
# que pinta a imagem panorâmica de cada condição.
CLIMAS = (
    dict(nome="Dia", ceu="ceu_dia.jpg", descricao="Sol forte e pista seca",
         horizonte=(0.78, 0.69, 0.58), zenite=(0.23, 0.39, 0.59), neblina=(0.78, 0.69, 0.58),
         neblina_inicio=80.0, neblina_fim=520.0, direcao_luz=(0.75, 0.62, 0.28), cor_luz=(1.0, 0.98, 0.94),
         ambiente=0.35, difusa=0.59, especular=0.50, sombra=1.0, disco=0.006, halo=0.35,
         nuvens=0.45, cor_nuvens=(0.97, 0.95, 0.92), estrelas=0.0,
         chuva=0.0, molhado=0.0, luzes=0.0, aderencia=1.0, ritmo=1.0,
         sons=dict(vento=.30, passaros=1.0, grilos=0.0), trovoes=False),
    dict(nome="Entardecer", ceu="ceu_entardecer.jpg", descricao="Sol baixo e sombras longas",
         horizonte=(0.98, 0.62, 0.38), zenite=(0.24, 0.23, 0.46), neblina=(0.86, 0.58, 0.44),
         neblina_inicio=60.0, neblina_fim=470.0, direcao_luz=(0.85, 0.20, -0.45), cor_luz=(1.0, 0.72, 0.48),
         ambiente=0.30, difusa=0.78, especular=0.65, sombra=0.9, disco=0.010, halo=0.75,
         nuvens=0.55, cor_nuvens=(1.0, 0.66, 0.52), estrelas=0.0,
         chuva=0.0, molhado=0.0, luzes=0.2, aderencia=1.0, ritmo=1.0,
         sons=dict(vento=.35, passaros=.35, grilos=.55), trovoes=False),
    dict(nome="Chuva", ceu="ceu_chuva.jpg", descricao="Pista molhada, menos aderência",
         horizonte=(0.56, 0.59, 0.62), zenite=(0.30, 0.33, 0.37), neblina=(0.50, 0.53, 0.56),
         neblina_inicio=25.0, neblina_fim=250.0, direcao_luz=(0.35, 0.88, 0.30), cor_luz=(0.86, 0.90, 1.0),
         ambiente=0.44, difusa=0.30, especular=0.25, sombra=0.18, disco=0.0, halo=0.0,
         nuvens=1.0, cor_nuvens=(0.40, 0.43, 0.47), estrelas=0.0,
         chuva=1.0, molhado=1.0, luzes=0.6, aderencia=0.80, ritmo=0.88,
         sons=dict(vento=.55, passaros=0.0, grilos=0.0), trovoes=True),
    dict(nome="Noite", ceu="ceu_noite.jpg", descricao="Faróis e postes iluminam a pista",
         horizonte=(0.07, 0.09, 0.17), zenite=(0.01, 0.015, 0.05), neblina=(0.04, 0.05, 0.10),
         neblina_inicio=35.0, neblina_fim=330.0, direcao_luz=(-0.45, 0.75, 0.48), cor_luz=(0.55, 0.66, 1.0),
         ambiente=0.10, difusa=0.22, especular=0.30, sombra=0.55, disco=0.0035, halo=0.12,
         nuvens=0.25, cor_nuvens=(0.10, 0.12, 0.18), estrelas=1.0,
         chuva=0.0, molhado=0.0, luzes=1.0, aderencia=0.97, ritmo=0.95,
         sons=dict(vento=.18, passaros=0.0, grilos=1.0), trovoes=False),
    dict(nome="Noite chuvosa", ceu="ceu_noite_chuvosa.jpg", descricao="Escuro, molhado e escorregadio",
         horizonte=(0.08, 0.09, 0.12), zenite=(0.02, 0.025, 0.04), neblina=(0.06, 0.07, 0.09),
         neblina_inicio=18.0, neblina_fim=210.0, direcao_luz=(-0.45, 0.75, 0.48), cor_luz=(0.50, 0.58, 0.80),
         ambiente=0.11, difusa=0.12, especular=0.20, sombra=0.1, disco=0.0, halo=0.0,
         nuvens=1.0, cor_nuvens=(0.07, 0.08, 0.10), estrelas=0.0,
         chuva=1.0, molhado=1.0, luzes=1.0, aderencia=0.76, ritmo=0.85,
         sons=dict(vento=.65, passaros=0.0, grilos=0.0), trovoes=True),
)

# --- Materiais (Aula 26: o mesmo que glMaterialfv com GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR
# e GL_SHININESS). ka e kd multiplicam a cor do objeto; ks é a refletância especular
# (branca) e n é o expoente de brilho: n alto = reflexo pequeno e concentrado.
MATERIAIS = {
    'grama':           dict(ka=1.0, kd=1.0, ks=0.02, n=4),
    'asfalto':         dict(ka=1.0, kd=1.0, ks=0.15, n=12),
    'asfalto_molhado': dict(ka=0.72, kd=0.66, ks=0.85, n=64),   # água: mais escuro e bem mais brilhante
    'pintura':         dict(ka=1.0, kd=1.0, ks=0.10, n=10),    # zebras, faixa central e largada
    'pintura_molhada': dict(ka=0.8, kd=0.75, ks=0.60, n=48),
    'cenario':         dict(ka=1.0, kd=1.0, ks=0.05, n=8),     # árvores, placas, boxes, postes
    'lataria':         dict(ka=1.0, kd=1.0, ks=0.55, n=64),    # plástico/metal polido
    'vidro':           dict(ka=1.0, kd=1.0, ks=1.00, n=96),
    'farol':           dict(ka=1.0, kd=1.0, ks=0.30, n=32),
    'borracha':        dict(ka=1.0, kd=1.0, ks=0.08, n=6),     # pneus: fosco
}

# --- Fontes de luz artificiais (Aula 26) ---
# Spots: ângulo de corte e expoente equivalem a GL_SPOT_CUTOFF e GL_SPOT_EXPONENT;
# kc, kl e kq são as atenuações constante, linear e quadrática.
REFLETOR_PORTICO = dict(cor=(1.0, 0.87, 0.59), intensidade=4.5, corte=40.0, expoente=4.0,
                        kc=1.0, kl=0.05, kq=0.03)
FAROL = dict(cor=(1.0, 0.95, 0.82), intensidade=2.6, corte=26.0, expoente=8.0,
             kc=1.0, kl=0.045, kq=0.0075)
POSTE = dict(cor=(1.0, 0.80, 0.52), intensidade=2.4, kc=1.0, kl=0.09, kq=0.032)
ESPACO_POSTES = 22                    # amostras da pista entre um poste e o próximo
ALTURA_POSTE = 7.5
POSTES_ILUMINANDO = 8                 # postes mais próximos do carro enviados ao shader
PASTA_TEXTURAS = "assets/texturas"    # imagens geradas por src/gerar_texturas.py

# --- Rivais ---
NOMES_RIVAIS = ("Lia Moreno", "Téo Prado")
ARQUIVO_RECORDES = "recordes.json"    # salvo na raiz do projeto (ignorado pelo git)
AMOSTRAS_POR_TRECHO_SPLINE = 40       # amostragem densa antes da reparametrização por comprimento
ESPACAMENTO_AMOSTRAS = 2.0            # metros entre amostras finais da pista
LARGURA_PISTA = 12.0
LARGURA_ZEBRA = 1.2
AMOSTRAS_POR_LISTRA_ZEBRA = 3
AMOSTRAS_POR_TRACO_CENTRAL = 3        # traço ligado N amostras, desligado N amostras
LARGURA_FAIXA_CENTRAL = 0.25
ELEVACAO_PINTURA = 0.03               # faixa central/largada ficam um pouco acima do asfalto
RAIO_BUSCA_AMOSTRAS = 40              # busca local da amostra mais próxima do carro

# --- Terreno ---
MARGEM_TERRENO = 260.0                # quanto o terreno se estende além da pista
PASSO_GRADE_TERRENO = 5.0
DISTANCIA_PLANA_TERRENO = 14.0        # até essa distância do centro, o chão acompanha a pista
DISTANCIA_TRANSICAO_TERRENO = 90.0    # a partir daqui o chão segue o relevo natural
AFUNDAMENTO_TERRENO = 0.4             # chão fica abaixo do asfalto para não atravessá-lo

# --- Cenário ---
QUANTIDADE_ARVORES = 320
DISTANCIA_MINIMA_ARVORE = 18.0
SEMENTE_CENARIO = 42

# --- Física do carro (m/s) ---
VELOCIDADE_MAXIMA = 62.0              # ~223 km/h
ACELERACAO = VELOCIDADE_MAXIMA / 6.0
FRENAGEM = VELOCIDADE_MAXIMA / 1.5
ATRITO = VELOCIDADE_MAXIMA / 10.0
VELOCIDADE_MAXIMA_RE = 12.0
VELOCIDADE_MAXIMA_FORA_PISTA = 24.0
ATRITO_FORA_PISTA = VELOCIDADE_MAXIMA / 3.0

ESTERCO_MAXIMO_RODA = 0.45            # rad, apenas visual (rodas dianteiras)
SUAVIZACAO_ARFAGEM = 8.0
LIMITE_LATERAL = 45.0                 # "parede invisível": distância máxima do centro da pista

# --- Dimensões do carro (metros) ---
LARGURA_CARRO = 1.8
COMPRIMENTO_CARRO = 4.2
RAIO_RODA = 0.35

# --- Tráfego (rivais) ---
DESLOCAMENTO_FAIXA = 3.0              # metros do centro até o meio de cada faixa
VELOCIDADE_TRAFEGO_DIREITA = 16.0     # carros da mesma faixa têm a mesma velocidade:
VELOCIDADE_TRAFEGO_ESQUERDA = 22.0    # assim nunca se sobrepõem
DISTANCIA_DESENHO_TRAFEGO = 480.0

# --- Colisão com tráfego ---
FATOR_PENALIDADE_COLISAO = 0.4
DURACAO_FLASH_COLISAO = 0.35
DISTANCIA_REARME_COLISAO = 12.0

# --- HUD ---
# Fontes procuradas em ordem (macOS, Linux e Windows). Nomes sem caminho são buscados
# pelo Pillow nas pastas de fontes do sistema. A primeira encontrada é usada.
FONTES_HUD_NEGRITO = (
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf",
)
FONTES_HUD_REGULAR = (
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "DejaVuSans.ttf", "Arial.ttf", "arial.ttf",
)
VOLTAS_CORRIDA = 3                    # quantidade de voltas inicial
OPCOES_VOLTAS = (1, 2, 3, 5, 8)       # escolhas do seletor "Voltas" no menu
DURACAO_AVISO = 1.6                   # segundos que um aviso rápido (ex.: "Som desligado") fica na tela
FATOR_KMH = 3.6

# --- Teclas ---
TECLAS_ACELERAR = (glfw.KEY_W, glfw.KEY_UP)
TECLAS_FRENAR = (glfw.KEY_S, glfw.KEY_DOWN)
TECLAS_VIRAR_ESQUERDA = (glfw.KEY_A, glfw.KEY_LEFT)
TECLAS_VIRAR_DIREITA = (glfw.KEY_D, glfw.KEY_RIGHT)
TECLA_CAMERA = glfw.KEY_C
TECLA_REINICIAR = glfw.KEY_R
