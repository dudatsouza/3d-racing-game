"""Cenário estático: terreno, árvores, pórtico de largada e postes de luz.

O terreno é uma superfície gerada por deslocamento vertical y = f(x, z) (Aula 22): perto
da pista acompanha o asfalto e, longe dela, vira colinas formadas por somas de senos e
cossenos, como em z = A sin(kx x) cos(ky y).

Tudo é montado uma única vez na CPU e enviado à GPU como uma só malha (as árvores
são cópias transformadas de uma árvore-modelo), então o cenário inteiro custa
uma chamada de desenho por quadro.
"""

import math

import numpy as np

from .. import configuracoes as cfg
from ..graphics.malha import ConstrutorMalha, Malha, combinar, criar_caixa, criar_cilindro, criar_cone, transformar
from ..graphics.matematica3d import matriz_escala, matriz_rotacao_y, matriz_translacao


def gerar_terreno(pista):
    """Grade regular em XZ; a altura de cada vértice vem de pista.altura_terreno_vetorizada.
    As coordenadas UV são a própria posição em XZ dividida pelo tamanho de um ladrilho."""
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

    # A cor da grama vem da imagem (grama.jpg). A cor do vértice só "tinge" a textura:
    # um padrão suave de claro/escuro quebra a repetição, e o chão escurece perto da pista.
    mistura = 0.5 + 0.5 * np.sin(grade_x * 0.08) * np.cos(grade_z * 0.07)
    brilho = 0.86 + 0.24 * mistura
    acostamento = np.clip(1.0 - (distancias - 9.0) / 6.0, 0.0, 1.0)
    cores = np.repeat((brilho * (1 - 0.25 * acostamento))[..., None], 3, axis=-1)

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
        vertices, indices = transformar(*modelo, matriz)
        vertices[:, 6:9] *= gerador.uniform(.76, 1.10)
        pecas.append((vertices, indices))
    return combinar(pecas)


def gerar_portico(pista):
    """Pórtico sobre a linha de largada, orientado pela tangente da pista na amostra 0."""
    largura_vao = cfg.LARGURA_PISTA + 2 * cfg.LARGURA_ZEBRA + 2.0
    altura = 7.0
    pecas = [
        criar_caixa(0.6, altura, 0.6, cfg.COR_PORTICO, centro=(largura_vao / 2, altura / 2, 0)),
        criar_caixa(0.6, altura, 0.6, cfg.COR_PORTICO, centro=(-largura_vao / 2, altura / 2, 0)),
        criar_caixa(largura_vao + 0.6, 1.4, 0.5, cfg.COR_PORTICO, centro=(0, altura - 0.7, 0)),
        criar_caixa(1.15, .22, .45, (1.0, .94, .65), centro=(0, altura - 1.5, .15)),
        criar_caixa(largura_vao - 1.0, 0.5, 0.56, cfg.COR_FAIXA_PORTICO, centro=(0, altura - 0.7, 0)),
    ]
    centro, tangente = pista.centros[0], pista.tangentes[0]
    matriz = matriz_translacao(*centro) @ matriz_rotacao_y(math.atan2(tangente[0], tangente[2]))
    return transformar(*combinar(pecas), matriz)


def gerar_infraestrutura(pista):
    pecas = []
    borda = cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA
    metal = (0.48, 0.52, 0.55)
    # Trechos descontínuos de proteção deixam acessos às áreas de escape.
    rail = ConstrutorMalha()
    for lado in (-1, 1):
        for i in range(0, pista.quantidade, 3):
            j = min(i + 3, pista.quantidade)
            if not pista.tem_guard_rail(i):
                continue
            a, b = pista._ponto(i, lado * (borda + 2), 0.75), pista._ponto(j % pista.quantidade, lado * (borda + 2), 0.75)
            subida = np.array([0, .27, 0])
            rail.adicionar_quad(a, b, b + subida, a + subida, pista.direitas[i] * -lado, metal)
            pecas.append(criar_caixa(.13, 1.4, .13, metal, centro=(a[0], a[1] - .5, a[2])))
    pecas.append(rail.gerar())

    for numero, metros in ((150, 150), (100, 100), (50, 50)):
        ponto, frente = pista.ponto_ao_longo((180 - metros) / pista.espacamento, borda + 1.5)
        transformacao = matriz_translacao(*ponto) @ matriz_rotacao_y(math.atan2(frente[0], frente[2]))
        placa = criar_caixa(1.2, .65, .12, (.90, .89, .79), (0, 1.65, 0))
        poste = criar_caixa(.09, 1.55, .09, metal, (0, .78, 0))
        pecas.append(transformar(*combinar([placa, poste, *digitos_placa(str(numero))]), transformacao))

    base, frente = pista.ponto_ao_longo(10, -borda - 8)
    matriz = matriz_translacao(*base) @ matriz_rotacao_y(math.atan2(frente[0], frente[2]))
    boxes = [criar_caixa(8, 3.3, 6, (.36, .40, .42), (0, 1.35, z)) for z in (-7, 0, 7)]
    boxes += [criar_caixa(.12, 2.4, 4.8, (.12, .16, .17), (4.04, 1.15, z)) for z in (-7, 0, 7)]
    boxes.append(criar_caixa(8.5, .25, 20, (.76, .28, .12), (0, 3.1, 0)))
    pecas.append(transformar(*combinar(boxes), matriz))

    base, frente = pista.ponto_ao_longo(18, borda + 10)
    matriz = matriz_translacao(*base) @ matriz_rotacao_y(math.atan2(frente[0], frente[2]))
    degraus = [criar_caixa(1.2, .6 * (i + 1), 14, (.32, .46, .49),
                           (i * 1.15, .3 * (i + 1), 0)) for i in range(6)]
    pecas.append(transformar(*combinar(degraus), matriz))
    return combinar(pecas)


