<a name="readme-topo"></a>

<h1 align='center'>
  Corrida 3D: um jogo de corrida em OpenGL moderno
</h1>

<div align='center'>

[![IDE][vscode-badge]][vscode-url]
[![Python][Python-badge]][Python-url]
[![OpenGL][opengl-badge]][opengl-url]
[![GLFW][glfw-badge]][glfw-url]

<b>
  Maria Eduarda Teixeira Souza<br>
  João Paulo da Cunha Faria<br>
</b>

<br>
Computação Gráfica <br>
Engenharia de Computação <br>
UFCIMG Campus V <br>
2026/2

</div>

<p align="center">
  <img src="./docs/imagens/corrida.png" alt="Corrida em andamento: carro vermelho na pista, com o painel de posição, o velocímetro e o minimapa" width="85%">
</p>

## Introdução

Este projeto é o trabalho final da disciplina de Computação Gráfica. É um jogo de corrida 3D feito do zero em **Python**, **GLFW** e **OpenGL 3.3 (perfil core)**, sem motor de jogo: a geometria, os shaders, a câmera, a física e o HUD foram escritos no próprio projeto.

O jogador escolhe a pista, a condição de corrida (dia, entardecer, chuva, noite ou noite chuvosa) e o carro, disputa de **1 a 8 voltas** contra **2 pilotos** controlados pelo computador e, ao final, vê a classificação, o tempo de cada volta, os recordes e um replay dos últimos segundos da prova.

O trabalho reúne os principais tópicos da disciplina:

1. modelagem de curvas e superfícies (Bézier, revolução, varredura e esfera paramétrica);
2. transformações geométricas e hierárquicas;
3. câmera e projeção em perspectiva;
4. iluminação de Phong com luz direcional, spot e pontual, materiais e sombras;
5. mapeamento de texturas, sistemas de partículas e composição alfa.

## 🎮 Como Jogar

<p align="center">
  <img src="./docs/imagens/menu.png" alt="Menu inicial com os seletores de pista, clima e carro, a ficha da pista e a ficha do carro" width="49%">
  <img src="./docs/imagens/resultado.png" alt="Tela de resultado com o tempo de cada volta" width="49%">
</p>

1. No **menu**, escolha a **pista**, o **clima**, o número de **voltas** (1, 2, 3, 5 ou 8) e o **carro** com **← / →** (ou clicando nas setas ‹ ›). Enquanto você escolhe:
   - a **ficha da pista**, à direita, mostra o traçado visto de cima, colorido pela altitude, com a linha de largada e o sentido da prova, além da extensão, do desnível e do seu recorde naquela condição;
   - a **ficha do carro**, embaixo, compara velocidade, aceleração, aderência e desempenho na terra;
   - a câmera gira devagar em volta do carro no grid, já com a luz e o clima escolhidos.
2. Selecione **Iniciar corrida**. As luzes de largada acendem uma a uma; segure **W** ou **↑** para largar acelerando no **VAI!**.
3. Complete as voltas. O painel mostra a posição, a volta, o tempo da volta, a melhor volta e a diferença no setor. A cada volta aparece o tempo dela, e avisos indicam quando você sai da pista ou anda na contramão.
4. Na chegada, veja a classificação com os rivais, o tempo de cada volta e se bateu um recorde. Depois, assista ao **replay** ou corra de novo.

Os menus funcionam pelo **teclado** (↑ ↓ para escolher, ← → para trocar, Enter para confirmar) e pelo **mouse**. A opção em foco fica destacada nos dois casos.

### Controles

| Tecla | Ação |
|---|---|
| W / ↑ | Acelerar |
| S / ↓ | Frear e dar ré |
| A / ← e D / → | Esterçar |
| Esc ou P | Pausar e continuar |
| R | Reiniciar a corrida |
| C | Trocar a câmera (perseguição, capô e aérea) |
| F | Ligar ou desligar os faróis |
| L | Ligar ou desligar o refletor do pórtico |
| M | Ligar ou desligar o som |
| F1 | Abrir a tela de controles |
| Enter | Confirmar a opção em foco |

