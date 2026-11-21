"""HUD (painel 2D sobre a cena 3D): o texto é desenhado com Pillow numa imagem RGBA
transparente do tamanho da tela, enviada como textura e aplicada num retângulo
que cobre a tela inteira (já em coordenadas normalizadas, sem matriz).
A imagem só é refeita quando o conteúdo do painel muda.

O layout é escrito em pontos lógicos (o tamanho da janela) e multiplicado pela escala
do framebuffer. Assim o HUD tem o mesmo tamanho em telas comuns e em telas Retina/HiDPI.
"""

import ctypes

import numpy as np
from OpenGL.GL import (GL_ARRAY_BUFFER, GL_BLEND, GL_CLAMP_TO_EDGE, GL_DEPTH_TEST, GL_FALSE, GL_FLOAT,
                       GL_LINEAR, GL_ONE_MINUS_SRC_ALPHA, GL_RGBA, GL_SRC_ALPHA, GL_STATIC_DRAW,
                       GL_TEXTURE0, GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_TEXTURE_MIN_FILTER,
                       GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_TRIANGLE_FAN, GL_UNSIGNED_BYTE,
                       glActiveTexture, glBindBuffer, glBindTexture, glBindVertexArray, glBlendFunc,
                       glBufferData, glDisable, glDrawArrays, glEnable, glEnableVertexAttribArray,
                       glGenBuffers, glGenTextures, glGenVertexArrays, glTexImage2D, glTexParameteri,
                       glTexSubImage2D, glUseProgram, glVertexAttribPointer)
from PIL import Image, ImageDraw, ImageFont

from .. import configuracoes as cfg
from .shaders import FRAGMENT_SHADER_HUD, VERTEX_SHADER_HUD, Programa

# --- Paleta (RGB) ---
BRANCO = (255, 255, 255)
SUAVE = (176, 192, 198)
APAGADO = (120, 136, 142)
DESTAQUE = (243, 191, 104)
VERDE = (125, 233, 172)
VERMELHO = (255, 120, 100)
FUNDO = (13, 23, 30)
FUNDO_BOTAO = (36, 54, 62)
FUNDO_FOCO = (58, 82, 92)
BORDA = (77, 96, 103)
ALTITUDE_BAIXA = np.array((96, 196, 232))
ALTITUDE_ALTA = np.array((243, 176, 92))

# --- Menus ---
# Ações de cada tela, na ordem em que aparecem. A tela de replay só tem o botão de voltar.
OPCOES = {
    'menu': ('pista', 'clima', 'voltas', 'carro', 'iniciar', 'controles', 'sair'),
    'pausa': ('retomar', 'reiniciar', 'controles', 'menu'),
    'resultado': ('iniciar', 'replay', 'menu'),
    'controles': ('voltar',),
    'replay': ('replay',),
}
FOCO_INICIAL = {'menu': 4}          # o foco começa em "Iniciar corrida"
SELETORES = ('pista', 'clima', 'voltas', 'carro')   # opções alteradas com ← / →
PRINCIPAIS = ('iniciar', 'retomar')

CONTROLES = (
    ('W  /  ↑', 'Acelerar'),
    ('S  /  ↓', 'Frear e dar ré'),
    ('A D  /  ← →', 'Esterçar'),
    ('Esc  ou  P', 'Pausar e continuar'),
    ('R', 'Reiniciar a corrida'),
    ('C', 'Trocar a câmera'),
    ('F', 'Ligar ou desligar os faróis'),
    ('L', 'Ligar ou desligar o refletor'),
    ('M', 'Ligar ou desligar o som'),
    ('F1', 'Abrir esta tela'),
)
DICAS = {
    'menu': '↑ ↓  escolher     ← →  trocar     Enter  confirmar',
    'pausa': 'Esc  continuar     R  reiniciar',
    'resultado': 'Enter  correr de novo     P  replay     Esc  menu',
    'controles': 'Esc  ou  Enter  para voltar',
}
TITULOS_PODIO = ('Vitória!', 'Segundo lugar', 'Terceiro lugar')

# Medidas do painel de menu, em pontos lógicos
PAINEL_LARGURA = 372
PAINEL_MARGEM = 24
BOTAO_ALTURA = 42
BOTAO_ESPACO = 8
CABECALHO = 128                      # sobrescrito + título + subtítulo
LINHA_CORPO = 24
SECAO = 20                           # rótulo pequeno acima de uma lista

# Ficha da pista (à direita no menu)
FICHA_LARGURA = 272
FICHA_ALTURA = 456
MAPA_LARGURA, MAPA_ALTURA = 240, 176


