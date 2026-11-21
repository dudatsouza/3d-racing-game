"""Texturas lidas do disco, mapa de profundidade para a luz direcional e céu.

- Texturas (Aulas 16/17): a imagem é lida com o Pillow, invertida na vertical (o OpenGL
  põe a origem UV no canto inferior esquerdo), enviada à GPU e filtrada com mipmaps.
- Sombras (Aula 26, shadow mapping): 1ª etapa, a cena é desenhada do ponto de vista da
  luz e só a profundidade é guardada; 2ª etapa, no shader do mundo, cada ponto compara
  sua distância até a luz com o valor do mapa para saber se está na sombra.
- Céu: esfera paramétrica (Aula 22) vista por dentro, com uma imagem panorâmica
  mapeada por UV (longitude, latitude), sempre centrada na câmera.
"""

from pathlib import Path

import numpy as np
from OpenGL import GL as gl
from PIL import Image

from .. import configuracoes as cfg
from .malha import Malha
from .matematica3d import matriz_lookat, matriz_translacao, normalizar
from .shaders import Programa
from .superficies import gerar_malha, superficie_esfera

PASTA_TEXTURAS = Path(__file__).resolve().parents[2] / cfg.PASTA_TEXTURAS


def carregar_textura_do_disco(nome_arquivo):
    """Lê uma imagem de assets/texturas e devolve o id da textura na GPU."""
    caminho = PASTA_TEXTURAS / nome_arquivo
    try:
        imagem = Image.open(caminho)
        # O OpenGL considera (0, 0) o canto INFERIOR esquerdo; as imagens começam pelo superior.
        imagem = imagem.transpose(Image.FLIP_TOP_BOTTOM)
        dados = imagem.convert("RGBA").tobytes()
        largura, altura = imagem.size
    except OSError:
        print(f"Textura não encontrada: {caminho}. Rode: python -m src.gerar_texturas")
        largura, altura = 2, 2      # xadrez rosa e preto, para o erro ficar visível
        dados = np.array([255, 0, 255, 255, 0, 0, 0, 255,
                          0, 0, 0, 255, 255, 0, 255, 255], dtype=np.uint8).tobytes()

    textura = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, textura)
    # MIN atua quando a textura está longe (com mipmaps, evita o serrilhado piscante);
    # MAG atua quando a câmera chega perto. REPEAT repete a imagem quando o UV passa de 1.
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_REPEAT)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_REPEAT)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA, largura, altura, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, dados)
    gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return textura


class Sombra:
    tamanho = 1536

    def __init__(self):
        self.programa = Programa(
            """#version 330 core
            layout(location=0) in vec3 aPos;
            uniform mat4 luzVP, modelo;
            void main() { gl_Position = luzVP * modelo * vec4(aPos, 1); }""",
            """#version 330 core
            void main() {}""",
        )
        self.textura = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.textura)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_DEPTH_COMPONENT24, self.tamanho, self.tamanho,
                        0, gl.GL_DEPTH_COMPONENT, gl.GL_FLOAT, None)
        for param, valor in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST),
                             (gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST),
                             (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE),
                             (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, param, valor)
        self.fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_TEXTURE_2D,
                                  self.textura, 0)
        gl.glDrawBuffer(gl.GL_NONE)
        gl.glReadBuffer(gl.GL_NONE)
        status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        if status != gl.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError(f'Mapa de sombras indisponível ({status})')

    def gerar(self, centro, direcao, desenhar):
        luz = normalizar(np.asarray(direcao))
        visao = matriz_lookat(centro + luz * 100, centro, (0, 0, 1))
        projecao = np.diag([1 / 52, 1 / 52, -2 / 200, 1]).astype(np.float32)
        projecao[2, 3] = -1
        matriz = projecao @ visao
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glViewport(0, 0, self.tamanho, self.tamanho)
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
        gl.glUseProgram(self.programa.id)
        self.programa.matriz('luzVP', matriz)
        desenhar(self.programa)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        return matriz


class Ceu:
    """Esfera paramétrica de raio grande, desenhada por dentro e sem iluminação, com a
    imagem panorâmica da condição escolhida. A matriz de modelo é uma translação até a
    câmera: o céu acompanha o observador e parece infinitamente distante."""

    raio = 900.0

    def __init__(self):
        vertices, indices = gerar_malha(lambda u, v: superficie_esfera(u, v, self.raio), 24, 48,
                                        (1.0, 1.0, 1.0), uv=True, inverter=True)
        self.malha = Malha(vertices, indices)
        self.texturas = {}
        self.programa = Programa(
            """#version 330 core
            layout (location = 0) in vec3 aPos;
            layout (location = 3) in vec2 aTexCord;
            out vec2 TexCord;
            uniform mat4 MVP;
            void main() {
                gl_Position = MVP * vec4(aPos, 1.0);
                TexCord = aTexCord;
            }""",
            """#version 330 core
            in vec2 TexCord;
            out vec4 FragColor;
            uniform sampler2D texturaCeu;
            uniform float clarao;                 // relâmpago: clareia o céu por um instante
            void main() { FragColor = texture(texturaCeu, TexCord) + clarao * vec4(0.55, 0.6, 0.75, 0.0); }""",
        )

    def desenhar(self, clima, projecao, visao, olho, clarao=0.0):
        nome = clima['ceu']
        if nome not in self.texturas:
            self.texturas[nome] = carregar_textura_do_disco(nome)
        mvp = projecao @ visao @ matriz_translacao(*olho)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDepthMask(gl.GL_FALSE)
        gl.glUseProgram(self.programa.id)
        self.programa.matriz('MVP', mvp)
        self.programa.float('clarao', clarao)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texturas[nome])
        self.programa.inteiro('texturaCeu', 0)
        self.malha.desenhar()
        gl.glDepthMask(gl.GL_TRUE)
        gl.glEnable(gl.GL_DEPTH_TEST)