> [!TIP]
> O jogo pausa sozinho se a janela perder o foco. No menu inicial, o primeiro **Esc** leva o foco até **Sair do jogo** e o segundo confirma. Assim ninguém fecha o jogo sem querer.

### Condições de corrida

<p align="center">
  <img src="./docs/imagens/climas.png" alt="O mesmo trecho da pista nas cinco condições: dia, entardecer, chuva, noite e noite chuvosa" width="100%">
</p>

| Condição | Visual | Efeito na corrida |
|---|---|---|
| Dia | sol alto, nuvens leves e sombras fortes | pista seca, aderência total |
| Entardecer | sol baixo e alaranjado, sombras longas | pista seca |
| Chuva | céu encoberto, neblina, gotas e asfalto molhado com reflexos | 20% menos aderência e spray d'água atrás dos pneus |
| Noite | céu estrelado, lua, faróis e postes iluminando a pista | rivais um pouco mais lentos |
| Noite chuvosa | escuro, molhado, só faróis e postes | a mais difícil: 24% menos aderência |

Seus melhores tempos ficam salvos no arquivo `recordes.json`, na raiz do projeto: a melhor volta por pista e condição, e o tempo de prova também pelo número de voltas.

### 🔊 Som

| Momento | O que se ouve |
|---|---|
| Menu | música própria em loop (Lá menor, 100 BPM; a bateria entra na segunda metade) sobre o ambiente do clima escolhido |
| Clima | **dia:** vento leve e pássaros cantando em lados diferentes · **entardecer:** vento, poucos pássaros e grilos · **chuva:** chuva, vento e trovões · **noite:** grilos e brisa · **noite chuvosa:** chuva forte, vento e trovões |
| Largada | vinheta de tensão crescente durante a contagem, um bipe a cada luz e um acorde com prato no **VAI!**; segurando W no grid, o motor ronca em ponto morto |
| Corrida | motor com 6 marchas (o tom cai a cada troca), pneus chiando ao derrapar ou frear forte, ronco do cascalho fora da pista, água espirrando na pista molhada e pancada nas batidas |
| Voltas | sino a cada volta completa e três toques na última volta |
| Chegada | fanfarra de vitória no 1º lugar ou uma frase curta no 2º e 3º; se houver recorde, um brilho logo depois; em seguida a música do menu volta |
| Interface | cliques ao navegar, trocar opções, confirmar, voltar e pausar |

A tecla **M** liga e desliga todo o som. Na pausa, o ambiente e a música ficam mais baixos.

### Pistas e carros

| Pista | Característica |
|---|---|
| Serra Alta | a mais longa, com subidas e descidas fortes |
| Vale do Sol | curta e plana, boa para aprender |
| Sete Curvas | sequência de curvas encadeadas |

| Carro | Visual | Pilotagem |
|---|---|---|
| GT Rubi | esportivo vermelho | equilibrado em tudo |
| Rali Cobalto | azul, mais alto e estreito | mais aderência nas curvas e bem mais rápido na terra, porém com menor velocidade máxima |
| Sprint Âmbar | laranja, mais baixo e largo | maior velocidade máxima e arrancada, mas a traseira escapa nas curvas |

## Principais Recursos

