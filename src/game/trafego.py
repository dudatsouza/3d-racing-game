"""Tráfego: carros 3D que andam devagar ao longo da pista, cada um na sua faixa.
Sem IA de corrida — só obstáculos para desviar. Um carro de tráfego para se houver
alguém (jogador ou outro carro) logo à frente na mesma faixa.
"""

import math

import numpy as np

from .. import configuracoes as cfg
from .carro import ModeloCarro, matriz_pose
from ..graphics.matematica3d import direcao_frente

DISTANCIA_PARADA = 9.0
DISTANCIA_REDUCAO = 22.0


class CarroTrafego:
    def __init__(self, pista, fracao_volta, faixa, modelo):
        self.pista = pista
        self.s_inicial = fracao_volta * pista.quantidade
        self.lateral = faixa * cfg.DESLOCAMENTO_FAIXA
        self.velocidade_alvo = cfg.VELOCIDADE_TRAFEGO_DIREITA if faixa > 0 else cfg.VELOCIDADE_TRAFEGO_ESQUERDA
        self.modelo = modelo
        self.reiniciar()

    def reiniciar(self):
        self.s = self.s_inicial         # posição ao longo da pista, em amostras
        self.velocidade = self.velocidade_alvo
        self.giro_rodas = 0.0
        self.atingido = False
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
        self.velocidade = self.velocidade_alvo * fator

        self.s += self.velocidade * dt / self.pista.espacamento
        self.giro_rodas += self.velocidade * dt / cfg.RAIO_RODA
        self._atualizar_pose()

    def desenhar(self, programa):
        self.modelo.desenhar(programa, matriz_pose(self.posicao, self.angulo_direcao, self.arfagem),
                             self.giro_rodas)


def carregar_trafego(pista):
    modelos = [ModeloCarro(cor) for cor in cfg.CORES_CARROS_TRAFEGO]
    return [CarroTrafego(pista, fracao, faixa, modelos[i % len(modelos)])
            for i, (fracao, faixa) in enumerate(cfg.POSICOES_TRAFEGO)]


def atualizar_trafego(lista_trafego, carro, dt):
    for veiculo in lista_trafego:
        obstaculos = [carro.posicao] + [outro.posicao for outro in lista_trafego if outro is not veiculo]
        veiculo.atualizar(dt, obstaculos)


def verificar_colisoes(carro, lista_trafego):
    """Teste de caixa orientada no plano XZ: o jogador é levado para o referencial do
    carro de tráfego e comparado com as dimensões somadas dos dois carros."""
    houve_colisao = False
    for veiculo in lista_trafego:
        longitudinal, lateral = veiculo.distancia_a_frente(carro.posicao)
        if abs(lateral) < cfg.LARGURA_CARRO and abs(longitudinal) < cfg.COMPRIMENTO_CARRO:
            if not veiculo.atingido:
                carro.velocidade *= cfg.FATOR_PENALIDADE_COLISAO
                veiculo.atingido = True
                houve_colisao = True
            # Separa os carros pelo eixo de menor penetração para não atravessarem um ao outro
            frente = direcao_frente(veiculo.angulo_direcao)
            direita = np.array([-frente[2], 0.0, frente[0]], dtype=np.float32)
            penetracao_lateral = cfg.LARGURA_CARRO - abs(lateral)
            penetracao_longitudinal = cfg.COMPRIMENTO_CARRO - abs(longitudinal)
            if penetracao_lateral < penetracao_longitudinal:
                carro.posicao += direita * penetracao_lateral * math.copysign(1.0, lateral)
            else:
                carro.posicao += frente * penetracao_longitudinal * math.copysign(1.0, longitudinal)
        elif math.hypot(longitudinal, lateral) > cfg.DISTANCIA_REARME_COLISAO:
            veiculo.atingido = False
    return houve_colisao
