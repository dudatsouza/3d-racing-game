"""Cenário estático: terreno (malha de altura), árvores e o pórtico de largada.

Tudo é montado uma única vez na CPU e enviado à GPU como uma só malha (as árvores
são cópias transformadas de uma árvore-modelo), então o cenário inteiro custa
uma chamada de desenho por quadro.
"""

import math

import numpy as np

from .. import configuracoes as cfg
from ..graphics.malha import Malha, combinar, criar_caixa, criar_cilindro, criar_cone, transformar
from ..graphics.matematica3d import matriz_escala, matriz_rotacao_y, matriz_translacao


def gerar_terreno(pista):
    """Grade regular em XZ; a altura de cada vértice vem de pista.altura_terreno_vetorizada
    (acompanha a pista perto dela e vira colinas longe dela)."""
    minimo = pista.centros.min(axis=0) - cfg.MARGEM_TERRENO
    maximo = pista.centros.max(axis=0) + cfg.MARGEM_TERRENO
    xs = np.arange(minimo[0], maximo[0] + cfg.PASSO_GRADE_TERRENO, cfg.PASSO_GRADE_TERRENO, dtype=np.float32)
    zs = np.arange(minimo[2], maximo[2] + cfg.PASSO_GRADE_TERRENO, cfg.PASSO_GRADE_TERRENO, dtype=np.float32)
    grade_x, grade_z = np.meshgrid(xs, zs)            # forma (linhas=z, colunas=x)
    alturas, distancias = pista.altura_terreno_vetorizada(grade_x.ravel(), grade_z.ravel())
    alturas = alturas.reshape(grade_x.shape)
    distancias = distancias.reshape(grade_x.shape)

    # Normais pelo gradiente da altura: n = (-dh/dx, 1, -dh/dz)
    dh_dz, dh_dx = np.gradient(alturas, cfg.PASSO_GRADE_TERRENO)
    normais = np.dstack([-dh_dx, np.ones_like(alturas), -dh_dz])
    normais /= np.linalg.norm(normais, axis=2, keepdims=True)

    # Cor: duas tonalidades de verde misturadas por um padrão suave, mais escuro perto da pista
    mistura = 0.5 + 0.5 * np.sin(grade_x * 0.08) * np.cos(grade_z * 0.07)
    cor1, cor2 = np.array(cfg.COR_GRAMA_1), np.array(cfg.COR_GRAMA_2)
    cores = cor1 * mistura[..., None] + cor2 * (1 - mistura[..., None])
    acostamento = np.clip(1.0 - (distancias - 9.0) / 6.0, 0.0, 1.0)[..., None]
    cores = cores * (1 - 0.25 * acostamento)

    vertices = np.dstack([grade_x, alturas, grade_z, normais, cores]).reshape(-1, 9).astype(np.float32)

    linhas, colunas = grade_x.shape
    i, j = np.meshgrid(np.arange(linhas - 1), np.arange(colunas - 1), indexing="ij")
    a = (i * colunas + j).ravel()
    b = a + 1
    c = a + colunas
    d = c + 1
    indices = np.column_stack([a, c, b, b, c, d]).ravel().astype(np.uint32)
    return vertices, indices


def gerar_arvore_modelo():
    tronco = criar_cilindro(0.35, 2.4, 8, [cfg.COR_TRONCO], cfg.COR_TRONCO)
    copa_baixa = criar_cone(2.2, 3.6, 10, cfg.COR_COPA_1, base_y=1.8)
    copa_alta = criar_cone(1.6, 3.0, 10, cfg.COR_COPA_2, base_y=3.8)
    return combinar([tronco, copa_baixa, copa_alta])


def gerar_arvores(pista):
    gerador = np.random.default_rng(cfg.SEMENTE_CENARIO)
    minimo = pista.centros.min(axis=0) - cfg.MARGEM_TERRENO * 0.8
    maximo = pista.centros.max(axis=0) + cfg.MARGEM_TERRENO * 0.8

    candidatos = cfg.QUANTIDADE_ARVORES * 3
    xs = gerador.uniform(minimo[0], maximo[0], candidatos).astype(np.float32)
    zs = gerador.uniform(minimo[2], maximo[2], candidatos).astype(np.float32)
    alturas, distancias = pista.altura_terreno_vetorizada(xs, zs)
    validos = np.nonzero(distancias > cfg.DISTANCIA_MINIMA_ARVORE)[0][:cfg.QUANTIDADE_ARVORES]

    modelo = gerar_arvore_modelo()
    pecas = []
    for k in validos:
        escala = gerador.uniform(0.8, 1.6)
        matriz = (matriz_translacao(xs[k], alturas[k] - 0.2, zs[k])
                  @ matriz_rotacao_y(gerador.uniform(0, 2 * math.pi))
                  @ matriz_escala(escala, escala * gerador.uniform(0.85, 1.25), escala))
        pecas.append(transformar(*modelo, matriz))
    return combinar(pecas)


def gerar_portico(pista):
    """Pórtico sobre a linha de largada, orientado pela tangente da pista na amostra 0."""
    largura_vao = cfg.LARGURA_PISTA + 2 * cfg.LARGURA_ZEBRA + 2.0
    altura = 7.0
    pecas = [
        criar_caixa(0.6, altura, 0.6, cfg.COR_PORTICO, centro=(largura_vao / 2, altura / 2, 0)),
        criar_caixa(0.6, altura, 0.6, cfg.COR_PORTICO, centro=(-largura_vao / 2, altura / 2, 0)),
        criar_caixa(largura_vao + 0.6, 1.4, 0.5, cfg.COR_PORTICO, centro=(0, altura - 0.7, 0)),
        criar_caixa(largura_vao - 1.0, 0.5, 0.56, cfg.COR_FAIXA_PORTICO, centro=(0, altura - 0.7, 0)),
    ]
    centro, tangente = pista.centros[0], pista.tangentes[0]
    matriz = matriz_translacao(*centro) @ matriz_rotacao_y(math.atan2(tangente[0], tangente[2]))
    return transformar(*combinar(pecas), matriz)


class Cenario:
    def __init__(self, pista):
        self.malha = Malha(*combinar([gerar_terreno(pista), gerar_arvores(pista), gerar_portico(pista)]))

    def desenhar(self):
        self.malha.desenhar()