1. **Pista paramétrica.** Cada circuito é uma sequência fechada de curvas de Bézier cúbicas que passa por todos os pontos do traçado. Asfalto, zebras, faixa central, guard-rails, postes e terreno são gerados a partir dela.
2. **Física de pilotagem.** Modelo bicicleta para a direção, aderência que muda entre asfalto, zebra e grama, arrasto, suspensão simplificada e colisão entre caixas orientadas (teorema do eixo separador).
3. **Rivais.** Os outros pilotos seguem a pista, reduzem nas curvas, freiam quando há um carro à frente e andam mais devagar na chuva e à noite.
4. **Cinco condições de corrida.** Cada clima é só um conjunto de parâmetros em [`configuracoes.py`](./src/configuracoes.py): imagem do céu, neblina, direção e cor do sol ou da lua, intensidades de Phong, força da sombra, chuva, material da pista, luzes artificiais, aderência e ritmo dos rivais.
5. **Menus completos.** Navegação por teclado e mouse com foco destacado, escolha de pista, clima, voltas e carro, fichas da pista e do carro, luzes de largada, avisos de volta, contramão e fora da pista, classificação final e recordes salvos.
6. **HUD em alta resolução.** O painel é desenhado com Pillow em pontos lógicos e multiplicado pela escala do framebuffer, então fica nítido e com o mesmo tamanho em telas comuns e Retina.
7. **Som 100% sintetizado.** Nenhum arquivo de áudio: tudo é gerado com numpy e tocado em estéreo com `miniaudio` (veja [Som](#-som)).
8. **Tempestades.** Na chuva, relâmpagos clareiam a cena e o céu, e o trovão chega depois, com atraso e volume que dependem da distância do raio.

## 📚 O Projeto

O projeto foi desenvolvido em Python. O script [`run.sh`](./run.sh) prepara o ambiente e abre o jogo. O código está dividido assim:

| Pacote | Módulos | O que faz |
|---|---|---|
| Jogo | [`src/game/`](./src/game/) | janela, estados e telas, pilotagem, câmera, rivais e áudio |
| Mundo | [`src/world/`](./src/world/) | circuito, terreno, árvores, arquibancada, pórtico e postes de luz |
| Gráficos | [`src/graphics/`](./src/graphics/) | malhas, matemática 3D, shaders, céu, sombras, chuva, poeira e HUD |
| Configuração | [`src/configuracoes.py`](./src/configuracoes.py) | parâmetros da janela, da física, das pistas, dos carros, dos climas e das teclas |

Os arquivos estão organizados assim:

* 📁 **[`assets/texturas/`](./assets/texturas/)**: imagens mapeadas na cena (asfalto, grama e um céu para cada condição)
* 📁 **[`docs/`](./docs/)**
  * 📁 **[`imagens/`](./docs/imagens/)**: capturas de tela usadas neste README
* 📁 **[`src/`](./src/)**
  * 📁 **[`game/`](./src/game/)**
    * 📄 [`jogo.py`](./src/game/jogo.py): laço principal, telas, entrada (teclado e mouse) e passagens de renderização
    * 📄 [`carro.py`](./src/game/carro.py): modelo hierárquico do carro, capô em Bézier e física
    * 📄 [`camera.py`](./src/game/camera.py): câmeras de perseguição, capô e aérea
    * 📄 [`trafego.py`](./src/game/trafego.py): pilotos rivais e colisões
    * 📄 [`audio.py`](./src/game/audio.py): mixer estéreo em tempo real (motor, pneus, ambiente, música e efeitos)
    * 📄 [`sons.py`](./src/game/sons.py): síntese da música do menu, das vinhetas, dos trovões e dos sons de interface
  * 📁 **[`world/`](./src/world/)**
    * 📄 [`pista.py`](./src/world/pista.py): curva de Bézier do traçado, malha da pista por varredura e consulta de posição
    * 📄 [`cenario.py`](./src/world/cenario.py): terreno, árvores, infraestrutura e postes de luz
  * 📁 **[`graphics/`](./src/graphics/)**
    * 📄 [`shaders.py`](./src/graphics/shaders.py): shaders GLSL do mundo e do HUD
    * 📄 [`malha.py`](./src/graphics/malha.py): malhas indexadas (VAO/VBO/EBO), caixas, cilindros e cones
    * 📄 [`superficies.py`](./src/graphics/superficies.py): Bernstein, curva e superfície de Bézier, esfera e superfície de revolução
    * 📄 [`matematica3d.py`](./src/graphics/matematica3d.py): matrizes de transformação, `lookAt` e perspectiva
    * 📄 [`ambiente.py`](./src/graphics/ambiente.py): carregamento de texturas, mapa de sombras e céu
    * 📄 [`chuva.py`](./src/graphics/chuva.py): sistema de partículas da chuva
    * 📄 [`poeira.py`](./src/graphics/poeira.py): partículas de poeira e de spray d'água
    * 📄 [`hud.py`](./src/graphics/hud.py): menus, fichas da pista e do carro, painel da corrida e minimapa
  * 📄 [`configuracoes.py`](./src/configuracoes.py)
  * 📄 [`gerar_texturas.py`](./src/gerar_texturas.py): pinta as imagens de `assets/texturas/` (não roda durante o jogo)
  * 📄 [`main.py`](./src/main.py): ponto de entrada
* 📄 [`run.sh`](./run.sh)
* 📄 [`requirements.txt`](./requirements.txt)

## Conceitos de Computação Gráfica

O jogo foi conferido com os materiais da disciplina e segue a forma apresentada nas aulas. A tabela abaixo liga cada conceito à aula e ao código que o implementa.

| Conceito | Aula | Como aparece no jogo |
|---|---|---|
| Janela, contexto e entrada | 15 (GLFW) | [`jogo.py`](./src/game/jogo.py): `glfw.create_window`, contexto OpenGL 3.3 core e callbacks de teclado, mouse e foco |
| Shaders, VAO, VBO e EBO | 16 (Shaders) | [`shaders.py`](./src/graphics/shaders.py) e [`malha.py`](./src/graphics/malha.py): GLSL com `in`, `out` e `uniform`; atributos por `layout (location = n)` |
| Mapeamento de textura | 16 e 17 | [`ambiente.py`](./src/graphics/ambiente.py): imagem lida com Pillow, invertida na vertical, enviada com `glTexImage2D` e filtrada com mipmaps; asfalto, grama e céu usam coordenadas UV |
| Transformações em coordenadas homogêneas | 8 a 14 e 20 | [`matematica3d.py`](./src/graphics/matematica3d.py): translação, escala e rotações 4×4; reflexão (escala −1) nos postes da esquerda |
| Transformações hierárquicas e pivô | 20 e 23 | rodas: `modelo_carro @ T(roda) @ Ry(esterço) @ Rx(giro)`, o mesmo papel da pilha `glPushMatrix`/`glPopMatrix` |
| Projeção perspectiva | 18 | `matriz_perspectiva(fov, aspecto, perto, longe)` com a mesma matriz da aula; o mapa de sombras usa projeção ortográfica |
| Câmera virtual | 19 | `matriz_lookat` monta os vetores Right, Up e Forward; câmeras de perseguição, capô, aérea e a vitrine do menu |
| Curvas paramétricas | 21 | [`pista.py`](./src/world/pista.py): cada trecho do circuito é uma Bézier cúbica (polinômios de Bernstein) com tangentes de Hermite; a curva passa por todos os pontos |
| Superfície de Bézier | 22 | [`carro.py`](./src/game/carro.py): capô bicúbico, rede de 4×4 pontos de controle |
| Superfície de revolução | 22 | [`malha.py`](./src/graphics/malha.py): rodas, troncos e copas das árvores giram um perfil em torno do eixo Y |
| Superfície por deslocamento (varredura) | 22 | a seção da pista (zebra, asfalto, zebra) é varrida ao longo da curva |
| Superfície y = f(x, z) | 22 | [`cenario.py`](./src/world/cenario.py): terreno com colinas de senos e cossenos, plano perto da pista |
| Esfera paramétrica | 22 | [`ambiente.py`](./src/graphics/ambiente.py): o céu é uma esfera vista por dentro, com a imagem panorâmica de cada condição |
| Malha poligonal indexada e instanciamento | 23 | vértices + índices no EBO; as 320 árvores são cópias transformadas de uma árvore-modelo |
| Sistema de partículas | 25 | [`chuva.py`](./src/graphics/chuva.py) e [`poeira.py`](./src/graphics/poeira.py): emissor, tempo de vida, gravidade, vento e Euler semi-implícito; chuva desenhada como linhas |
| Modelo de iluminação de Phong | 26 | `I = Ka·La + Kd·Ld·max(0, N·L) + Ks·Ls·max(0, R·V)ⁿ`, calculado por pixel |
| Materiais | 26 | [`configuracoes.py`](./src/configuracoes.py): `MATERIAIS` com ka, kd, ks e n para grama, asfalto (seco e molhado), lataria, vidro e borracha |
| Fontes luminosas | 26 | direcional (sol ou lua), spot (refletor do pórtico e faróis, com ângulo de corte e expoente) e pontual (postes, com atenuação `1/(Kc + Kl·d + Kq·d²)`) |
| Sombras | 26 | shadow mapping em duas etapas; a média de 3×3 amostras do mapa suaviza a borda da sombra |
| Cores e canal alfa | 5 e 6 | cores RGB por objeto, HUD transparente e partículas com mistura alfa |

### O que vai além das aulas

Alguns recursos não aparecem nos slides e foram mantidos porque são pequenos e não trocam nenhuma técnica da disciplina por outra:

- **Pipeline programável em vez de `glLight`/`glMaterial`.** A aula 26 usa a iluminação do pipeline fixo, que não existe no OpenGL 3.3 *core*, o perfil exigido pelo macOS para usar shaders (aulas 16 e 17) e sombras. As mesmas equações e parâmetros (material, corte e expoente do spot, atenuação constante, linear e quadrática) foram escritos no fragment shader.
- **Neblina linear.** É o `GL_FOG` do pipeline fixo citado na aula 16, refeito no shader: a cor se mistura com a do horizonte conforme a distância.
- **Emissão.** Lâmpadas, faróis e lanternas usam a propriedade de emissão do material (o `GL_EMISSION` do `glMaterialfv`), que não está nos slides.
- **Antisserrilhamento (MSAA)** pedido à janela com `glfw.window_hint(glfw.SAMPLES, 4)`.
- **Imagens de textura feitas por script.** As imagens de `assets/texturas/` foram pintadas por [`gerar_texturas.py`](./src/gerar_texturas.py) com ruído, como se fossem feitas num editor. O ruído não roda no jogo: o jogo só lê os arquivos.
- **Física e som** (modelo bicicleta, colisão entre caixas orientadas, câmbio simulado e síntese de áudio) não são conteúdo de Computação Gráfica.

> [!NOTE]
> Na pista, a coordenada de textura longitudinal acompanha a distância percorrida e fecha com um número inteiro de repetições. Assim não aparece costura na linha de largada.

<p align="right">(<a href="#readme-topo">voltar ao topo</a>)</p>

## Instalando e Executando

É preciso ter o [Python](https://www.python.org/downloads/) 3.10 ou superior, o Bash e uma placa de vídeo com suporte a OpenGL 3.3.

1. Clone o repositório:
```console
git clone https://github.com/dudatsouza/3d-racing-game.git
cd 3d-racing-game
```

2. Rode o jogo. O script cria o ambiente `.venv` e instala as dependências sozinho na primeira execução e sempre que o `requirements.txt` mudar:
```console
./run.sh
```

3. (Opcional) Com o ambiente já criado, o jogo também abre direto pelo Python:
```console
.venv/bin/python -m src.main
```

4. (Opcional) Refaça as imagens de textura. Elas já estão em `assets/texturas/`; o script só é necessário se você mudar as cores do céu ou de algum clima em `configuracoes.py`:
```console
.venv/bin/python -m src.gerar_texturas
```

> [!TIP]
> Sem saída de áudio, o jogo roda normalmente, só que em silêncio. Se nenhuma das fontes configuradas existir no sistema, o HUD usa a fonte padrão do Pillow.

## Dependências

As principais bibliotecas são:

- **glfw:** janela, contexto OpenGL, teclado e mouse.
- **PyOpenGL:** chamadas da API OpenGL.
- **numpy:** vetores, matrizes, geração das malhas e síntese do som.
- **Pillow:** desenho do HUD e dos menus.
- **miniaudio:** saída de áudio estéreo em tempo real.

<p align="right">(<a href="#readme-topo">voltar ao topo</a>)</p>

## 🧪 Ambiente de Execução

O trabalho foi desenvolvido e testado no ambiente abaixo:

<div align='center'>

| *Hardware* | *Especificações* |
|:------------:|:-------------------:|
| *Laptop* | MacBook Air (M1, 2020) |
| *Processador* | Apple M1 |
| *Memória RAM* | 8 GB |
| *Sistema Operacional* | macOS 27 |
| *IDE* | Visual Studio Code |
| *Python* | 3.14 |
| *OpenGL* | 3.3 (perfil core) |

</div>

> [!IMPORTANT]
> No macOS, o OpenGL é oferecido só até a versão 4.1 e está marcado como obsoleto, mas continua funcionando. O jogo pede o perfil core 3.3 com *forward compatibility*, que é o exigido pelo sistema.

<p align="right">(<a href="#readme-topo">voltar ao topo</a>)</p>

## 📨 Contato

<div align="center">
  <br><br>
     <i>Maria Eduarda Teixeira Souza - Graduando - 8º Período de Engenharia de Computação @ UFCIMG</i>
  <br><br>

  [![Gmail][gmail-badge]][gmail-autor1]
  [![Linkedin][linkedin-badge]][linkedin-autor1]
  [![Telegram][telegram-badge]][telegram-autor1]

  <br><br>
     <i>João Paulo da Cunha Faria - Graduando - 8º Período de Engenharia de Computação @ UFCIMG</i>
  <br><br>

</div>

<p align="right">(<a href="#readme-topo">voltar ao topo</a>)</p>

## 📚 Referências

1. RODRIGO, R. **Computação Gráfica**: notas de aula (aulas 15 a 26 e Trabalho Final). Divinópolis: CEFET-MG, 2026.

2. RODRIGO, R. **computacao-grafica-python**: exemplos das aulas. Disponível em: <https://github.com/raulivan/computacao-grafica-python>. Acesso em: 21 nov. 2026.

3. BÉZIER, P. **Numerical Control**: Mathematics and Applications. London: John Wiley & Sons, 1972.

4. PHONG, B. T. Illumination for computer generated pictures. *Communications of the ACM*, v. 18, n. 6, p. 311-317, 1975.

5. WILLIAMS, L. Casting curved shadows on curved surfaces. *ACM SIGGRAPH Computer Graphics*, v. 12, n. 3, p. 270-274, 1978.

6. REEVES, W. T. Particle systems: a technique for modeling a class of fuzzy objects. *ACM Transactions on Graphics*, v. 2, n. 2, p. 91-108, 1983.

7. RAJAMANI, R. **Vehicle Dynamics and Control**. 2. ed. New York: Springer, 2012.

8. DE VRIES, J. **LearnOpenGL**. Disponível em: <https://learnopengl.com>. Acesso em: 21 nov. 2026.

9. GLFW. **GLFW Documentation**. Disponível em: <https://www.glfw.org/docs/latest/>. Acesso em: 21 nov. 2026.

[vscode-badge]: https://img.shields.io/badge/Visual%20Studio%20Code-0078d7.svg?style=for-the-badge&logo=visual-studio-code&logoColor=white
[vscode-url]: https://code.visualstudio.com/
[Python-badge]: https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white
[Python-url]: https://www.python.org/
[opengl-badge]: https://img.shields.io/badge/OpenGL_3.3-5586A4?style=for-the-badge&logo=opengl&logoColor=white
[opengl-url]: https://www.opengl.org/
[glfw-badge]: https://img.shields.io/badge/GLFW-14684F?style=for-the-badge
[glfw-url]: https://www.glfw.org/

[linkedin-autor1]: https://www.linkedin.com/in/dudatsouza/
[telegram-autor1]: https://t.me/dudat_18
[gmail-autor1]: mailto:dudateixeirasouza@gmail.com

[linkedin-badge]: https://img.shields.io/badge/-LinkedIn-0077B5?style=for-the-badge&logo=Linkedin&logoColor=white
[telegram-badge]: https://img.shields.io/badge/Telegram-2CA5E0?style=for-the-badge&logo=telegram&logoColor=white
[gmail-badge]: https://img.shields.io/badge/-Gmail-D14836?style=for-the-badge&logo=Gmail&logoColor=white
