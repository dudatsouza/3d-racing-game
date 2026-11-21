"""Gera as imagens de textura usadas pelo jogo em assets/texturas/.

Este script não faz parte do jogo: ele "pinta" as imagens uma vez, como se fossem feitas
num editor de imagens, e as salva em disco. Em tempo de execução o jogo apenas lê esses
arquivos com o Pillow e os mapeia sobre as superfícies 3D por coordenadas UV (Aulas 16/17).

Imagens geradas:
- asfalto.jpg e grama.jpg: texturas que se repetem sem emenda (as bordas opostas se encaixam);
- ceu_*.jpg: um panorama do céu inteiro para cada condição de corrida, em projeção
  equirretangular (coluna = longitude, linha = latitude), aplicado numa esfera paramétrica.
  O sol (ou a lua) é pintado na mesma direção da luz principal usada na iluminação.

Uso, na raiz do projeto:
    .venv/bin/python -m src.gerar_texturas
"""

from pathlib import Path

import numpy as np
from PIL import Image

from . import configuracoes as cfg

DESTINO = Path(__file__).resolve().parents[1] / cfg.PASTA_TEXTURAS


# --- Ruído de valor (value noise) somado em oitavas ---

def _hash(ix, iy, periodo=None):
    if periodo is not None:                       # repete a cada `periodo` células: sem emendas
        ix, iy = ix % periodo, iy % periodo
    return np.modf(np.sin(ix * 127.1 + iy * 311.7) * 43758.5453)[0] % 1.0


def ruido(x, y, periodo=None):
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, periodo), _hash(ix + 1, iy, periodo)
    c, d = _hash(ix, iy + 1, periodo), _hash(ix + 1, iy + 1, periodo)
    return (a + (b - a) * ux) * (1 - uy) + (c + (d - c) * ux) * uy


def oitavas(x, y, quantidade=5, periodo=None):
    soma, amplitude, total = 0.0, 0.5, 0.0
    for k in range(quantidade):
        escala = 2 ** k
        soma = soma + amplitude * ruido(x * escala, y * escala, None if periodo is None else periodo * escala)
        total += amplitude
        amplitude *= 0.5
    return soma / total


def grade(tamanho, celulas):
    y, x = np.mgrid[0:tamanho, 0:tamanho] / tamanho * celulas
    return x, y


def salvar(nome, rgb):
    DESTINO.mkdir(parents=True, exist_ok=True)
    imagem = Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8), 'RGB')
    imagem.save(DESTINO / nome, quality=90)
    print('gerada', DESTINO / nome, imagem.size)


# --- Texturas de superfície ---

def gerar_asfalto(tamanho=512):
    x, y = grade(tamanho, 8)
    manchas = oitavas(x, y, 5, periodo=8)                   # variação larga do pavimento
    x2, y2 = grade(tamanho, 256)
    graos = ruido(x2, y2, periodo=256)                      # brita miúda (2 pixels por grão)
    claro = (graos > .9) * (graos - .9) * 1.3               # pedrinhas claras
    escuro = (graos < .08) * (.08 - graos) * 1.6            # poros escuros
    fino = ruido(x2 * 2, y2 * 2, periodo=512)               # granulado geral
    tom = .30 + .07 * (manchas - .5) + .035 * (fino - .5) + claro - escuro
    rgb = np.dstack([tom, tom, tom * 1.08])
    salvar('asfalto.jpg', rgb)


def gerar_grama(tamanho=512):
    x, y = grade(tamanho, 6)
    tufos = oitavas(x, y, 5, periodo=6)                     # manchas claras e escuras
    x2, y2 = grade(tamanho, 96)
    folhas = oitavas(x2, y2 * 2.5, 3, periodo=96)           # fios esticados numa direção
    seco = np.clip((oitavas(x + 3.7, y + 1.3, 4, periodo=6) - .62) * 3, 0, 1)
    verde = np.array([.20, .53, .21])
    amarelado = np.array([.42, .55, .22])
    base = verde * (1 - seco[..., None] * .7) + amarelado * (seco[..., None] * .7)
    rgb = base * (.78 + .38 * tufos[..., None]) * (.84 + .32 * folhas[..., None])
    salvar('grama.jpg', rgb)


# --- Panoramas do céu ---

def _suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gerar_ceu(clima, largura=2048, altura=1024, semente=0):
    linha, coluna = np.mgrid[0:altura, 0:largura]
    # Mesma parametrização da esfera do jogo: latitude de -90° a 90°, longitude de 0 a 360°
    latitude = np.pi * ((1 - (linha + .5) / altura) - .5)
    longitude = 2 * np.pi * (coluna + .5) / largura
    d = np.dstack([np.cos(latitude) * np.sin(longitude), np.sin(latitude), np.cos(latitude) * np.cos(longitude)])
    h = d[..., 1]

    horizonte, zenite = np.array(clima['horizonte']), np.array(clima['zenite'])
    cor = horizonte + (zenite - horizonte) * _suave(-.02, .5, h)[..., None]

    luz = np.array(clima['direcao_luz'], dtype=float)
    luz /= np.linalg.norm(luz)
    s = np.clip(d @ luz, 0, 1)
    cor_luz = np.array(clima['cor_luz'])
    cor = cor + cor_luz * clima['halo'] * (.35 * s ** 8 + .65 * s ** 90)[..., None]

    if clima['estrelas']:
        rng = np.random.default_rng(semente + 11)
        quantidade = 2600
        lin = rng.integers(0, altura // 2, quantidade)
        col = rng.integers(0, largura, quantidade)
        manter = rng.random(quantidade) < np.cos(np.pi * ((1 - (lin + .5) / altura) - .5))
        brilho = rng.uniform(.35, 1.0, quantidade)
        estrelas = np.zeros((altura, largura))
        np.maximum.at(estrelas, (lin[manter], col[manter]), brilho[manter])
        vizinhos = (np.roll(estrelas, 1, 0) + np.roll(estrelas, -1, 0)
                    + np.roll(estrelas, 1, 1) + np.roll(estrelas, -1, 1)) * .25
        estrelas = (estrelas + vizinhos) * _suave(0, .25, h)
        cor = cor + np.array([.9, .93, 1.0]) * estrelas[..., None]

    if clima['disco']:
        disco = _suave(1 - clima['disco'], 1 - clima['disco'] * .6, s)
        cor = cor + (cor_luz * 1.15 - cor) * disco[..., None]

    if clima['nuvens']:
        acima = np.maximum(h, 0)
        px = d[..., 0] / (acima + .12) * 1.4
        pz = d[..., 2] / (acima + .12) * 1.4
        densidade = _suave(.62 - .32 * clima['nuvens'], .95, oitavas(px + semente, pz, 5))
        borda = _suave(0, .18, h)
        tom = np.array(clima['cor_nuvens']) * (.82 + .25 * oitavas(px * 2 + 7, pz * 2, 5))[..., None]
        mistura = (densidade * borda * min(1.0, clima['nuvens'] * 1.4))[..., None]
        cor = cor + (tom - cor) * mistura

    salvar(clima['ceu'], cor)


if __name__ == '__main__':
    gerar_asfalto()
    gerar_grama()
    for i, clima in enumerate(cfg.CLIMAS):
        gerar_ceu(clima, semente=i)
