"""Malhas 3D: geração de primitivas na CPU (numpy) e envio para a GPU (VAO/VBO/EBO).

Cada vértice tem 9 floats: posição (x, y, z), normal (nx, ny, nz) e cor (r, g, b).
Os geradores devolvem um par (vertices, indices); várias peças podem ser
transformadas (`transformar`) e juntadas (`combinar`) numa única malha estática,
o que reduz chamadas de desenho (ex.: todas as árvores do cenário viram 1 malha).
"""

import ctypes
import math

import numpy as np
from OpenGL.GL import (GL_ARRAY_BUFFER, GL_ELEMENT_ARRAY_BUFFER, GL_FALSE, GL_FLOAT, GL_STATIC_DRAW,
                       GL_TRIANGLES, GL_UNSIGNED_INT, glBindBuffer, glBindVertexArray, glBufferData,
                       glDrawElements, glEnableVertexAttribArray, glGenBuffers, glGenVertexArrays,
                       glVertexAttribPointer)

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

        passo = FLOATS_POR_VERTICE * 4
        # Atributo 0: posição | 1: normal | 2: cor
        for local, deslocamento in ((0, 0), (1, 3), (2, 6)):
            glVertexAttribPointer(local, 3, GL_FLOAT, GL_FALSE, passo, ctypes.c_void_p(deslocamento * 4))
            glEnableVertexAttribArray(local)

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

    def adicionar_triangulo(self, p0, p1, p2, normais, cor):
        base = len(self.vertices)
        for p, n in zip((p0, p1, p2), normais):
            self.vertices.append((*p, *n, *cor))
        self.indices.extend((base, base + 1, base + 2))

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
    """Cilindro em pé (eixo Y, base em y=0). `cores_laterais` se alternam entre os lados,
    o que deixa visível a rotação quando o cilindro é usado como roda."""
    c = ConstrutorMalha()
    for i in range(lados):
        a0 = 2 * math.pi * i / lados
        a1 = 2 * math.pi * (i + 1) / lados
        n0 = (math.cos(a0), 0.0, math.sin(a0))
        n1 = (math.cos(a1), 0.0, math.sin(a1))
        b0 = (raio * n0[0], 0.0, raio * n0[2])
        b1 = (raio * n1[0], 0.0, raio * n1[2])
        t0 = (b0[0], altura, b0[2])
        t1 = (b1[0], altura, b1[2])
        cor = cores_laterais[i % len(cores_laterais)]
        c.adicionar_quad_normais((b1, b0, t0, t1), (n1, n0, n0, n1), cor)
        c.adicionar_triangulo((0.0, altura, 0.0), t1, t0, ((0, 1, 0),) * 3, cor_tampa)
        c.adicionar_triangulo((0.0, 0.0, 0.0), b0, b1, ((0, -1, 0),) * 3, cor_tampa)
    return c.gerar()


def criar_cone(raio, altura, lados, cor, base_y=0.0):
    c = ConstrutorMalha()
    inclinacao = raio / altura
    for i in range(lados):
        a0 = 2 * math.pi * i / lados
        a1 = 2 * math.pi * (i + 1) / lados
        b0 = (raio * math.cos(a0), base_y, raio * math.sin(a0))
        b1 = (raio * math.cos(a1), base_y, raio * math.sin(a1))
        n0 = tuple(np.array([math.cos(a0), inclinacao, math.sin(a0)]) / math.hypot(1, inclinacao))
        n1 = tuple(np.array([math.cos(a1), inclinacao, math.sin(a1)]) / math.hypot(1, inclinacao))
        am = (a0 + a1) / 2
        n_topo = tuple(np.array([math.cos(am), inclinacao, math.sin(am)]) / math.hypot(1, inclinacao))
        c.adicionar_triangulo(b1, b0, (0.0, base_y + altura, 0.0), (n1, n0, n_topo), cor)
        c.adicionar_triangulo((0.0, base_y, 0.0), b0, b1, ((0, -1, 0),) * 3, cor)
    return c.gerar()
