"""Shaders GLSL (OpenGL 3.3 core) e utilitários para enviar uniforms.

- Mundo: cada vértice traz posição, normal, cor e, quando há textura, UV. O vertex
  shader aplica projeção * visão * modelo; o fragment shader calcula o modelo de
  iluminação de Phong da Aula 26 (ambiente + difusa + especular) para uma luz
  direcional, duas luzes spot e até 8 luzes pontuais, com sombra por shadow mapping,
  e mistura o resultado com a cor do horizonte conforme a distância (neblina linear).
- HUD: um retângulo que cobre a tela inteira, texturizado com a imagem 2D do
  painel (texto), desenhado por cima da cena com transparência.
"""

import numpy as np
from OpenGL.GL import (GL_FRAGMENT_SHADER, GL_TRUE, GL_VERTEX_SHADER, glGetUniformLocation,
                       glUniform1f, glUniform1i, glUniform3f, glUniform3fv, glUniformMatrix4fv)
from OpenGL.GL.shaders import compileProgram, compileShader

from ..configuracoes import MATERIAIS

VERTEX_SHADER_MUNDO = """
#version 330 core
layout (location = 0) in vec3 aPos;
layout (location = 1) in vec3 aNormal;
layout (location = 2) in vec3 aCor;
layout (location = 3) in vec2 aUV;

uniform mat4 modelo;
uniform mat4 visao;
uniform mat4 projecao;

out vec3 posicaoMundo;
out vec3 normalMundo;
out vec3 cor;
out float distanciaCamera;
out vec2 uv;

void main() {
    vec4 posMundo = modelo * vec4(aPos, 1.0);
    vec4 posCamera = visao * posMundo;

    posicaoMundo = posMundo.xyz;
    // Matriz normal: inversa transposta da parte 3x3 do modelo
    normalMundo = mat3(transpose(inverse(modelo))) * aNormal;
    cor = aCor;
    uv = aUV;
    distanciaCamera = length(posCamera.xyz);

    gl_Position = projecao * posCamera;
}
"""

FRAGMENT_SHADER_MUNDO = """
#version 330 core
#define MAX_POSTES 8
in vec3 posicaoMundo;
in vec3 normalMundo;
in vec3 cor;
in float distanciaCamera;
in vec2 uv;
out vec4 FragColor;

// Material (equivalente ao glMaterialfv da Aula 26). A cor do vértice é a cor-base do objeto:
// Ka = ka * cor e Kd = kd * cor; a refletância especular Ks é branca.
struct Material {
    float ka;          // GL_AMBIENT
    float kd;          // GL_DIFFUSE
    float ks;          // GL_SPECULAR
    float brilho;      // GL_SHININESS: expoente n do termo especular
    float emissao;     // GL_EMISSION: luz própria (lâmpadas, faróis, lanternas)
};

// Luz direcional: o sol ou a lua (só a direção importa; raios paralelos)
struct LuzDirecional {
    vec3 direcao;      // direção PARA a luz
    vec3 ambiente;     // La
    vec3 difusa;       // Ld
    vec3 especular;    // Ls
};

// Luz spot: refletor do pórtico e faróis (GL_SPOT_DIRECTION, GL_SPOT_CUTOFF, GL_SPOT_EXPONENT)
struct LuzSpot {
    vec3 posicao;
    vec3 direcao;
    vec3 cor;          // Ld = Ls = cor * intensidade
    float intensidade;
    float corte;       // ângulo de abertura, em graus, a partir do eixo do cone
    float expoente;    // concentração do feixe no centro
    float kc, kl, kq;  // atenuação 1 / (kc + kl d + kq d²)
};

uniform Material material;
uniform LuzDirecional sol;
uniform LuzSpot spots[2];          // 0 = refletor do pórtico, 1 = faróis do carro
uniform vec3 postes[MAX_POSTES];   // luzes pontuais: posição de cada lâmpada
uniform int quantidadePostes;
uniform vec3 corPostes;
uniform float intensidadePostes;
uniform vec3 atenuacaoPostes;      // (kc, kl, kq)

uniform vec3 posicaoCamera;
uniform sampler2D texturaMaterial;
uniform int usarTextura;
uniform sampler2D mapaSombra;
uniform mat4 luzVP;
uniform float forcaSombra;         // 0 = céu encoberto (sem sombra), 1 = sombra cheia
uniform vec3 corNeblina;
uniform float neblinaInicio;
uniform float neblinaFim;

// Shadow mapping: compara a profundidade do ponto vista pela luz com a gravada no mapa.
// A média de 3x3 amostras vizinhas suaviza a borda (sombra suave).
float sombra(vec3 N, vec3 L) {
    vec4 clip = luzVP * vec4(posicaoMundo, 1);
    vec3 p = clip.xyz / clip.w * 0.5 + 0.5;
    if (any(lessThan(p, vec3(0.0))) || any(greaterThan(p, vec3(1.0)))) return 0.0;
    float bias = max(0.0003, 0.0011 * (1.0 - dot(N, L)));
    vec2 texel = 1.0 / vec2(textureSize(mapaSombra, 0));
    float total = 0.0;
    for (int x = -1; x <= 1; ++x)
        for (int y = -1; y <= 1; ++y)
            total += p.z - bias > texture(mapaSombra, p.xy + vec2(x, y) * texel).r ? 1.0 : 0.0;
    return total / 9.0;
}

// Parcelas difusa e especular do modelo de Phong para uma luz:
//   Kd Ld max(0, N.L) + Ks Ls max(0, R.V)^n
vec3 phong(vec3 base, vec3 N, vec3 L, vec3 V, vec3 Ld, vec3 Ls) {
    float difusa = max(dot(N, L), 0.0);
    float especular = 0.0;
    if (difusa > 0.0) {
        vec3 R = reflect(-L, N);
        especular = pow(max(dot(R, V), 0.0), material.brilho);
    }
    return material.kd * base * Ld * difusa + material.ks * Ls * especular;
}

float atenuacao(float d, float kc, float kl, float kq) {
    return 1.0 / (kc + kl * d + kq * d * d);
}

vec3 luzSpot(LuzSpot luz, vec3 base, vec3 N, vec3 V) {
    if (luz.intensidade <= 0.0) return vec3(0.0);
    vec3 raio = luz.posicao - posicaoMundo;
    float d = length(raio);
    vec3 L = raio / d;
    float cosseno = dot(-L, normalize(luz.direcao));
    if (cosseno < cos(radians(luz.corte))) return vec3(0.0);   // fora do cone
    float fator = pow(cosseno, luz.expoente) * atenuacao(d, luz.kc, luz.kl, luz.kq);
    vec3 intensidade = luz.cor * luz.intensidade;
    return fator * phong(base, N, L, V, intensidade, intensidade);
}

void main() {
    vec3 N = normalize(normalMundo);
    vec3 V = normalize(posicaoCamera - posicaoMundo);
    vec3 base = cor;
    if (usarTextura != 0) base *= texture(texturaMaterial, uv).rgb;   // cor vinda da imagem

    // Luz direcional: I = Ka La + (1 - sombra) [Kd Ld max(0, N.L) + Ks Ls max(0, R.V)^n]
    vec3 L = normalize(sol.direcao);
    float iluminado = 1.0 - forcaSombra * sombra(N, L);
    vec3 I = material.ka * base * sol.ambiente + iluminado * phong(base, N, L, V, sol.difusa, sol.especular);

    // Refletores (spots)
    for (int i = 0; i < 2; ++i)
        I += luzSpot(spots[i], base, N, V);

    // Postes: luzes pontuais com atenuação
    vec3 intensidadePoste = corPostes * intensidadePostes;
    for (int i = 0; i < quantidadePostes; ++i) {
        vec3 raio = postes[i] - posicaoMundo;
        float d = length(raio);
        I += atenuacao(d, atenuacaoPostes.x, atenuacaoPostes.y, atenuacaoPostes.z)
           * phong(base, N, raio / d, V, intensidadePoste, intensidadePoste);
    }

    I += material.emissao * base;

    // Neblina linear: mistura com a cor do horizonte conforme a distância
    float fatorNeblina = clamp((distanciaCamera - neblinaInicio) / (neblinaFim - neblinaInicio), 0.0, 1.0);
    FragColor = vec4(mix(I, corNeblina, fatorNeblina), 1.0);
}
"""

