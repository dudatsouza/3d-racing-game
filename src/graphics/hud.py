"""HUD (painel 2D sobre a cena 3D): o texto é desenhado com Pillow numa imagem RGBA
transparente do tamanho da tela, enviada como textura e aplicada num retângulo
que cobre a tela inteira (já em coordenadas normalizadas, sem matriz).
A imagem só é refeita quando o conteúdo do painel muda.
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


def carregar_fonte(tamanho):
    try:
        return ImageFont.truetype(cfg.CAMINHO_FONTE_HUD, tamanho)
    except OSError:
        return ImageFont.load_default(size=tamanho)


def formatar_tempo(segundos):
    minutos = int(segundos) // 60
    return f"{minutos:02d}:{segundos - minutos * 60:04.1f}"


class Hud:
    def __init__(self, largura, altura):
        self.largura, self.altura = largura, altura
        self.programa = Programa(VERTEX_SHADER_HUD, FRAGMENT_SHADER_HUD)
        self.fonte = carregar_fonte(cfg.TAMANHO_FONTE_HUD)
        self.fonte_pequena = carregar_fonte(cfg.TAMANHO_FONTE_HUD // 2)
        self.conteudo_anterior = None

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

    def _texto(self, desenho, posicao, texto, fonte, cor, ancora="la"):
        x, y = posicao
        desenho.text((x + 2, y + 2), texto, font=fonte, fill=(*cfg.COR_HUD_SOMBRA, 200), anchor=ancora)
        desenho.text((x, y), texto, font=fonte, fill=(*cor, 255), anchor=ancora)

    def _renderizar_imagem(self, conteudo):
        tempo, velocidade_kmh, volta, melhor_volta, fora_da_pista, alfa_flash, nome_camera = conteudo
        imagem = Image.new("RGBA", (self.largura, self.altura), (0, 0, 0, 0))
        desenho = ImageDraw.Draw(imagem)
        if alfa_flash > 0:
            desenho.rectangle([0, 0, self.largura, self.altura], fill=(255, 0, 0, alfa_flash))

        m = 18
        self._texto(desenho, (m, m), formatar_tempo(tempo), self.fonte, cfg.COR_HUD_TEXTO)
        if melhor_volta is not None:
            self._texto(desenho, (m, m + 40), f"Melhor: {formatar_tempo(melhor_volta)}",
                        self.fonte_pequena, cfg.COR_HUD_TEXTO)
        self._texto(desenho, (self.largura - m, m), f"{velocidade_kmh} km/h", self.fonte,
                    cfg.COR_HUD_TEXTO, "ra")
        self._texto(desenho, (m, self.altura - m), f"Volta {volta}", self.fonte, cfg.COR_HUD_TEXTO, "ld")
        self._texto(desenho, (self.largura - m, self.altura - m),
                    f"Câmera: {nome_camera}  [C]   Reiniciar [R]", self.fonte_pequena, cfg.COR_HUD_TEXTO, "rd")
        if fora_da_pista:
            self._texto(desenho, (self.largura / 2, m), "FORA DA PISTA", self.fonte, cfg.COR_HUD_AVISO, "ma")
        return imagem.tobytes()

    def desenhar(self, tempo, velocidade_kmh, volta, melhor_volta, fora_da_pista, flash, nome_camera):
        alfa_flash = int(120 * flash / cfg.DURACAO_FLASH_COLISAO) if flash > 0 else 0
        conteudo = (round(tempo, 1), velocidade_kmh, volta, melhor_volta, fora_da_pista, alfa_flash, nome_camera)

        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.textura)
        if conteudo != self.conteudo_anterior:
            glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, self.largura, self.altura, GL_RGBA, GL_UNSIGNED_BYTE,
                            self._renderizar_imagem(conteudo))
            self.conteudo_anterior = conteudo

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
