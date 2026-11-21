"""Pista 3D: circuito fechado definido por uma curva paramétrica (Aula 21).

1. Os pontos (x, altura, z) de configuracoes.py são ligados por trechos de Bézier
   cúbica (polinômios de Bernstein), com tangentes de Hermite calculadas pelos vizinhos,
   de modo que a curva passa por todos os pontos e fecha o circuito.
2. A curva é reamostrada por comprimento de arco, gerando N pontos igualmente
   espaçados (centros), cada um com seu referencial local: tangente (frente),
   direita e normal (cima da pista).
3. A malha 3D é uma superfície gerada por deslocamento ("sweeping", Aula 22): a seção
   transversal (zebra | asfalto | zebra) é varrida ao longo desses referenciais.

A mesma amostragem serve para física: achar onde o carro está na pista, a
altura do asfalto, o deslocamento lateral e o progresso da volta.
"""

from dataclasses import dataclass

import numpy as np

from .. import configuracoes as cfg
from ..graphics.matematica3d import normalizar
from ..graphics.malha import ConstrutorMalha, Malha
from ..graphics.superficies import curva_bezier


def controles_do_trecho(p0, p1, p2, p3):
    """Pontos de controle da Bézier cúbica que liga p1 a p2.

    A curva passa pelos pontos da pista (interpolação), e a tangente em cada ponto é dada
    pelos vizinhos, como na forma de Hermite: T1 = (p2 - p0) / 2 e T2 = (p3 - p1) / 2.
    Na Bézier, a tangente nas pontas é 3 (B1 - B0) e 3 (B3 - B2); daí B1 = p1 + T1 / 3 e
    B2 = p2 - T2 / 3. Juntando os trechos, a pista fica fechada e suave (tangente contínua)."""
    return [p1, p1 + (p2 - p0) / 6.0, p2 - (p3 - p1) / 6.0, p2]


def amostrar_curva_fechada(pontos_controle, amostras_por_trecho):
    """Encadeia uma Bézier cúbica entre cada par de pontos consecutivos (o último volta ao
    primeiro) e amostra cada trecho em t ∈ [0, 1) com os polinômios de Bernstein."""
    pontos = np.asarray(pontos_controle, dtype=np.float64)
    n = len(pontos)
    t = np.linspace(0.0, 1.0, amostras_por_trecho, endpoint=False)[:, None]
    densos = []
    for i in range(n):
        p0, p1, p2, p3 = pontos[(i - 1) % n], pontos[i], pontos[(i + 1) % n], pontos[(i + 2) % n]
        densos.append(curva_bezier(controles_do_trecho(p0, p1, p2, p3), t))
    return np.vstack(densos)


def reamostrar_por_comprimento(pontos, espacamento):
    """Redistribui os pontos de uma polilinha fechada para ficarem a distâncias iguais."""
    fechado = np.vstack([pontos, pontos[:1]])
    comprimentos = np.linalg.norm(np.diff(fechado, axis=0), axis=1)
    acumulado = np.concatenate([[0.0], np.cumsum(comprimentos)])
    total = acumulado[-1]
    quantidade = int(round(total / espacamento))
    alvos = np.arange(quantidade) * (total / quantidade)
    resultado = np.column_stack([np.interp(alvos, acumulado, fechado[:, eixo]) for eixo in range(3)])
    return resultado, total


def suavizar(valor):
    """Smoothstep 0..1."""
    valor = np.clip(valor, 0.0, 1.0)
    return valor * valor * (3 - 2 * valor)


def relevo_natural(x, z):
    """Colinas suaves do terreno longe da pista (soma de senoides)."""
    return (5.0 * np.sin(x * 0.012 + 0.5) * np.cos(z * 0.010)
            + 2.5 * np.sin(x * 0.029) * np.sin(z * 0.033 + 1.3)
            + 1.2 * np.cos((x + z) * 0.05))


@dataclass
class ConsultaPista:
    indice: int            # amostra da pista mais próxima
    lateral: float         # deslocamento para a direita (+) ou esquerda (-) do centro, em metros
    altura_pista: float    # altura do asfalto naquele ponto
    distancia: float       # distância horizontal até o centro