VERTEX_SHADER_HUD = """
#version 330 core
layout (location = 0) in vec2 aPos;
layout (location = 1) in vec2 aTexCord;
out vec2 TexCord;
void main() {
    gl_Position = vec4(aPos, 0.0, 1.0);
    TexCord = aTexCord;
}
"""

FRAGMENT_SHADER_HUD = """
#version 330 core
in vec2 TexCord;
out vec4 FragColor;
uniform sampler2D texturaHud;
void main() {
    FragColor = texture(texturaHud, TexCord);
}
"""


def criar_programa(fonte_vertex, fonte_fragment):
    return compileProgram(
        compileShader(fonte_vertex, GL_VERTEX_SHADER),
        compileShader(fonte_fragment, GL_FRAGMENT_SHADER),
        validate=False,  # Os VAOs são vinculados durante o desenho.
    )


class Programa:
    """Envolve um programa de shader e guarda em cache a localização de cada uniform."""

    def __init__(self, fonte_vertex, fonte_fragment):
        self.id = criar_programa(fonte_vertex, fonte_fragment)
        self._locais = {}

    def _local(self, nome):
        if nome not in self._locais:
            self._locais[nome] = glGetUniformLocation(self.id, nome)
        return self._locais[nome]

    def matriz(self, nome, m):
        # GL_TRUE: o numpy guarda linha-maior e o GLSL espera coluna-maior, então transpomos no envio
        glUniformMatrix4fv(self._local(nome), 1, GL_TRUE, np.ascontiguousarray(m, dtype=np.float32))

    def vec3(self, nome, v):
        glUniform3f(self._local(nome), float(v[0]), float(v[1]), float(v[2]))

    def float(self, nome, valor):
        glUniform1f(self._local(nome), float(valor))

    def inteiro(self, nome, valor):
        glUniform1i(self._local(nome), int(valor))

    def material(self, nome, emissao=0.0):
        """Envia as propriedades de um material de configuracoes.MATERIAIS (como o glMaterialfv)."""
        m = MATERIAIS[nome]
        self.float('material.ka', m['ka'])
        self.float('material.kd', m['kd'])
        self.float('material.ks', m['ks'])
        self.float('material.brilho', m['n'])
        self.float('material.emissao', emissao)

    def spot(self, indice, posicao, direcao, parametros, intensidade):
        """Configura uma luz spot do vetor `spots` (como o glLightfv de GL_LIGHTi)."""
        nome = f'spots[{indice}].'
        self.vec3(nome + 'posicao', posicao)
        self.vec3(nome + 'direcao', direcao)
        self.vec3(nome + 'cor', parametros['cor'])
        self.float(nome + 'intensidade', intensidade)
        self.float(nome + 'corte', parametros['corte'])
        self.float(nome + 'expoente', parametros['expoente'])
        for chave in ('kc', 'kl', 'kq'):
            self.float(nome + chave, parametros[chave])

    def vetores3(self, nome, valores):
        valores = np.ascontiguousarray(valores, dtype=np.float32).reshape(-1, 3)
        if len(valores):
            glUniform3fv(self._local(nome), len(valores), valores)

