"""Matrizes de transformação 4x4 em coordenadas homogêneas, escritas à mão com numpy
(mesmo formato das Aulas 17/18). Convenção matemática: o ponto é coluna e
v' = M @ v, então a composição T @ R @ S aplica primeiro S, depois R, depois T.

Na hora de enviar para o shader, transpomos (o OpenGL espera coluna-maior).
Todos os ângulos aqui estão em RADIANOS.
"""

import math

import numpy as np


def normalizar(v):
    v = np.asarray(v, dtype=np.float32)
    norma = np.linalg.norm(v)
    return v / norma if norma > 1e-9 else v


def matriz_identidade():
    return np.identity(4, dtype=np.float32)


def matriz_translacao(x, y, z):
    return np.array([
        [1, 0, 0, x],
        [0, 1, 0, y],
        [0, 0, 1, z],
        [0, 0, 0, 1],
    ], dtype=np.float32)


def matriz_escala(sx, sy, sz):
    return np.array([
        [sx, 0, 0, 0],
        [0, sy, 0, 0],
        [0, 0, sz, 0],
        [0, 0, 0, 1],
    ], dtype=np.float32)


def matriz_rotacao_x(angulo):
    c, s = math.cos(angulo), math.sin(angulo)
    return np.array([
        [1, 0, 0, 0],
        [0, c, -s, 0],
        [0, s, c, 0],
        [0, 0, 0, 1],
    ], dtype=np.float32)


def matriz_rotacao_y(angulo):
    c, s = math.cos(angulo), math.sin(angulo)
    return np.array([
        [c, 0, s, 0],
        [0, 1, 0, 0],
        [-s, 0, c, 0],
        [0, 0, 0, 1],
    ], dtype=np.float32)


def matriz_rotacao_z(angulo):
    c, s = math.cos(angulo), math.sin(angulo)
    return np.array([
        [c, -s, 0, 0],
        [s, c, 0, 0],
        [0, 0, 1, 0],
        [0, 0, 0, 1],
    ], dtype=np.float32)


def matriz_lookat(olho, alvo, cima):
    """Matriz de visão: leva o mundo para o sistema da câmera (câmera na origem olhando para -Z)."""
    olho = np.asarray(olho, dtype=np.float32)
    eixo_z = normalizar(olho - np.asarray(alvo, dtype=np.float32))   # para trás
    eixo_x = normalizar(np.cross(cima, eixo_z))                       # direita
    eixo_y = np.cross(eixo_z, eixo_x)                                 # cima

    matriz = np.identity(4, dtype=np.float32)
    matriz[0, 0:3] = eixo_x
    matriz[1, 0:3] = eixo_y
    matriz[2, 0:3] = eixo_z
    matriz[0, 3] = -np.dot(eixo_x, olho)
    matriz[1, 3] = -np.dot(eixo_y, olho)
    matriz[2, 3] = -np.dot(eixo_z, olho)
    return matriz


def matriz_perspectiva(fov_graus, aspecto, perto, longe):
    f = 1.0 / math.tan(math.radians(fov_graus) / 2.0)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspecto
    m[1, 1] = f
    m[2, 2] = (longe + perto) / (perto - longe)
    m[2, 3] = (2.0 * longe * perto) / (perto - longe)
    m[3, 2] = -1.0
    return m


def direcao_frente(angulo_direcao):
    """Vetor 'frente' horizontal de um objeto girado `angulo_direcao` em torno de Y
    (é para onde a matriz_rotacao_y leva o eixo local +Z)."""
    return np.array([math.sin(angulo_direcao), 0.0, math.cos(angulo_direcao)], dtype=np.float32)
