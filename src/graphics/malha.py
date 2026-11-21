"""Malhas 3D: geração de primitivas na CPU (numpy) e envio para a GPU (VAO/VBO/EBO).

Cada vértice tem 9 floats: posição (x, y, z), normal (nx, ny, nz) e cor (r, g, b).
Os geradores devolvem um par (vertices, indices); várias peças podem ser
transformadas (`transformar`) e juntadas (`combinar`) numa única malha estática,
o que reduz chamadas de desenho (ex.: todas as árvores do cenário viram 1 malha).
"""

import ctypes

import numpy as np
from OpenGL.GL import (GL_ARRAY_BUFFER, GL_ELEMENT_ARRAY_BUFFER, GL_FALSE, GL_FLOAT, GL_STATIC_DRAW,
                       GL_TRIANGLES, GL_UNSIGNED_INT, glBindBuffer, glBindVertexArray, glBufferData,
                       glDrawElements, glEnableVertexAttribArray, glGenBuffers, glGenVertexArrays,
                       glVertexAttribPointer)

from .superficies import gerar_malha, superficie_revolucao

FLOATS_POR_VERTICE = 9


class Malha:
    def __init__(self, vertices, indices):
        vertices = np.ascontiguousarray(vertices, dtype=np.float32)
        indices = np.ascontiguousarray(indices, dtype=np.uint32)
        self.quantidade_indices = len(indices)

        self.vao = glGenVertexArrays(1)
        vbo = glGenBuffers(1)
        ebo = glGenBuffers(1)

        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, vbo)
        glBufferData(GL_ARRAY_BUFFER, vertices.nbytes, vertices, GL_STATIC_DRAW)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, ebo)
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, GL_STATIC_DRAW)

        passo = vertices.shape[1] * 4
        # Atributo 0: posição | 1: normal | 2: cor
        for local, deslocamento in ((0, 0), (1, 3), (2, 6)):
            glVertexAttribPointer(local, 3, GL_FLOAT, GL_FALSE, passo, ctypes.c_void_p(deslocamento * 4))
            glEnableVertexAttribArray(local)

        if vertices.shape[1] == 11:
            glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, passo, ctypes.c_void_p(36))
            glEnableVertexAttribArray(3)
        glBindVertexArray(0)

    def desenhar(self):
        glBindVertexArray(self.vao)
        glDrawElements(GL_TRIANGLES, self.quantidade_indices, GL_UNSIGNED_INT, None)
        glBindVertexArray(0)


# --- Montagem de geometria na CPU ---

class ConstrutorMalha:
    """Acumula quads/triângulos em listas e entrega arrays numpy no final."""

    def __init__(self):
        self.vertices = []
        self.indices = []

    def adicionar_quad(self, p0, p1, p2, p3, normal, cor):
        """Quad p0-p1-p2-p3 (em ordem anti-horária vista de fora) com normal e cor únicas."""
        base = len(self.vertices)
        for p in (p0, p1, p2, p3):
            self.vertices.append((*p, *normal, *cor))
        self.indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))

    def adicionar_quad_normais(self, pontos, normais, cor):
        """Quad com uma normal por vértice (sombreamento suave, ex.: pista em curva)."""
        base = len(self.vertices)
        for p, n in zip(pontos, normais):
            self.vertices.append((*p, *n, *cor))
        self.indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))

    def gerar(self):
        return (np.array(self.vertices, dtype=np.float32).reshape(-1, FLOATS_POR_VERTICE),
                np.array(self.indices, dtype=np.uint32))


def transformar(vertices, indices, matriz):
    """Aplica uma matriz 4x4 às posições e a inversa transposta às normais."""
    resultado = vertices.copy()
    posicoes = np.hstack([vertices[:, 0:3], np.ones((len(vertices), 1), dtype=np.float32)])
    resultado[:, 0:3] = (posicoes @ matriz.T)[:, 0:3]

    matriz_normal = np.linalg.inv(matriz[0:3, 0:3]).T
    normais = vertices[:, 3:6] @ matriz_normal.T
    comprimentos = np.linalg.norm(normais, axis=1, keepdims=True)
    resultado[:, 3:6] = normais / np.maximum(comprimentos, 1e-9)
    return resultado, indices


def combinar(pecas):
    """Junta várias (vertices, indices) numa só, corrigindo o deslocamento dos índices."""
    todos_vertices, todos_indices = [], []
    deslocamento = 0
    for vertices, indices in pecas:
        todos_vertices.append(vertices)
        todos_indices.append(indices + deslocamento)
        deslocamento += len(vertices)
    return np.vstack(todos_vertices), np.concatenate(todos_indices).astype(np.uint32)


# --- Primitivas ---

def criar_caixa(largura, altura, comprimento, cor, centro=(0.0, 0.0, 0.0)):
    """Paralelepípedo com normais planas por face (24 vértices)."""
    cx, cy, cz = centro
    x0, x1 = cx - largura / 2, cx + largura / 2
    y0, y1 = cy - altura / 2, cy + altura / 2
    z0, z1 = cz - comprimento / 2, cz + comprimento / 2
    c = ConstrutorMalha()
    c.adicionar_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1), cor)   # frente (+Z)
    c.adicionar_quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (0, 0, -1), cor)  # trás (-Z)
    c.adicionar_quad((x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (1, 0, 0), cor)   # +X
    c.adicionar_quad((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1, 0, 0), cor)  # -X
    c.adicionar_quad((x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), (0, 1, 0), cor)   # topo
    c.adicionar_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), cor)  # base
    return c.gerar()


def criar_cilindro(raio, altura, lados, cores_laterais, cor_tampa):
    """Cilindro em pé (eixo Y, base em y=0) como superfície de revolução (Aula 22):
    a lateral gira o segmento vertical (0, r)-(h, r) e cada tampa gira um raio até o eixo.
    `cores_laterais` se alternam entre os lados, o que deixa visível o giro da roda."""
    lateral = gerar_malha(lambda u, v: superficie_revolucao([(0.0, raio), (altura, raio)], u, v),
                          1, lados, cor_tampa, cores_faixas=cores_laterais)
    topo = gerar_malha(lambda u, v: superficie_revolucao([(altura, raio), (altura, 0.0)], u, v),
                       1, lados, cor_tampa)
    base = gerar_malha(lambda u, v: superficie_revolucao([(0.0, 0.0), (0.0, raio)], u, v),
                       1, lados, cor_tampa)
    return combinar([lateral, topo, base])


def criar_cone(raio, altura, lados, cor, base_y=0.0):
    """Cone como superfície de revolução: o perfil é a reta inclinada da borda da base até o topo."""
    lateral = gerar_malha(lambda u, v: superficie_revolucao([(base_y, raio), (base_y + altura, 0.0)], u, v),
                          1, lados, cor)
    base = gerar_malha(lambda u, v: superficie_revolucao([(base_y, 0.0), (base_y, raio)], u, v),
                       1, lados, cor)
    return combinar([lateral, base])
