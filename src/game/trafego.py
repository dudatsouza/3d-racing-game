"""Pilotos rivais: seguem a pista na própria faixa, reduzem nas curvas e freiam
quando há um carro à frente. Também separa as colisões entre caixas orientadas."""

import math

import numpy as np

from .. import configuracoes as cfg
from .carro import ModeloCarro, matriz_pose
from ..graphics.matematica3d import direcao_frente

DISTANCIA_PARADA = 9.0
DISTANCIA_REDUCAO = 22.0


class CarroTrafego:
    def __init__(self, pista, s_inicial, faixa, modelo, nome='', cor=(1, 1, 1)):
        self.pista = pista
        self.nome = nome
        self.cor = cor
        self.ritmo = 1.0                # multiplicador do clima (chuva e noite deixam os rivais mais lentos)
        self.s_inicial = s_inicial
        self.lateral = faixa * cfg.DESLOCAMENTO_FAIXA
        self.velocidade_alvo = cfg.VELOCIDADE_TRAFEGO_DIREITA if faixa > 0 else cfg.VELOCIDADE_TRAFEGO_ESQUERDA
        self.velocidade_alvo *= 1.4
        self.modelo = modelo
        self.reiniciar()

    def reiniciar(self):
        self.s = self.s_inicial         # posição ao longo da pista, em amostras
        self.velocidade = 0.0
        self.giro_rodas = 0.0
        self.atingido = False
        self.freando = False
        self.chegada = None             # tempo de prova em que cruzou a linha pela última vez
        self._atualizar_pose()

    def _atualizar_pose(self):
        self.posicao, tangente = self.pista.ponto_ao_longo(self.s, self.lateral)
        self.angulo_direcao = math.atan2(tangente[0], tangente[2])
        self.arfagem = math.asin(float(np.clip(tangente[1], -1, 1)))

    def distancia_a_frente(self, posicao):
        """(distância à frente, distância lateral) de um ponto no referencial deste carro."""
        rel = posicao - self.posicao
        frente = direcao_frente(self.angulo_direcao)
        longitudinal = rel[0] * frente[0] + rel[2] * frente[2]
        lateral = rel[0] * -frente[2] + rel[2] * frente[0]
        return longitudinal, lateral

    def atualizar(self, dt, obstaculos):
        fator = 1.0
        for posicao in obstaculos:
            longitudinal, lateral = self.distancia_a_frente(posicao)
            if 0.0 < longitudinal < DISTANCIA_REDUCAO and abs(lateral) < cfg.LARGURA_CARRO * 1.2:
                fator = min(fator, max(0.0, (longitudinal - DISTANCIA_PARADA) / (DISTANCIA_REDUCAO - DISTANCIA_PARADA)))
        _, frente = self.pista.ponto_ao_longo(self.s, self.lateral)
        _, frente_adiante = self.pista.ponto_ao_longo(self.s + 22 / self.pista.espacamento, self.lateral)
        curva = float(np.linalg.norm(frente - frente_adiante))
        alvo = self.velocidade_alvo * self.ritmo * min(fator, 1 / (1 + 2.6 * curva))
        self.freando = alvo < self.velocidade - .15
        self.velocidade += float(np.clip(alvo - self.velocidade, -8 * dt, 3 * dt))

        self.s += self.velocidade * dt / self.pista.espacamento
        self.giro_rodas += self.velocidade * dt / cfg.RAIO_RODA
        self._atualizar_pose()

    def quadro(self):
        pose = matriz_pose(self.posicao, self.angulo_direcao, self.arfagem)
        return self.modelo, pose, self.giro_rodas, 0.0, self.posicao.copy(), self.freando


def carregar_trafego(pista):
    grid = ((8, -1, (.13, .67, .43)), (16, 1, (.72, .35, .84)))
    return [CarroTrafego(pista, 2 + metros / pista.espacamento, faixa, ModeloCarro(cor), nome, cor)
            for (metros, faixa, cor), nome in zip(grid, cfg.NOMES_RIVAIS)]


def atualizar_trafego(lista_trafego, carro, dt):
    for veiculo in lista_trafego:
        obstaculos = [carro.posicao] + [outro.posicao for outro in lista_trafego if outro is not veiculo]
        veiculo.atualizar(dt, obstaculos)


def verificar_colisoes(carro, lista_trafego):
    """Separa as caixas orientadas dos carros no plano XZ."""
    houve_colisao = False
    frente_carro = carro.frente
    lado_carro = np.array([-frente_carro[2], 0, frente_carro[0]])
    for veiculo in lista_trafego:
        rel = carro.posicao - veiculo.posicao
        if np.hypot(rel[0], rel[2]) > cfg.DISTANCIA_REARME_COLISAO:
            veiculo.atingido = False
            continue
        frente = direcao_frente(veiculo.angulo_direcao)
        lado = np.array([-frente[2], 0, frente[0]])
        menor = float('inf')
        normal = frente
        for eixo in (frente, lado, frente_carro, lado_carro):
            distancia = float(rel @ eixo)
            largura = (abs(lado @ eixo) + abs(lado_carro @ eixo)) * cfg.LARGURA_CARRO / 2
            comprimento = (abs(frente @ eixo) + abs(frente_carro @ eixo)) * cfg.COMPRIMENTO_CARRO / 2
            penetracao = largura + comprimento - abs(distancia)
            if penetracao <= 0:
                break
            if penetracao < menor:
                menor, normal = penetracao, eixo * math.copysign(1, distancia)
        else:
            carro.posicao += normal * menor
            if not veiculo.atingido:
                carro.velocidade *= cfg.FATOR_PENALIDADE_COLISAO
                carro.velocidade_lateral *= .35
                veiculo.atingido = True
                houve_colisao = True
    return houve_colisao