def gerar_postes(pista):
    """Postes de luz alternando os lados da pista, só onde há guard-rail (fora das áreas
    de escape). Devolve a estrutura, as lâmpadas (desenhadas à parte, com emissão) e a
    posição de cada lâmpada, usada como luz pontual no shader."""
    borda = cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA
    estrutura, lampadas, luzes = [], [], []
    metal = (0.30, 0.33, 0.36)
    for k, i in enumerate(range(cfg.ESPACO_POSTES // 2, pista.quantidade, cfg.ESPACO_POSTES)):
        if not pista.tem_guard_rail(i):
            continue
        lado = 1 if k % 2 == 0 else -1
        base, frente = pista.ponto_ao_longo(i, lado * (borda + 3.2))
        # Depois de Ry(direção da pista), o +X local aponta para a ESQUERDA da pista. A reflexão
        # em X (escala -1) só é necessária nos postes da esquerda, para o braço apontar para dentro.
        matriz = (matriz_translacao(*base) @ matriz_rotacao_y(math.atan2(frente[0], frente[2]))
                  @ matriz_escala(lado, 1, 1))
        h = cfg.ALTURA_POSTE
        pecas = [criar_caixa(.22, h, .22, metal, (0, h / 2 - .3, 0)),
                 criar_caixa(4.3, .16, .18, metal, (2.05, h - .25, 0)),
                 criar_caixa(.12, 1.3, .12, metal, (.55, h - .85, 0))]       # mão-francesa
        estrutura.append(transformar(*combinar(pecas), matriz))
        # A lâmpada fica sobre a faixa externa da pista, voltada para o asfalto
        lampadas.append(transformar(*criar_caixa(1.0, .14, .46, (1.0, .86, .62), (3.75, h - .38, 0)), matriz))
        luzes.append((matriz @ np.array([3.75, h - .6, 0, 1]))[:3])
    return combinar(estrutura), combinar(lampadas), np.array(luzes, dtype=np.float32)


def digitos_placa(texto):
    segmentos = [(0, .21, .13, .035), (0, 0, .13, .035), (0, -.21, .13, .035),
                 (-.075, .105, .035, .19), (.075, .105, .035, .19),
                 (-.075, -.105, .035, .19), (.075, -.105, .035, .19)]
    digitos = {'0': (0, 2, 3, 4, 5, 6), '1': (4, 6), '5': (0, 1, 2, 3, 6)}
    return [criar_caixa(w, h, .016, (.045, .05, .05),
                       ((len(texto) - 1 - 2 * i) * .13 - x, 1.65 + y, -.066))
            for i, digito in enumerate(texto)
            for x, y, w, h in (segmentos[k] for k in digitos[digito])]


class Cenario:
    def __init__(self, pista):
        vertices, indices = gerar_terreno(pista)
        self.terreno = Malha(np.column_stack((vertices, vertices[:, (0, 2)] / 4.0)), indices)
        estrutura, lampadas, self.luzes_postes = gerar_postes(pista)
        self.malha = Malha(*combinar([gerar_arvores(pista), gerar_portico(pista),
                                      gerar_infraestrutura(pista), estrutura]))
        self.lampadas = Malha(*lampadas)

    def desenhar(self, programa=None, emissao_lampadas=0.0):
        self.malha.desenhar()
        if programa is not None:
            programa.material('cenario', emissao=emissao_lampadas)
        self.lampadas.desenhar()
        if programa is not None:
            programa.material('cenario')

    def postes_proximos(self, ponto, quantidade):
        """As `quantidade` lâmpadas mais próximas de um ponto (iluminação por quadro)."""
        if len(self.luzes_postes) <= quantidade:
            return self.luzes_postes
        d2 = np.sum((self.luzes_postes - ponto) ** 2, axis=1)
        return self.luzes_postes[np.argpartition(d2, quantidade)[:quantidade]]
