"""Curvas e superfícies paramétricas (Aulas 21 e 22), no mesmo formato dos exemplos de aula.

- Bézier: soma dos pontos de controle ponderada pelos polinômios de Bernstein
  B_i^n(t) = C(n, i) (1 - t)^(n - i) t^i.
- Esfera paramétrica: latitude e longitude.
- Superfície de revolução: um perfil (altura, raio) girado 360° em torno do eixo Y.

`gerar_malha` amostra qualquer superfície S(u, v) numa grade regular e devolve a malha
indexada (vértices + índices) usada pelos VBOs/EBOs, com normais calculadas pelo
produto vetorial das derivadas parciais dS/du × dS/dv e, se pedido, coordenadas UV.
"""

import math

import numpy as np


def bernstein(i, n, t):
    """Polinômio de Bernstein B_i^n(t); math.comb(n, i) é o coeficiente binomial."""
    return math.comb(n, i) * (1.0 - t) ** (n - i) * t ** i


def curva_bezier(controle, t):
    """Ponto da curva de Bézier de grau n = len(controle) - 1 no parâmetro t ∈ [0, 1]."""
    n = len(controle) - 1
    return sum(bernstein(i, n, t) * np.asarray(p, dtype=np.float64) for i, p in enumerate(controle))


def superficie_bezier(controle, u, v):
    """Superfície de Bézier S(u, v) = Σ Σ B_i^m(u) B_j^n(v) P_ij (rede de controle (m+1) x (n+1))."""
    controle = np.asarray(controle, dtype=np.float64)
    m, n = controle.shape[0] - 1, controle.shape[1] - 1
    ponto = np.zeros(3)
    for i in range(m + 1):
        bu = bernstein(i, m, u)
        for j in range(n + 1):
            ponto += bu * bernstein(j, n, v) * controle[i, j]
    return ponto


def superficie_esfera(u, v, raio=1.0):
    """Esfera paramétrica com Y para cima: u percorre a latitude (-90° a 90°),
    v percorre a longitude (0 a 360°)."""
    latitude = math.pi * (u - 0.5)
    longitude = 2.0 * math.pi * v
    return np.array([raio * math.cos(latitude) * math.sin(longitude),
                     raio * math.sin(latitude),
                     raio * math.cos(latitude) * math.cos(longitude)])


def superficie_revolucao(perfil, u, v):
    """Gira um perfil plano em torno do eixo Y.

    `perfil` é uma lista de pares (altura, raio); u percorre o perfil (interpolação linear
    entre os pares) e v é a fração da volta completa (ângulo de 0 a 2π)."""
    posicao = u * (len(perfil) - 1)
    indice = min(int(posicao), len(perfil) - 2)
    fracao = posicao - indice
    (y0, r0), (y1, r1) = perfil[indice], perfil[indice + 1]
    altura = y0 + (y1 - y0) * fracao
    raio = r0 + (r1 - r0) * fracao
    angulo = 2.0 * math.pi * v
    return np.array([raio * math.cos(angulo), altura, raio * math.sin(angulo)])


def gerar_malha(funcao, res_u, res_v, cor, uv=False, cores_faixas=None, inverter=False):
    """Amostra S(u, v) em (res_u + 1) x (res_v + 1) pontos e liga os vizinhos em triângulos.

    - A normal de cada vértice é dS/du × dS/dv (derivadas por diferenças centrais).
    - `cores_faixas` alterna cores ao longo de v (ex.: listras do pneu para ver o giro);
      nesse caso cada faixa ganha vértices próprios para a cor não se misturar.
    - `inverter` troca o sentido da normal (ex.: céu visto por dentro da esfera).
    Devolve (vertices, indices) no formato das malhas do projeto:
    posição, normal, cor e, com `uv=True`, coordenadas de textura (u, v).
    """
    passo = 1e-4
    vertices, indices = [], []

    def normal(u, v):
        du = funcao(min(u + passo, 1), v) - funcao(max(u - passo, 0), v)
        dv = funcao(u, min(v + passo, 1)) - funcao(u, max(v - passo, 0))
        n = np.cross(du, dv)
        comprimento = np.linalg.norm(n)
        if comprimento < 1e-12:           # polos e eixo de revolução: usa o vizinho
            return normal(min(max(u, .01), .99), v)
        n = n / comprimento
        return -n if inverter else n

    def vertice(u, v, cor_vertice):
        p = funcao(u, v)
        dado = [*p, *normal(u, v), *cor_vertice]
        if uv:
            dado += [v, u]                # U horizontal (volta) e V vertical, como na aula 16
        vertices.append(dado)
        return len(vertices) - 1

    if cores_faixas is None:
        grade = [[vertice(i / res_u, j / res_v, cor) for j in range(res_v + 1)] for i in range(res_u + 1)]
        for i in range(res_u):
            for j in range(res_v):
                a, b, c, d = grade[i][j], grade[i + 1][j], grade[i + 1][j + 1], grade[i][j + 1]
                indices.extend((a, b, c, a, c, d))
    else:
        for j in range(res_v):
            cor_faixa = cores_faixas[j % len(cores_faixas)]
            coluna = [(vertice(i / res_u, j / res_v, cor_faixa), vertice(i / res_u, (j + 1) / res_v, cor_faixa))
                      for i in range(res_u + 1)]
            for i in range(res_u):
                (a, d), (b, c) = coluna[i], coluna[i + 1]
                indices.extend((a, b, c, a, c, d))
    largura = 11 if uv else 9
    return (np.array(vertices, dtype=np.float32).reshape(-1, largura),
            np.array(indices, dtype=np.uint32))
