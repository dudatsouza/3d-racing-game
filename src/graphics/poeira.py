"""Emissor de partículas com conjunto fixo reutilizável: poeira fora do asfalto e,
com a pista molhada, spray d'água levantado pelos pneus."""

import ctypes

import numpy as np
from OpenGL import GL as gl

from .shaders import Programa


class Poeira:
    capacidade = 240

    def __init__(self):
        self.rng = np.random.default_rng(12)
        self.particulas = np.zeros((self.capacidade, 4), dtype=np.float32)
        self.velocidades = np.zeros((self.capacidade, 3), dtype=np.float32)
        self.proxima = 0
        self.fracao = 0.0
        self.molhado = 0.0
        self.programa = Programa(
            """#version 330 core
            layout(location=0) in vec4 part;
            uniform mat4 visao, projecao;
            out float alpha;
            void main() {
                vec4 p = visao * vec4(part.xyz, 1);
                gl_Position = projecao * p;
                gl_PointSize = clamp((42.0 - 22.0 * part.w) / max(0.3, -p.z) * 6.0, 2.0, 80.0);
                alpha = part.w;
            }""",
            """#version 330 core
            in float alpha;
            uniform vec4 corParticula;
            out vec4 cor;
            void main() {
                float raio = length(gl_PointCoord - vec2(0.5));
                cor = vec4(corParticula.rgb, corParticula.a * alpha * (1.0 - smoothstep(0.04, 0.5, raio)));
            }""",
        )
        self.vao = gl.glGenVertexArrays(1)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glVertexAttribPointer(0, 4, gl.GL_FLOAT, gl.GL_FALSE, 16, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glBindVertexArray(0)

    def atualizar(self, carro, dt, molhado=0.0):
        self.molhado = molhado
        # Sistema de partículas (Aula 25): a "vida" diminui com o tempo e o movimento usa
        # Euler semi-implícito (v += a dt; p += v dt). A água do spray cai com a gravidade;
        # a poeira, leve, quase flutua.
        self.particulas[:, 3] = np.maximum(0, self.particulas[:, 3] - dt * .8)
        aceleracao = np.array([0.0, -9.8 if molhado else -1.2, 0.0], dtype=np.float32)
        self.velocidades += aceleracao * dt
        self.particulas[:, :3] += self.velocidades * dt
        na_pista = carro.esta_na_pista()
        rapidez = abs(carro.velocidade)
        # Poeira só fora do asfalto; na chuva, o spray aparece também na pista, acima de ~40 km/h
        if rapidez < 4 or (na_pista and (not molhado or rapidez < 11)):
            self.fracao = 0.0
            return
        self.fracao += dt * min(95, rapidez * (4 if not na_pista else 2.2 * molhado))
        quantidade = int(self.fracao)
        self.fracao -= quantidade
        frente = carro.frente
        lado = np.array([-frente[2], 0, frente[0]])
        for _ in range(quantidade):
            i = self.proxima
            self.proxima = (i + 1) % self.capacidade
            self.particulas[i, :3] = carro.posicao - frente * 1.3 + lado * self.rng.choice([-.75, .75])
            self.particulas[i, 1] += .2
            self.particulas[i, 3] = self.rng.uniform(.65, 1)
            self.velocidades[i] = self.rng.uniform(-.8, .8, 3)
            self.velocidades[i, 1] = self.rng.uniform(1.6, 3.2) if molhado else self.rng.uniform(.6, 1.4)

    def desenhar(self, visao, projecao, olho):
        ativas = self.particulas[self.particulas[:, 3] > 0]
        if not len(ativas):
            return
        ordem = np.argsort(np.sum((ativas[:, :3] - olho) ** 2, axis=1))[::-1]
        dados = np.ascontiguousarray(ativas[ordem])
        gl.glUseProgram(self.programa.id)
        self.programa.matriz('visao', visao)
        self.programa.matriz('projecao', projecao)
        cor = (0.80, 0.83, 0.86, 0.30) if self.molhado else (0.64, 0.50, 0.32, 0.36)
        gl.glUniform4f(self.programa._local('corParticula'), *cor)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, dados.nbytes, dados, gl.GL_STREAM_DRAW)
        gl.glDepthMask(gl.GL_FALSE)
        gl.glEnable(gl.GL_BLEND)
        gl.glEnable(gl.GL_PROGRAM_POINT_SIZE)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glDrawArrays(gl.GL_POINTS, 0, len(dados))
        gl.glDisable(gl.GL_PROGRAM_POINT_SIZE)
        gl.glDisable(gl.GL_BLEND)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glBindVertexArray(0)