def carregar_fonte(candidatas, tamanho):
    for caminho in candidatas:
        try:
            return ImageFont.truetype(caminho, tamanho)
        except OSError:
            continue
    return ImageFont.load_default(size=tamanho)


def formatar_tempo(segundos):
    if segundos is None:
        return '--:--.-'
    minutos, decimos = divmod(round(segundos * 10), 600)
    return f"{minutos:02d}:{decimos / 10:04.1f}"


def linhas_de_voltas(voltas):
    """Até 4 voltas, uma por linha; acima disso, os tempos ficam em duas colunas."""
    return voltas if voltas <= 4 else (voltas + 1) // 2


def altura_corpo(estado, voltas=cfg.VOLTAS_CORRIDA):
    if estado == 'controles':
        return len(CONTROLES) * LINHA_CORPO + 6
    if estado == 'resultado':
        return SECAO + 3 * LINHA_CORPO + SECAO + linhas_de_voltas(voltas) * LINHA_CORPO + 14
    if estado == 'pausa':
        return 3 * LINHA_CORPO + 6
    return 0


def nota(valor):
    """Converte um multiplicador de atributo (≈0,85 a 1,35) numa barra de 0 a 1."""
    return float(np.clip((valor - .72) / .5, .12, 1.0))


class Hud:
    def __init__(self, largura, altura, centros, escala=1.0):
        self.largura, self.altura = largura, altura
        self.e = escala
        # Tamanho lógico da tela (pontos), usado em todo o layout
        self.W, self.H = largura / escala, altura / escala
        self.programa = Programa(VERTEX_SHADER_HUD, FRAGMENT_SHADER_HUD)
        fonte = lambda negrito, tamanho: carregar_fonte(
            cfg.FONTES_HUD_NEGRITO if negrito else cfg.FONTES_HUD_REGULAR, round(tamanho * escala))
        self.f_rotulo = fonte(True, 11)
        self.f_pequeno = fonte(False, 12)
        self.f_texto = fonte(False, 15)
        self.f_botao = fonte(True, 15)
        self.f_valor = fonte(True, 22)
        self.f_nome = fonte(True, 26)
        self.f_grande = fonte(True, 34)
        self.f_titulo = fonte(True, 36)
        self.f_contagem = fonte(True, 120)
        self.conteudo_anterior = None
        self.voltas = cfg.VOLTAS_CORRIDA
        self.definir_mapa(centros)

        # Retângulo de tela cheia: (x, y) em NDC + (u, v). v=0 no topo porque a imagem do
        # Pillow começa pela linha de cima.
        quad = np.array([
            -1, -1, 0, 1,
            1, -1, 1, 1,
            1, 1, 1, 0,
            -1, 1, 0, 0,
        ], dtype=np.float32)
        self.vao = glGenVertexArrays(1)
        vbo = glGenBuffers(1)
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, vbo)
        glBufferData(GL_ARRAY_BUFFER, quad.nbytes, quad, GL_STATIC_DRAW)
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(0))
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, ctypes.c_void_p(8))
        glEnableVertexAttribArray(1)
        glBindVertexArray(0)

        self.textura = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, self.textura)
        for parametro, valor in ((GL_TEXTURE_MIN_FILTER, GL_LINEAR), (GL_TEXTURE_MAG_FILTER, GL_LINEAR),
                                 (GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE), (GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)):
            glTexParameteri(GL_TEXTURE_2D, parametro, valor)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, largura, altura, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)

    # --- Conversão de pontos lógicos para pixels ---

    def _p(self, *valores):
        return tuple(v * self.e for v in valores)

    @staticmethod
    def _encaixar(plano, largura, altura):
        """Escala o traçado (x, z) para caber numa caixa, mantendo a proporção e centralizado.
        Devolve coordenadas relativas ao canto inferior esquerdo da caixa (z para cima)."""
        minimo = plano.min(axis=0)
        tamanho = plano.max(axis=0) - minimo
        fator = min(largura / tamanho[0], altura / tamanho[1])
        pontos = (plano - minimo) * fator
        sobra = (np.array([largura, altura]) - pontos.max(axis=0)) / 2
        return pontos + sobra

    def definir_mapa(self, centros):
        plano = centros[:, (0, 2)]
        # Minimapa da corrida (canto inferior direito)
        x0, y0 = self.W - 150, self.H - 32
        self.mapa = [self._p(x0 + x, y0 - z) for x, z in self._encaixar(plano, 118, 118)]

        # Mapa grande da ficha da pista: cada trecho colorido pela altitude
        fx, fy = self._ficha()[:2]
        mx, my = fx + (FICHA_LARGURA - MAPA_LARGURA) / 2, fy + 78 + MAPA_ALTURA
        pontos = self._encaixar(plano, MAPA_LARGURA - 28, MAPA_ALTURA - 28) + 14
        self.mapa_grande = [self._p(mx + x, my - z) for x, z in pontos]
        alturas = centros[:, 1]
        relativa = (alturas - alturas.min()) / max(float(np.ptp(alturas)), 1e-6)
        cores = ALTITUDE_BAIXA + (ALTITUDE_ALTA - ALTITUDE_BAIXA) * relativa[:, None]
        self.cores_mapa = [tuple(int(v) for v in cor) + (255,) for cor in cores]
        # Seta de sentido: alguns metros depois da largada, apontando para a frente
        passo = max(1, len(centros) // 40)
        a, b = np.array(self.mapa_grande[passo]), np.array(self.mapa_grande[2 * passo])
        direcao = (b - a) / max(np.linalg.norm(b - a), 1e-6)
        normal = np.array([-direcao[1], direcao[0]])
        ponta = b + direcao * 8 * self.e
        self.seta = [tuple(ponta), tuple(b - direcao * 5 * self.e + normal * 7 * self.e),
                     tuple(b - direcao * 5 * self.e - normal * 7 * self.e)]
        largada, depois = np.array(self.mapa_grande[0]), np.array(self.mapa_grande[2])
        tangente = (depois - largada) / max(np.linalg.norm(depois - largada), 1e-6)
        perpendicular = np.array([-tangente[1], tangente[0]]) * 8 * self.e
        self.linha_largada = [tuple(largada - perpendicular), tuple(largada + perpendicular)]

    # --- Layout dos menus (compartilhado entre o desenho e o clique) ---

    def _painel_menu(self, estado):
        opcoes = OPCOES[estado]
        altura = (CABECALHO + altura_corpo(estado, self.voltas) + 14
                  + len(opcoes) * (BOTAO_ALTURA + BOTAO_ESPACO) - BOTAO_ESPACO + 50)
        x0 = max(28, self.W * .065)
        y0 = (self.H - altura) / 2
        return x0, y0, x0 + PAINEL_LARGURA, y0 + altura

    def _ficha(self):
        x1 = self.W - 28
        y0 = (self.H - FICHA_ALTURA) / 2
        return x1 - FICHA_LARGURA, y0, x1, y0 + FICHA_ALTURA

    def botoes(self, estado):
        """Lista de (ação, retângulo em pixels do framebuffer) dos botões da tela."""
        W, H = self.W, self.H
        if estado == 'corrida':
            return [('pausar', self._p(W - 196, 100, W - 16, 132))]
        if estado == 'replay':
            return [('replay', self._p(W / 2 - 140, H - 70, W / 2 + 140, H - 26))]
        if estado not in OPCOES:
            return []
        x0, y0, _, _ = self._painel_menu(estado)
        x = x0 + PAINEL_MARGEM
        y = y0 + CABECALHO + altura_corpo(estado, self.voltas) + 14
        passo = BOTAO_ALTURA + BOTAO_ESPACO
        return [(acao, self._p(x, y + passo * i, x + PAINEL_LARGURA - 2 * PAINEL_MARGEM,
                               y + passo * i + BOTAO_ALTURA))
                for i, acao in enumerate(OPCOES[estado])]

    # --- Primitivas de desenho (em pontos lógicos) ---

    def _texto(self, d, posicao, texto, fonte, cor=BRANCO, ancora='la', sombra=False, alfa=255):
        x, y = self._p(*posicao)
        if sombra:
            d.text((x + 2 * self.e, y + 2 * self.e), texto, font=fonte, fill=(0, 0, 0, 170), anchor=ancora)
        d.text((x, y), texto, font=fonte, fill=(*cor, alfa), anchor=ancora)

    def _caixa(self, d, caixa, cor=FUNDO, alfa=215, raio=12, borda=None, largura_borda=1):
        d.rounded_rectangle(self._p(*caixa), radius=raio * self.e, fill=(*cor, alfa),
                            outline=None if borda is None else (*borda, 235),
                            width=max(1, round(largura_borda * self.e)))

    def _circulo(self, d, centro, raio, cor, alfa=255, borda=None):
        x, y = self._p(*centro)
        r = raio * self.e
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*cor, alfa),
                  outline=None if borda is None else (*borda, 255), width=max(1, round(self.e)))

    def _largura(self, texto, fonte):
        return fonte.getlength(texto) / self.e

    def _tecla(self, d, x, y, rotulo):
        """Desenha uma 'tecla' (keycap) e devolve a posição x logo depois dela."""
        largura = max(22, self._largura(rotulo, self.f_rotulo) + 12)
        self._caixa(d, (x, y - 11, x + largura, y + 11), (232, 236, 238), 235, raio=5)
        self._texto(d, (x + largura / 2, y), rotulo, self.f_rotulo, (20, 30, 35), 'mm')
        return x + largura + 7

    def _barra(self, d, x0, y, x1, fracao, cor=DESTAQUE, altura=6):
        d.rounded_rectangle(self._p(x0, y, x1, y + altura), radius=altura / 2 * self.e, fill=(67, 84, 92, 255))
        fim = x0 + (x1 - x0) * fracao
        if fim - x0 > 2:
            d.rounded_rectangle(self._p(x0, y, fim, y + altura), radius=altura / 2 * self.e, fill=(*cor, 255))

    def _etiqueta(self, d, x, y, texto, cor=DESTAQUE, cor_texto=(20, 30, 35), ancora_direita=False):
        """Pílula pequena com texto; devolve a largura ocupada."""
        largura = self._largura(texto, self.f_rotulo) + 16
        if ancora_direita:
            x -= largura
        self._caixa(d, (x, y - 10, x + largura, y + 10), cor, 245, raio=10)
        self._texto(d, (x + largura / 2, y), texto, self.f_rotulo, cor_texto, 'mm')
        return largura

    # --- Telas ---

    def _painel_corrida(self, d, c):
        W, H = self.W, self.H
        pilotos, voltas = c['pilotos'], c['voltas']

        # Posição, volta e tempos
        inferior = 140 if c['delta'] is not None else 118
        self._caixa(d, (16, 16, 262, inferior))
        self._texto(d, (32, 28), 'POSIÇÃO', self.f_rotulo, DESTAQUE)
        self._texto(d, (140, 28), 'VOLTA', self.f_rotulo, DESTAQUE)
        self._texto(d, (32, 42), f"{c['posicao']}º / {pilotos}", self.f_valor)
        self._texto(d, (140, 42), f"{c['volta']} / {voltas}", self.f_valor)
        self._texto(d, (32, 76), 'TEMPO DA VOLTA', self.f_rotulo, SUAVE)
        self._texto(d, (140, 76), 'MELHOR VOLTA', self.f_rotulo, SUAVE)
        self._texto(d, (32, 90), formatar_tempo(c['tempo_volta']), self.f_botao)
        self._texto(d, (140, 90), formatar_tempo(c['melhor']), self.f_botao)
        if c['delta'] is not None:
            delta = c['delta']
            texto = f'Setor  {delta:+.2f} s  '.replace('.', ',') + ('mais rápido' if delta <= 0 else 'mais lento')
            self._texto(d, (32, 116), texto, self.f_rotulo, VERDE if delta <= 0 else VERMELHO)

        # Velocímetro (a barra vai até a velocidade máxima do carro escolhido)
        self._caixa(d, (W - 196, 16, W - 16, 92))
        self._texto(d, (W - 180, 26), 'MARCHA', self.f_rotulo, SUAVE)
        self._texto(d, (W - 180, 40), c['marcha'], self.f_valor, DESTAQUE)
        self._texto(d, (W - 66, 52), str(c['velocidade']), self.f_grande, BRANCO, 'rs')
        self._texto(d, (W - 32, 52), 'km/h', self.f_rotulo, SUAVE, 'rs')
        self._barra(d, W - 178, 70, W - 34, min(c['velocidade'] / c['velocidade_maxima'], 1))

        # Minimapa com o jogador e os rivais (cada um na cor do próprio carro)
        self._caixa(d, (W - 166, H - 166, W - 16, H - 16))
        d.line([*self.mapa, self.mapa[0]], fill=(179, 209, 216, 255), width=max(2, round(3 * self.e)),
               joint='curve')
        largada = self.mapa[0]
        d.rectangle((largada[0] - 4 * self.e, largada[1] - 1.5 * self.e,
                     largada[0] + 4 * self.e, largada[1] + 1.5 * self.e), fill=(255, 255, 255, 255))
        for indice, cor in c['rivais']:
            x, y = self.mapa[indice]
            self._circulo(d, (x / self.e, y / self.e), 3.8, cor, borda=(20, 30, 35))
        x, y = self.mapa[c['indice']]
        self._circulo(d, (x / self.e, y / self.e), 5.5, DESTAQUE, borda=(20, 30, 35))

        # Atalhos com o estado atual de cada opção
        itens = (('C', f"Câmera: {c['camera']}"), ('F', f"Faróis: {'ligados' if c['farois'] else 'desligados'}"),
                 ('L', f"Refletor: {'ligado' if c['refletor'] else 'desligado'}"),
                 ('M', f"Som: {'ligado' if c['som'] else 'desligado'}"), ('Esc', 'Pausa'))
        largura = sum(max(22, self._largura(t, self.f_rotulo) + 12) + 7 + self._largura(r, self.f_rotulo) + 18
                      for t, r in itens)
        self._caixa(d, (16, H - 46, 16 + largura + 14, H - 16), alfa=185, raio=10)
        x = 28
        for tecla, rotulo in itens:
            x = self._tecla(d, x, H - 31, tecla)
            self._texto(d, (x, H - 31), rotulo, self.f_rotulo, BRANCO, 'lm')
            x += self._largura(rotulo, self.f_rotulo) + 18

    def _semaforo(self, d, contagem):
        """Luzes de largada: uma vermelha por segundo da contagem; todas verdes no "VAI!"."""
        W, H = self.W, self.H
        y = H * .36 - 100
        self._caixa(d, (W / 2 - 74, y - 22, W / 2 + 74, y + 22), (10, 14, 18), 235, raio=22)
        acesas = 3 if contagem == 'VAI!' else 4 - int(contagem)
        for i in range(3):
            cx = W / 2 + (i - 1) * 44
            if contagem == 'VAI!':
                cor = (90, 235, 140)
            else:
                cor = (255, 62, 48) if i < acesas else (60, 24, 24)
            self._circulo(d, (cx, y), 15, cor)

    def _ficha_pista(self, d, c):
        x0, y0, x1, y1 = self._ficha()
        self._caixa(d, (x0, y0, x1, y1), (12, 23, 30), 238, raio=18, borda=BORDA, largura_borda=1.5)
        x = x0 + 18
        self._texto(d, (x, y0 + 22), f"PISTA {c['numero_pista']} DE {c['pistas']}", self.f_rotulo, DESTAQUE)
        self._texto(d, (x, y0 + 38), c['pista'], self.f_nome)

        # Mapa de cima, com cor por altitude, linha de largada e seta do sentido
        mx = x0 + (FICHA_LARGURA - MAPA_LARGURA) / 2
        self._caixa(d, (mx, y0 + 78, mx + MAPA_LARGURA, y0 + 78 + MAPA_ALTURA), (6, 13, 18), 255, raio=12)
        espessura = max(2, round(4 * self.e))
        pontos = self.mapa_grande
        for i in range(len(pontos)):
            d.line([pontos[i], pontos[(i + 1) % len(pontos)]], fill=self.cores_mapa[i], width=espessura)
        d.line(self.linha_largada, fill=(255, 255, 255, 255), width=max(2, round(3 * self.e)))
        d.polygon(self.seta, fill=(255, 255, 255, 255))

        # Legenda da altitude
        ly = y0 + 78 + MAPA_ALTURA + 12
        self._texto(d, (x, ly), 'baixo', self.f_pequeno, SUAVE, 'lm')
        gx0, gx1 = x + 40, x + 120
        for k in range(24):
            t = k / 23
            cor = tuple(int(v) for v in ALTITUDE_BAIXA + (ALTITUDE_ALTA - ALTITUDE_BAIXA) * t)
            a = gx0 + (gx1 - gx0) * k / 24
            d.rectangle(self._p(a, ly - 3, a + (gx1 - gx0) / 24 + .5, ly + 3), fill=(*cor, 255))
        self._texto(d, (gx1 + 6, ly), 'alto', self.f_pequeno, SUAVE, 'lm')
        self._texto(d, (x1 - 18, ly), 'altitude', self.f_pequeno, APAGADO, 'rm')

        # Números da pista
        sy = ly + 22
        colunas = (('EXTENSÃO', f"{c['km']:.1f} km".replace('.', ',')), ('DESNÍVEL', f"{c['desnivel']} m"),
                   ('VOLTAS', str(c['voltas'])))
        for i, (rotulo, valor) in enumerate(colunas):
            cx = x + i * 84
            self._texto(d, (cx, sy), rotulo, self.f_rotulo, SUAVE)
            self._texto(d, (cx, sy + 14), valor, self.f_valor)

        # Condição escolhida e recorde nela
        ry = sy + 54
        self._texto(d, (x, ry), 'CONDIÇÃO', self.f_rotulo, SUAVE)
        self._texto(d, (x, ry + 14), c['clima'], self.f_botao, BRANCO)
        self._texto(d, (x, ry + 33), c['descricao_clima'], self.f_pequeno, SUAVE)
        ry += 58
        self._texto(d, (x, ry), 'SEU RECORDE NESTA CONDIÇÃO', self.f_rotulo, SUAVE)
        if c['recorde_volta'] is None:
            self._texto(d, (x, ry + 15), 'Nenhum ainda. Que tal o primeiro?', self.f_pequeno, APAGADO)
        else:
            prova = (f"Prova de {c['voltas']}  {formatar_tempo(c['recorde_prova'])}"
                     if c['recorde_prova'] is not None else f"Prova de {c['voltas']}  sem tempo")
            texto = f"Volta  {formatar_tempo(c['recorde_volta'])}     {prova}"
            self._texto(d, (x, ry + 15), texto, self.f_pequeno, DESTAQUE)

    def _ficha_carro(self, d, c):
        esquerda = self._painel_menu('menu')[2]
        direita = self._ficha()[0]
        meio = (esquerda + direita) / 2
        x0, x1 = meio - 160, meio + 160
        y0, y1 = self.H - 132, self.H - 22
        self._caixa(d, (x0, y0, x1, y1), (12, 23, 30), 228, raio=16, borda=BORDA)
        self._circulo(d, (x0 + 24, y0 + 22), 6, c['cor_carro'], borda=BRANCO)
        self._texto(d, (x0 + 38, y0 + 22), c['carro'], self.f_botao, BRANCO, 'lm')
        self._texto(d, (x1 - 16, y0 + 22), c['descricao_carro'], self.f_pequeno, SUAVE, 'rm')
        nomes = ('Velocidade', 'Aceleração', 'Aderência', 'Na terra')
        for i, (nome, valor) in enumerate(zip(nomes, c['atributos'])):
            linha = y0 + 46 + (i // 2) * 30
            coluna = x0 + 16 + (i % 2) * 148
            self._texto(d, (coluna, linha), nome.upper(), self.f_rotulo, SUAVE)
            self._barra(d, coluna, linha + 15, coluna + 128, nota(valor))

    def _menu(self, d, c):
        estado = c['estado']
        x0, y0, x1, y1 = self._painel_menu(estado)
        self._caixa(d, (x0, y0, x1, y1), (12, 23, 30), 242, raio=18, borda=BORDA, largura_borda=1.5)
        x = x0 + PAINEL_MARGEM
        largura_util = PAINEL_LARGURA - 2 * PAINEL_MARGEM

        titulos = {'menu': 'Grid de largada', 'controles': 'Controles', 'pausa': 'Corrida pausada',
                   'resultado': TITULOS_PODIO[min(c['posicao'], 3) - 1]}
        subtitulos = {
            'menu': f"{c['pilotos']} pilotos  ·  escolha e acelere",
            'pausa': f"Volta {c['volta']}/{c['voltas']}  ·  {c['posicao']}º lugar  ·  {formatar_tempo(c['tempo_total'])}",
            'controles': 'Teclado e mouse',
            'resultado': f"{c['pista']}  ·  {c['clima']}  ·  Total {formatar_tempo(c['tempo_total'])}",
        }
        self._texto(d, (x, y0 + 26), 'CORRIDA 3D', self.f_rotulo, DESTAQUE)
        self._texto(d, (x, y0 + 46), titulos[estado], self.f_titulo)
        self._texto(d, (x, y0 + 98), subtitulos[estado], self.f_texto, SUAVE)
        if estado == 'resultado' and c['novo_recorde']:
            texto = 'NOVO RECORDE' if len(c['novo_recorde']) == 2 else f"RECORDE DE {c['novo_recorde'][0].upper()}"
            self._etiqueta(d, x1 - PAINEL_MARGEM, y0 + 28, texto, ancora_direita=True)

        y = y0 + CABECALHO
        if estado == 'controles':
            for i, (tecla, acao) in enumerate(CONTROLES):
                linha = y + i * LINHA_CORPO
                if i % 2 == 0:
                    self._caixa(d, (x - 6, linha - 2, x + largura_util + 6, linha + LINHA_CORPO - 2),
                                (30, 45, 52), 160, raio=5)
                self._texto(d, (x + 4, linha + LINHA_CORPO / 2 - 1), tecla, self.f_botao, DESTAQUE, 'lm')
                self._texto(d, (x + 122, linha + LINHA_CORPO / 2 - 1), acao, self.f_texto, BRANCO, 'lm')
        elif estado == 'pausa':
            linhas = (('Pista', c['pista']), ('Condição', c['clima']), ('Carro', c['carro']))
            for i, (rotulo, valor) in enumerate(linhas):
                meio = y + i * LINHA_CORPO + LINHA_CORPO / 2 - 1
                self._texto(d, (x + 4, meio), rotulo, self.f_texto, SUAVE, 'lm')
                self._texto(d, (x + largura_util - 4, meio), valor, self.f_botao, BRANCO, 'rm')
        elif estado == 'resultado':
            self._texto(d, (x, y), 'CLASSIFICAÇÃO', self.f_rotulo, SUAVE)
            for i, (nome, cor, tempo, jogador) in enumerate(c['classificacao']):
                meio = y + SECAO + i * LINHA_CORPO + LINHA_CORPO / 2 - 1
                if jogador:
                    self._caixa(d, (x - 6, meio - 11, x + largura_util + 6, meio + 11), (40, 58, 66), 220, raio=6)
                self._texto(d, (x + 4, meio), f'{i + 1}º', self.f_botao, DESTAQUE if jogador else SUAVE, 'lm')
                self._circulo(d, (x + 38, meio), 5, cor, borda=BRANCO if jogador else None)
                self._texto(d, (x + 52, meio), nome, self.f_botao if jogador else self.f_texto, BRANCO, 'lm')
                self._texto(d, (x + largura_util - 4, meio), tempo, self.f_botao,
                            BRANCO if jogador else SUAVE, 'rm')
            y += SECAO + 3 * LINHA_CORPO + 14
            self._texto(d, (x, y), 'SUAS VOLTAS', self.f_rotulo, SUAVE)
            tempos = c['tempos']
            melhor = min(tempos) if tempos else None
            linhas = linhas_de_voltas(c['voltas'])
            colunas = 1 if c['voltas'] <= 4 else 2
            largura_coluna = (largura_util - 12 * (colunas - 1)) / colunas
            for i in range(c['voltas']):
                coluna, linha = divmod(i, linhas)
                cx = x + coluna * (largura_coluna + 12)
                meio = y + SECAO + linha * LINHA_CORPO + LINHA_CORPO / 2 - 1
                tempo = tempos[i] if i < len(tempos) else None
                recorde = tempo is not None and tempo == melhor and len(tempos) > 1
                self._texto(d, (cx + 4, meio), f'V{i + 1}' if colunas == 2 else f'Volta {i + 1}',
                            self.f_texto, SUAVE, 'lm')
                valor = formatar_tempo(tempo)
                self._texto(d, (cx + largura_coluna - 4, meio), valor, self.f_botao,
                            DESTAQUE if recorde else BRANCO, 'rm')
                if recorde and colunas == 1:
                    fim = cx + largura_coluna - 14 - self._largura(valor, self.f_botao)
                    self._texto(d, (fim, meio), 'MELHOR', self.f_rotulo, DESTAQUE, 'rm')

        rotulos = {'iniciar': 'Correr novamente' if estado == 'resultado' else 'Iniciar corrida',
                   'retomar': 'Continuar corrida', 'reiniciar': 'Reiniciar corrida',
                   'menu': 'Voltar ao menu', 'controles': 'Controles', 'sair': 'Sair do jogo',
                   'replay': 'Assistir ao replay', 'voltar': 'Voltar'}
        valores = {'pista': ('PISTA', c['pista']), 'clima': ('CLIMA', c['clima']),
                   'voltas': ('VOLTAS', f"{c['voltas']} {'volta' if c['voltas'] == 1 else 'voltas'}"),
                   'carro': ('CARRO', c['carro'])}
        for acao, caixa in self.botoes(estado):
            self._botao(d, acao, caixa, c['foco'] == acao, rotulos.get(acao), valores.get(acao))

        self._texto(d, ((x0 + x1) / 2, y1 - 24), DICAS[estado], self.f_rotulo, SUAVE, 'mm')

    def _botao(self, d, acao, caixa, focado, rotulo, seletor=None):
        caixa = tuple(v / self.e for v in caixa)
        x0, y0, x1, y1 = caixa
        meio = (y0 + y1) / 2
        principal = acao in PRINCIPAIS
        if principal:
            cor = (255, 210, 135) if focado else DESTAQUE
        else:
            cor = FUNDO_FOCO if focado else FUNDO_BOTAO
        self._caixa(d, caixa, cor, 250, raio=8, borda=BRANCO if focado else (90, 108, 111),
                    largura_borda=2 if focado else 1)
        texto = (20, 30, 35) if principal else BRANCO
        if seletor:
            nome, valor = seletor
            self._texto(d, (x0 + 14, meio), nome, self.f_rotulo, DESTAQUE, 'lm')
            centro = (x0 + 70 + x1) / 2
            self._texto(d, (centro, meio), valor, self.f_botao, BRANCO, 'mm')
            seta = BRANCO if focado else SUAVE
            self._texto(d, (x0 + 82, meio), '‹', self.f_valor, seta, 'mm')
            self._texto(d, (x1 - 16, meio), '›', self.f_valor, seta, 'mm')
        else:
            self._texto(d, ((x0 + x1) / 2, meio), rotulo, self.f_botao, texto, 'mm')

    def _aviso_central(self, d, texto, y, cor=FUNDO, cor_texto=BRANCO):
        largura = self._largura(texto, self.f_botao) + 36
        self._caixa(d, (self.W / 2 - largura / 2, y, self.W / 2 + largura / 2, y + 34), cor, 225, raio=17)
        self._texto(d, (self.W / 2, y + 17), texto, self.f_botao, cor_texto, 'mm')

    def _renderizar_imagem(self, c):
        W, H = self.W, self.H
        estado = c['estado']
        imagem = Image.new("RGBA", (self.largura, self.altura))
        d = ImageDraw.Draw(imagem)

        if c['flash']:
            d.rectangle((0, 0, self.largura, self.altura), fill=(255, 28, 12, c['flash']))

        avisos = []                       # faixas no topo, empilhadas
        if estado in ('largada', 'corrida'):
            if c['fora']:
                d.rectangle((0, 0, self.largura, self.altura), fill=(202, 12, 20, 28),
                            outline=(245, 48, 39, 190), width=round(7 * self.e))
                avisos.append(('Fora da pista  ·  volte para o asfalto', (170, 30, 25)))
            if c['contramao']:
                avisos.append(('Contramão!  ·  dê meia-volta', (196, 110, 18)))
            self._painel_corrida(d, c)
            if c['contagem']:
                vai = c['contagem'] == 'VAI!'
                self._semaforo(d, c['contagem'])
                self._texto(d, (W / 2, H * .36), c['contagem'], self.f_contagem,
                            VERDE if vai else DESTAQUE, 'mm', sombra=True)
                if not vai:
                    self._aviso_central(d, 'Segure W ou ↑ para acelerar', H * .36 + 70)
        elif estado == 'replay':
            avisos.append(('REPLAY  ·  os últimos segundos da corrida', FUNDO))
        else:
            if estado != 'menu':
                d.rectangle((0, 0, self.largura, self.altura), fill=(5, 10, 14, 110))
            else:
                self._ficha_pista(d, c)
                self._ficha_carro(d, c)
            self._menu(d, c)

        if estado == 'corrida':
            self._botao(d, 'pausar', self.botoes('corrida')[0][1], c['foco'] == 'pausar', 'Pausar   Esc')
        elif estado == 'replay':
            self._botao(d, 'replay', self.botoes('replay')[0][1], c['foco'] == 'replay',
                        'Voltar ao resultado   Esc')

        if c['aviso']:
            avisos.append((c['aviso'], FUNDO))
        for i, (texto, cor) in enumerate(avisos):
            self._aviso_central(d, texto, 18 + 44 * i, cor)
        return imagem.tobytes()

    def desenhar(self, dados):
        conteudo = dict(dados)
        conteudo['tempo_volta'] = round(conteudo['tempo_volta'], 1)
        conteudo['tempo_total'] = round(conteudo['tempo_total'], 1)
        conteudo['flash'] = int(95 * conteudo['flash'] / cfg.DURACAO_FLASH_COLISAO)
        chave = tuple(sorted(conteudo.items()))

        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.textura)
        if chave != self.conteudo_anterior:
            glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, self.largura, self.altura, GL_RGBA, GL_UNSIGNED_BYTE,
                            self._renderizar_imagem(conteudo))
            self.conteudo_anterior = chave

        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glUseProgram(self.programa.id)
        self.programa.inteiro("texturaHud", 0)
        glBindVertexArray(self.vao)
        glDrawArrays(GL_TRIANGLE_FAN, 0, 4)
        glBindVertexArray(0)
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
