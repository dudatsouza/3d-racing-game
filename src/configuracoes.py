"""Constantes de configuração do jogo 3D: janela, cores, câmera, iluminação,
física, traçado da pista, tráfego e teclas.

Unidades de mundo: metros. Eixo Y aponta para cima; o carro olha para +Z
no seu próprio sistema de coordenadas local.
"""

import glfw

# --- Janela ---
LARGURA_TELA = 1100
ALTURA_TELA = 700
TITULO_JANELA = "Trabalho Final - CG - Corrida 3D (OpenGL)"

# --- Cores (RGB em 0..1) ---
COR_CEU = (0.55, 0.70, 0.90)          # também é a cor da neblina
COR_GRAMA_1 = (0.20, 0.52, 0.22)
COR_GRAMA_2 = (0.28, 0.60, 0.25)
COR_ASFALTO_1 = (0.30, 0.30, 0.33)
COR_ASFALTO_2 = (0.27, 0.27, 0.30)
COR_ZEBRA_1 = (0.85, 0.15, 0.15)
COR_ZEBRA_2 = (0.95, 0.95, 0.95)
COR_FAIXA_CENTRAL = (0.95, 0.95, 0.90)
COR_LARGADA_1 = (0.05, 0.05, 0.05)
COR_LARGADA_2 = (0.95, 0.95, 0.95)

COR_CARRO_JOGADOR = (0.80, 0.10, 0.10)
CORES_CARROS_TRAFEGO = [(0.15, 0.35, 0.85), (0.95, 0.75, 0.10), (0.15, 0.65, 0.35),
                        (0.85, 0.85, 0.85), (0.55, 0.20, 0.70)]
COR_VIDRO = (0.10, 0.12, 0.18)
COR_LANTERNA = (1.00, 0.35, 0.10)
COR_FAROL = (1.00, 0.95, 0.70)
COR_PNEU = (0.08, 0.08, 0.08)
COR_PNEU_FAIXA = (0.30, 0.30, 0.30)
COR_CALOTA = (0.70, 0.70, 0.75)

COR_TRONCO = (0.40, 0.26, 0.13)
COR_COPA_1 = (0.10, 0.40, 0.15)
COR_COPA_2 = (0.15, 0.48, 0.18)
COR_PORTICO = (0.85, 0.85, 0.85)
COR_FAIXA_PORTICO = (0.80, 0.10, 0.10)

COR_HUD_TEXTO = (255, 255, 255)
COR_HUD_SOMBRA = (0, 0, 0)
COR_HUD_AVISO = (255, 60, 60)

# --- Câmera / projeção perspectiva ---
CAMPO_DE_VISAO_GRAUS = 60.0
PLANO_PERTO = 0.3
PLANO_LONGE = 1500.0
DISTANCIA_CAMERA_ATRAS = 8.0          # câmera de perseguição: metros atrás do carro
ALTURA_CAMERA_PERSEGUICAO = 3.2
SUAVIZACAO_CAMERA = 6.0               # quanto maior, mais rápido a câmera alcança o carro
ALTURA_CAMERA_AEREA = 70.0
DISTANCIA_CAMERA_AEREA = 35.0

# --- Iluminação (Phong) e neblina ---
DIRECAO_LUZ = (0.4, 1.0, 0.3)         # direção *para* o sol
INTENSIDADE_AMBIENTE = 0.35
INTENSIDADE_DIFUSA = 0.70
INTENSIDADE_ESPECULAR = 0.50
NEBLINA_INICIO = 80.0
NEBLINA_FIM = 520.0

# --- Pista ---
# Pontos de controle (x, y=altura, z) de uma curva Catmull-Rom FECHADA:
# o último ponto se liga de volta ao primeiro, formando um circuito.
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
AMOSTRAS_POR_TRECHO_SPLINE = 40       # amostragem densa antes da reparametrização por comprimento
ESPACAMENTO_AMOSTRAS = 2.0            # metros entre amostras finais da pista
LARGURA_PISTA = 12.0
LARGURA_ZEBRA = 1.2
AMOSTRAS_POR_LISTRA_ASFALTO = 4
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

VELOCIDADE_GIRO = 1.5                 # rad/s de giro do carro em baixa velocidade
REDUCAO_GIRO_ALTA_VELOCIDADE = 0.55   # fração do giro perdida na velocidade máxima
VELOCIDADE_GIRO_PLENO = 6.0           # abaixo dessa velocidade o giro cresce gradualmente
TAXA_ESTERCO = 5.0                    # quão rápido o volante vai de 0 a 1
ESTERCO_MAXIMO_RODA = 0.45            # rad, apenas visual (rodas dianteiras)
SUAVIZACAO_ARFAGEM = 8.0
LIMITE_LATERAL = 45.0                 # "parede invisível": distância máxima do centro da pista

# --- Dimensões do carro (metros) ---
LARGURA_CARRO = 1.8
COMPRIMENTO_CARRO = 4.2
RAIO_RODA = 0.35

# --- Tráfego: (fração da volta 0..1, faixa -1=esquerda / +1=direita) ---
POSICOES_TRAFEGO = [
    (0.05, 1), (0.10, -1), (0.17, 1), (0.25, -1), (0.31, 1), (0.38, -1),
    (0.46, 1), (0.53, -1), (0.61, 1), (0.69, -1), (0.77, 1), (0.86, -1),
]
DESLOCAMENTO_FAIXA = 3.0              # metros do centro até o meio de cada faixa
VELOCIDADE_TRAFEGO_DIREITA = 16.0     # carros da mesma faixa têm a mesma velocidade:
VELOCIDADE_TRAFEGO_ESQUERDA = 22.0    # assim nunca se sobrepõem
DISTANCIA_DESENHO_TRAFEGO = 480.0

# --- Colisão com tráfego ---
FATOR_PENALIDADE_COLISAO = 0.4
DURACAO_FLASH_COLISAO = 0.35
DISTANCIA_REARME_COLISAO = 12.0

# --- HUD ---
TAMANHO_FONTE_HUD = 30
CAMINHO_FONTE_HUD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FATOR_KMH = 3.6

# --- Teclas ---
TECLAS_ACELERAR = (glfw.KEY_W, glfw.KEY_UP)
TECLAS_FRENAR = (glfw.KEY_S, glfw.KEY_DOWN)
TECLAS_VIRAR_ESQUERDA = (glfw.KEY_A, glfw.KEY_LEFT)
TECLAS_VIRAR_DIREITA = (glfw.KEY_D, glfw.KEY_RIGHT)
TECLA_CAMERA = glfw.KEY_C
TECLA_REINICIAR = glfw.KEY_R
