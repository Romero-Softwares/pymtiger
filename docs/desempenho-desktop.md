# Desempenho da interface Windows

Para medir uma sessão no PowerShell, execute na raiz do projeto.

```powershell
$env:PYMTIGER_FPS = "1"
.venv\Scripts\python.exe -m exemplos.interface.exemplo_slides
```

Ao fechar a janela, o terminal mostra a média de pintura em milissegundos
(`paint_ms`). A partir de dois quadros distintos, também mostra `fps` e os
percentis `p50`, `p95` e `p99` do intervalo entre apresentações em ms.
O histórico guarda até 600 amostras. Pausas entre interações reduzem o FPS
médio. Para comparar duas versões, repita o mesmo percurso e tamanho de janela.
Janelas com monitor próprio continuam usando esse monitor.

Para ativar OpenCL, defina `$env:PYMTIGER_GPU = "1"` antes de iniciar o
aplicativo. A geração de gradientes diagonais e radiais usa a GPU a partir
de 4.096 pixels. Na ausência de suporte, a biblioteca usa a CPU.
Pode haver diferenças de arredondamento entre os dois caminhos.
Defina as variáveis como `"0"` para desativar as opções.

O cache de gradientes guarda até oito imagens de até 4 MiB cada.
O fundo estático da janela usa um cache separado que depende da região,
do DPI e dos comandos de desenho. Vidro, reflexo e bloom exigem o conteúdo
ao redor da região modificada e mantêm a pintura integral.

Na CPU, a composição de camadas bidimensionais, como sombras desfocadas,
reutiliza o resultado quando os pixels de fundo e da camada, o recorte,
a escala, a opacidade e o raio coincidem. O cache mantém até 16 entradas
de até 768 KiB cada (12 MiB de pixels no total, além das estruturas Python).
Camadas maiores, sem escala, recorte ou cantos arredondados na composição,
podem ocupar até oito entradas por desenho. A divisão em faixas horizontais
permite recalcular apenas as faixas cujo conteúdo ou fundo mudou. Se as
faixas não couberem, a composição segue sem cache. Regiões visíveis menores
que 4.096 pixels e fontes de uma linha ou coluna também ficam de fora.

Na galeria (`python -m exemplos.mobile.galeria`), a sombra de 806 × 264
pixels da página Estudos ocupa quatro faixas a 96 DPI. Para medir só a
pintura, use `draw_region` com um bitmap de 840 × 660, CPU, um quadro de
aquecimento e nove séries de três pinturas do mesmo quadro. Essa medição
exclui a atualização do layout e a apresentação na janela.

Círculos e elipses com raio vertical de até 128 pixels físicos compartilham
um cache separado de 32 máscaras de cobertura. A cor e o fundo são aplicados
a cada pintura. Mudanças de posição, raios ou tamanho do destino exigem uma
máscara correspondente.

Polígonos e traços pequenos usam dois caches de 64 máscaras cada. Ambos
aceitam até 32 pontos. Para o preenchimento, a altura em linhas multiplicada
pelo número de vértices deve ser de até 512. Para os traços, a espessura
máxima é de 8 pixels e o retângulo com as margens deve caber em 2.048 pixels.
O cache específico de segmentos horizontais e verticais continua prioritário.
A cor e o fundo podem variar sem invalidar as máscaras. A espessura e o
tracejado fazem parte da chave dos traços.

### Ícones 3D durante a interação

O desenho padrão reutiliza até 128 conjuntos de comandos de relevo. A chave
inclui nome, traços, posição, tamanho e cor. A borda é desenhada à parte.
Ícones com mais de 256 pontos e subclasses de Drawing seguem o caminho direto.

Na galeria desktop de 840 × 660, a mediana de nove execuções alternadas
para 300 movimentos em x = 210 e y de 100 a 399 caiu de 197,32 ms para
73,38 ms. O relógio da animação avançou 8 ms por evento. Os comandos e
as regiões de repintura coincidiram nos 300 eventos. A medição inclui
mouse_move e damage, sem rasterização nem apresentação na janela.

## Rotação da cena no Windows

Em cenas interativas, a biblioteca reutiliza o fundo até o primeiro
SceneView interativo, incluindo a sombra do controle. Efeitos dinâmicos
anteriores têm prioridade. A chave inclui comandos, região, tamanho e DPI.
O vidro guarda até quatro desfoques com a margem de amostragem, limitados
a 4 MiB de pixels no total.

Na Galeria de 840 × 660 a 120 DPI, cinco rotações de 3 graus fora da
tela produziram hashes BGRA idênticos aos anteriores no modo padrão.
A média dos três quadros intermediários caiu de 439,5 para 120,8 ms.
O primeiro quadro ainda exige compor o fundo. O último foi instrumentado
com cProfile e ficou fora da média.

Na janela nativa, 14 movimentos simulados de 3 pixels lógicos produziram
194,6 ms de pintura média e 3,82 FPS no modo padrão. Com fast_polygons
ativado, foram 13,8 ms e 40,06 FPS. O script desativou TrackMouseEvent
durante o ensaio para evitar interferência do cursor físico. Os FPS
incluem o intervalo entre os movimentos. O modo rápido continua opcional
e usa outro método de rasterização.

## Transição de slides no formulário

No Windows, execute `python -m tools.benchmark_slides` na raiz do projeto.
O teste usa a Galeria de 840 × 660 e um relógio controlado. Compara 17
quadros por eixo em 96 e 120 DPI e falha se um quadro se repetir ou se
algum pixel externo ao slide mudar. A mediana exclui a abertura e mede
a atualização e a pintura fora da tela. Ela não mede os FPS da janela.

O `SlidesView` preserva a duração definida em `Slides`. Com `interval=0`,
cliques, gestos e setas continuam animados. O deslocamento começa ao
soltar o botão do mouse. A duração zero e a preferência por movimento
reduzido mantêm a troca imediata.

Na Galeria a 120 DPI, com duração de 550 ms, a janela Win32 exibiu 16
posições distintas após um clique simulado e 21 após um arraste simulado.
O total varia com o computador e a carga durante a pintura.
