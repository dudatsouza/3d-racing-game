"""Câmera 3D com três modos, todos montados com matriz_lookat:

- PERSEGUICAO: atrás e acima do carro. Só o ângulo da câmera segue o do carro com atraso
  suave (interpolação exponencial), então a distância ao carro não varia com a velocidade.
- CAPO: na frente do carro, na altura do capô (primeira pessoa).
- AEREA: bem alta, olhando o carro de cima.
"""

import math

import numpy as np

from .. import configuracoes as cfg
from ..graphics.matematica3d import direcao_frente, matriz_lookat

MODOS = ("PERSEGUICAO", "CAPO", "AEREA")
NOMES_MODOS = {"PERSEGUICAO": "Perseguição", "CAPO": "Capô", "AEREA": "Aérea"}
CIMA = np.array([0.0, 1.0, 0.0], dtype=np.float32)


class Camera:
    def __init__(self):
        self.modo = 0
        self.olho = None
        self.alvo = None
        self.angulo = None      # ângulo suavizado da câmera de perseguição

    @property
    def nome_modo(self):
        return MODOS[self.modo]

    @property
    def nome_exibicao(self):
        return NOMES_MODOS[self.nome_modo]

    def proximo_modo(self):
        self.modo = (self.modo + 1) % len(MODOS)
        self.olho = None  # reposiciona sem transição
        self.angulo = None

    def _desejado(self, carro):
        p, f = carro.posicao, carro.frente
        if self.nome_modo == "PERSEGUICAO":
            f = direcao_frente(self.angulo)
            olho = p - f * cfg.DISTANCIA_CAMERA_ATRAS + CIMA * cfg.ALTURA_CAMERA_PERSEGUICAO
            adiante, _ = carro.pista.ponto_ao_longo(
                carro.consulta.indice + 12.0 / carro.pista.espacamento, 0)
            alvo = (p + f * 7.0) * .84 + adiante * .16 + CIMA * 1.1
        elif self.nome_modo == "CAPO":
            inclinacao = np.array([0.0, math.sin(carro.arfagem), 0.0], dtype=np.float32)
            olho = p + f * .45 + CIMA * 1.43
            alvo = olho + (f + inclinacao) * 10.0
        else:
            olho = p - f * cfg.DISTANCIA_CAMERA_AEREA + CIMA * cfg.ALTURA_CAMERA_AEREA
            alvo = p + f * 10.0
        return olho.astype(np.float32), alvo.astype(np.float32)

    def atualizar(self, carro, dt):
        fator = 1.0 - math.exp(-dt * cfg.SUAVIZACAO_CAMERA)
        if self.angulo is None or self.olho is None:
            self.angulo = carro.angulo_direcao
        else:
            diferenca = math.atan2(math.sin(carro.angulo_direcao - self.angulo),
                                   math.cos(carro.angulo_direcao - self.angulo))
            self.angulo += diferenca * fator

        olho, alvo = self._desejado(carro)
        if self.olho is None or self.nome_modo != "AEREA":
            self.olho, self.alvo = olho, alvo
        else:
            self.olho = self.olho + (olho - self.olho) * fator
            self.alvo = self.alvo + (alvo - self.alvo) * fator

        # Não deixa a câmera entrar no chão (em descidas/lombadas)
        if self.nome_modo == "PERSEGUICAO":
            consulta = carro.pista.consultar(self.olho[0], self.olho[2], carro.consulta.indice)
            chao = carro.pista.altura_chao(consulta, self.olho[0], self.olho[2])
            self.olho[1] = max(self.olho[1], chao + 1.0)

    def matriz_visao(self):
        return matriz_lookat(self.olho, self.alvo, CIMA)
