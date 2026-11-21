"""Chuva como sistema de partículas (Aula 25), no mesmo modelo do exemplo simulacao_chuva.py.

- Emissor: um retângulo horizontal acima da câmera, que acompanha o carro.
- Cada gota tem posição, velocidade, aceleração (gravidade + vento) e comprimento.
- Atualização pelo método de Euler semi-implícito:
      v(t + Δt) = v(t) + a Δt
      p(t + Δt) = p(t) + v(t + Δt) Δt
- Quando a gota passa do limite inferior (abaixo da câmera) ela é reiniciada no emissor.
- Renderização: cada gota é um segmento de reta (GL_LINES) apontado contra a velocidade,
  então quanto mais rápida a gota, maior o rastro.

As propriedades ficam em arrays do numpy (uma linha por gota) em vez de um objeto por gota:
é o mesmo cálculo, só que feito para todas as partículas de uma vez.
"""

import ctypes

import numpy as np
from OpenGL import GL as gl

from .shaders import Programa

QUANTIDADE_PARTICULAS = 2600
EMISSOR_METADE = 32.0         # meia largura do retângulo emissor (m)
EMISSOR_ALTURA = 20.0         # altura do emissor acima da câmera (m)
LIMITE_INFERIOR = -6.0        # abaixo da câmera, a gota volta ao emissor
GRAVIDADE = -9.8
VENTO = 1.6                   # aceleração horizontal constante (m/s²)


class Chuva:
    def __init__(self):
        self.rng = np.random.default_rng(7)
        n = QUANTIDADE_PARTICULAS
        self.posicoes = np.zeros((n, 3), dtype=np.float32)
        self.velocidades = np.zeros((n, 3), dtype=np.float32)
        self.aceleracao = np.array([VENTO, GRAVIDADE, VENTO * .4], dtype=np.float32)
        self.comprimentos = np.zeros(n, dtype=np.float32)
        self.alfas = np.zeros(n, dtype=np.float32)
        self.centro = None
        self.intensidade = 0.0

        self.programa = Programa(
            """#version 330 core
            layout(location=0) in vec4 vertice;          // x, y, z e transparência
            uniform mat4 visao, projecao;
            out float alfa;
            void main() {
                vec4 p = visao * vec4(vertice.xyz, 1.0);
                gl_Position = projecao * p;
                alfa = vertice.w * smoothstep(34.0, 4.0, length(p.xyz));   // some ao longe
            }""",
            """#version 330 core
            in float alfa;
            uniform vec3 cor;
            out vec4 saida;
            void main() { saida = vec4(cor, alfa); }""",
        )
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glVertexAttribPointer(0, 4, gl.GL_FLOAT, gl.GL_FALSE, 16, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glBindVertexArray(0)

    def reiniciar(self, quais, centro, alturas=None):
        """Coloca as gotas escolhidas no emissor, com velocidade e aparência aleatórias."""
        k = int(np.count_nonzero(quais)) if quais.dtype == bool else len(quais)
        self.posicoes[quais, 0] = centro[0] + self.rng.uniform(-EMISSOR_METADE, EMISSOR_METADE, k)
        self.posicoes[quais, 2] = centro[2] + self.rng.uniform(-EMISSOR_METADE, EMISSOR_METADE, k)
        self.posicoes[quais, 1] = centro[1] + (EMISSOR_ALTURA if alturas is None else alturas)
        self.velocidades[quais] = np.column_stack([self.rng.uniform(-.3, .3, k),
                                                   self.rng.uniform(-24.0, -18.0, k),
                                                   self.rng.uniform(-.1, .1, k)])
        self.comprimentos[quais] = self.rng.uniform(.6, 1.2, k)
        self.alfas[quais] = self.rng.uniform(.35, .7, k)

    def atualizar(self, dt, centro, intensidade):
        self.intensidade = intensidade
        if intensidade <= 0 or dt <= 0:
            self.centro = None
            return
        if self.centro is None:
            # Primeira vez: espalha as gotas em alturas diferentes para não caírem todas juntas
            todas = np.arange(QUANTIDADE_PARTICULAS)
            self.reiniciar(todas, centro, self.rng.uniform(LIMITE_INFERIOR, EMISSOR_ALTURA, len(todas)))
        self.centro = np.asarray(centro, dtype=np.float32)

        # Euler semi-implícito: primeiro a velocidade, depois a posição com a velocidade nova
        self.velocidades += self.aceleracao * dt
        self.posicoes += self.velocidades * dt

        # Gotas que passaram do chão ou saíram do retângulo do emissor voltam para cima
        relativa = self.posicoes - self.centro
        fora = ((relativa[:, 1] < LIMITE_INFERIOR)
                | (np.abs(relativa[:, 0]) > EMISSOR_METADE) | (np.abs(relativa[:, 2]) > EMISSOR_METADE))
        if fora.any():
            self.reiniciar(fora, self.centro)

    def desenhar(self, visao, projecao, cor):
        if self.intensidade <= 0 or self.centro is None:
            return
        # Extremidades do segmento: a ponta de cima fica "atrás" da gota, na direção da velocidade
        rastro = self.velocidades * (self.comprimentos * .04)[:, None]
        n = QUANTIDADE_PARTICULAS
        dados = np.empty((n * 2, 4), dtype=np.float32)
        dados[0::2, :3] = self.posicoes
        dados[1::2, :3] = self.posicoes - rastro
        dados[0::2, 3] = self.alfas * self.intensidade
        dados[1::2, 3] = self.alfas * self.intensidade * .3

        p = self.programa
        gl.glUseProgram(p.id)
        p.matriz('visao', visao)
        p.matriz('projecao', projecao)
        p.vec3('cor', cor)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, dados.nbytes, dados, gl.GL_STREAM_DRAW)
        gl.glDepthMask(gl.GL_FALSE)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glDrawArrays(gl.GL_LINES, 0, n * 2)
        gl.glDisable(gl.GL_BLEND)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glBindVertexArray(0)