class Pista:
    def __init__(self, pontos=cfg.PONTOS_CONTROLE_PISTA):
        densos = amostrar_curva_fechada(pontos, cfg.AMOSTRAS_POR_TRECHO_SPLINE)
        centros, self.comprimento = reamostrar_por_comprimento(densos, cfg.ESPACAMENTO_AMOSTRAS)
        self.centros = centros.astype(np.float32)
        self.quantidade = len(self.centros)
        self.espacamento = self.comprimento / self.quantidade

        # Referencial local em cada amostra (diferença central, com volta ao início)
        tangentes = np.roll(self.centros, -1, axis=0) - np.roll(self.centros, 1, axis=0)
        self.tangentes = tangentes / np.linalg.norm(tangentes, axis=1, keepdims=True)
        direitas = np.column_stack([-self.tangentes[:, 2], np.zeros(self.quantidade), self.tangentes[:, 0]])
        self.direitas = (direitas / np.linalg.norm(direitas, axis=1, keepdims=True)).astype(np.float32)
        normais = np.cross(self.direitas, self.tangentes)
        self.normais = (normais / np.linalg.norm(normais, axis=1, keepdims=True)).astype(np.float32)

        geometria, asfalto = self._gerar_geometria()
        self.malha = Malha(*geometria)
        self.asfalto = Malha(*asfalto)

    def tem_guard_rail(self, indice):
        return (indice // 30) % 4 != 3

    # --- Consultas usadas pela física ---

    def consultar(self, x, z, indice_dica=None):
        """Encontra a amostra mais próxima de (x, z). Com `indice_dica`, busca só na vizinhança
        (o carro anda pouco entre um quadro e outro), o que é bem mais barato."""
        if indice_dica is None:
            indices = np.arange(self.quantidade)
        else:
            indices = (indice_dica + np.arange(-cfg.RAIO_BUSCA_AMOSTRAS, cfg.RAIO_BUSCA_AMOSTRAS + 1)) % self.quantidade
        candidatos = self.centros[indices]
        d2 = (candidatos[:, 0] - x) ** 2 + (candidatos[:, 2] - z) ** 2
        k = int(np.argmin(d2))
        i = int(indices[k])

        centro = self.centros[i]
        dx, dz = x - centro[0], z - centro[2]
        lateral = dx * self.direitas[i, 0] + dz * self.direitas[i, 2]

        tangente_h = normalizar((self.tangentes[i, 0], 0.0, self.tangentes[i, 2]))
        longitudinal = dx * tangente_h[0] + dz * tangente_h[2]
        vizinho = (i + 1) % self.quantidade if longitudinal >= 0 else (i - 1) % self.quantidade
        fracao = min(1.0, abs(longitudinal) / self.espacamento)
        altura = centro[1] + (self.centros[vizinho, 1] - centro[1]) * fracao

        return ConsultaPista(i, float(lateral), float(altura), float(np.sqrt(d2[k])))

    def altura_chao(self, consulta, x, z):
        """Altura do chão sob o ponto: asfalto dentro da pista, terreno fora dela."""
        if abs(consulta.lateral) <= cfg.LARGURA_PISTA / 2 + cfg.LARGURA_ZEBRA:
            return consulta.altura_pista
        peso = float(suavizar((consulta.distancia - cfg.DISTANCIA_PLANA_TERRENO)
                              / (cfg.DISTANCIA_TRANSICAO_TERRENO - cfg.DISTANCIA_PLANA_TERRENO)))
        perto = consulta.altura_pista - cfg.AFUNDAMENTO_TERRENO
        return perto * (1 - peso) + float(relevo_natural(x, z)) * peso

    def amostra_mais_proxima_vetorizada(self, xs, zs, tamanho_bloco=4000):
        """Para muitos pontos de uma vez (terreno, árvores): distância e altura da pista mais próxima."""
        distancias = np.empty(len(xs), dtype=np.float32)
        alturas = np.empty(len(xs), dtype=np.float32)
        cx, cz, cy = self.centros[:, 0], self.centros[:, 2], self.centros[:, 1]
        for inicio in range(0, len(xs), tamanho_bloco):
            bx = xs[inicio:inicio + tamanho_bloco, None]
            bz = zs[inicio:inicio + tamanho_bloco, None]
            d2 = (bx - cx) ** 2 + (bz - cz) ** 2
            k = np.argmin(d2, axis=1)
            distancias[inicio:inicio + tamanho_bloco] = np.sqrt(d2[np.arange(len(k)), k])
            alturas[inicio:inicio + tamanho_bloco] = cy[k]
        return distancias, alturas

    def altura_terreno_vetorizada(self, xs, zs):
        distancias, alturas_pista = self.amostra_mais_proxima_vetorizada(xs, zs)
        peso = suavizar((distancias - cfg.DISTANCIA_PLANA_TERRENO)
                        / (cfg.DISTANCIA_TRANSICAO_TERRENO - cfg.DISTANCIA_PLANA_TERRENO))
        perto = alturas_pista - cfg.AFUNDAMENTO_TERRENO
        return perto * (1 - peso) + relevo_natural(xs, zs) * peso, distancias

    def ponto_ao_longo(self, s, lateral):
        """Posição e tangente num parâmetro contínuo s (em amostras) e deslocamento lateral."""
        s = s % self.quantidade
        i = int(s)
        j = (i + 1) % self.quantidade
        f = s - i
        centro = self.centros[i] * (1 - f) + self.centros[j] * f
        direita = self.direitas[i] * (1 - f) + self.direitas[j] * f
        tangente = normalizar(self.tangentes[i] * (1 - f) + self.tangentes[j] * f)
        return centro + direita * lateral, tangente

    # --- Geometria ---

    def _ponto(self, i, lateral, elevacao=0.0):
        return tuple(self.centros[i] + self.direitas[i] * lateral + self.normais[i] * elevacao)

    def _faixa(self, construtor, i, j, lat0, lat1, cor, elevacao=0.0):
        """Quad entre as seções i e j, de lat0 a lat1 (metros a partir do centro)."""
        construtor.adicionar_quad_normais(
            (self._ponto(i, lat0, elevacao), self._ponto(j, lat0, elevacao),
             self._ponto(j, lat1, elevacao), self._ponto(i, lat1, elevacao)),
            (self.normais[i], self.normais[j], self.normais[j], self.normais[i]),
            cor,
        )

    def _gerar_geometria(self):
        c = ConstrutorMalha()
        asfalto = ConstrutorMalha()
        uvs = []
        repeticoes = max(1, round(self.comprimento / 5))
        meia = cfg.LARGURA_PISTA / 2
        borda = meia + cfg.LARGURA_ZEBRA

        for i in range(self.quantidade):
            j = (i + 1) % self.quantidade

            par_zebra = (i // cfg.AMOSTRAS_POR_LISTRA_ZEBRA) % 2 == 0
            cor_zebra = cfg.COR_ZEBRA_1 if par_zebra else cfg.COR_ZEBRA_2

            self._faixa(c, i, j, -borda, -meia, cor_zebra)
            self._faixa(asfalto, i, j, -meia, meia, (1.0, 1.0, 1.0))    # cor vem de asfalto.jpg
            v0, v1 = i * repeticoes / self.quantidade, (i + 1) * repeticoes / self.quantidade
            uvs.extend(((0, v0), (0, v1), (3, v1), (3, v0)))
            self._faixa(c, i, j, meia, borda, cor_zebra)
            if not self.tem_guard_rail(i):
                cascalho = (0.53, 0.45, 0.34) if i % 2 else (0.58, 0.51, 0.41)
                for lado in (-1, 1):
                    lat0, lat1 = sorted((lado * borda, lado * (borda + 6)))
                    self._faixa(c, i, j, lat0, lat1, cascalho, -cfg.AFUNDAMENTO_TERRENO + .025)

            if (i // cfg.AMOSTRAS_POR_TRACO_CENTRAL) % 2 == 0:
                metade_faixa = cfg.LARGURA_FAIXA_CENTRAL / 2
                self._faixa(c, i, j, -metade_faixa, metade_faixa, cfg.COR_FAIXA_CENTRAL, cfg.ELEVACAO_PINTURA)

            # "Saia" vertical nas bordas: esconde o vão entre o asfalto e o terreno, que fica mais baixo
            for lado in (-borda, borda):
                topo_i, topo_j = self._ponto(i, lado), self._ponto(j, lado)
                base_i = (topo_i[0], topo_i[1] - 1.5, topo_i[2])
                base_j = (topo_j[0], topo_j[1] - 1.5, topo_j[2])
                normal = tuple(self.direitas[i] * np.sign(lado))
                c.adicionar_quad(base_i, base_j, topo_j, topo_i, normal, cfg.COR_ZEBRA_2 if par_zebra else cfg.COR_ASFALTO_2)

        self._gerar_linha_de_largada(c)
        vertices, indices = asfalto.gerar()
        return c.gerar(), (np.column_stack((vertices, uvs)), indices)

    def _gerar_linha_de_largada(self, c):
        """Quadriculado preto e branco atravessando a pista na amostra 0."""
        colunas = 10
        largura_celula = cfg.LARGURA_PISTA / colunas
        for linha in range(2):
            for coluna in range(colunas):
                lat0 = -cfg.LARGURA_PISTA / 2 + coluna * largura_celula
                lat1 = lat0 + largura_celula
                cor = cfg.COR_LARGADA_1 if (linha + coluna) % 2 == 0 else cfg.COR_LARGADA_2
                self._faixa(c, linha, linha + 1, lat0, lat1, cor, cfg.ELEVACAO_PINTURA)

    def desenhar(self):
        self.malha.desenhar()
