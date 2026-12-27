# Tiger Campo

App Android de inspeção offline. Python define a tela de inspeção, o checklist,
a validação e o cálculo da aceleração. O adaptador Java cria os controles
nativos, desenha a curva, recebe eventos do Android e gerencia histórico e SQLite.
O botão **Zoom e câmera** abre o painel Python do PyMTiger com suporte a gestos
e prévia da câmera. A câmera é opcional e não grava fotos.

## Personalizar em Python

Em `src/main/python/campo.py`, a função `montar(ui)` define a ordem dos
cartões, textos, entradas e botões. Preserve os campos `ativo` e `nota`,
a lista e o monitor. As ações disponíveis são `zerar`, `camera` e `salvar`.
Em `ui.monitor(sinal, "Aguardando sensor", 90, 68, 20.0)`, os três números
indicam a quantidade de amostras (2 a 4096), a altura em dp e o limite
superior mínimo da escala em m/s². A escala cresce com o pico.

`Monitor.leitura(x, y, z)` retorna o valor para o gráfico, o pico para
o histórico e o texto da tela. Cada instância de
`pymtiger.mobile.motion.Accelerometer` mantém seu próprio pico.

Edite `src/main/python/campo.py` e recompile o APK. Cada par de
`Checklist` define o rótulo de uma caixa e o cabeçalho no CSV.
O formulário, a contagem em tempo real, a lista de pendências e a exportação
usam a mesma ordem. São aceitos de 1 a 31 itens.

Para manter o histórico, preserve as posições e o significado dos itens.
O banco grava um bit por posição, começando no bit menos significativo.
Acrescentar itens ao final os deixa pendentes nos registros antigos.
Remover ou reordenar itens exige migrar o histórico antes da atualização.

`validar(nome, nota, bits)` retorna uma mensagem no campo de equipamento
ou uma string vazia para permitir a gravação. `resumo(bits)` recebe os
itens marcados e fornece o texto da contagem na coleta e no histórico.
Teste as regras no computador com
`python -m unittest discover -s tests -p test_mobile_checklist.py`.

## Compilar

Na raiz do repositório, use JDK 21, Gradle 8.7 e Android SDK 34.

Com Gradle no PATH e ANDROID_HOME configurado, escolha o pacote pela CLI.

```powershell
python -m pymtiger build apk --campo --abi arm64-v8a
python -m pymtiger build apk --campo --abi x86_64
python -m pymtiger build apk --campo
python -m pymtiger build aab --campo
```

Cada comando imprime o caminho do pacote. Use o universal (sem `--abi`)
em caso de dúvida. O AAB inclui as duas arquiteturas. Use `--offline`
com as dependências em cache. A opção `--release` exige a chave externa
descrita no [roteiro](../../../docs/roteiro-mobile.md) e verifica a assinatura
com apksigner dos Build Tools 34.0.0 para APK ou jarsigner para AAB.

Para compilar o APK universal diretamente pelo Gradle e instalar via ADB, use

```powershell
gradle -p exemplos/mobile/android -Pcampo assembleDebug
adb install -r exemplos/mobile/android/build/campo/outputs/apk/debug/PyMTigerMobile-debug.apk
```

O pacote org.pymtiger.campo instala ao lado do demo. Sem -Pcampo, a compilação
continua gerando o demo. O APK de teste aceita Android 7 ou superior em
arm64-v8a ou x86_64. Para instalar sem ADB, transfira o APK e abra no celular.

## Teste no aparelho

1. Em modo avião, abra **Inspeção**. Apoie o aparelho e toque em **Zerar pico**.
   O gráfico mostra a magnitude da aceleração com gravidade, em m/s².
   Mova o celular devagar e observe a curva. O pico é o maior valor desde o
   início da coleta ou o último reset. Sem sensor, o formulário continua disponível.
2. Informe um equipamento, marque dois itens, escreva uma observação e gire a tela.
   Confira os campos e salve. O item desmarcado deve aparecer como pendência.
3. Crie outra inspeção com todos os itens marcados. Feche e reabra o app.
   No histórico, **Só pendentes** deve ocultar a segunda inspeção.
4. Use **Exportar tudo** e escolha um destino no aparelho. Confira as duas
   linhas no CSV separado por ponto e vírgula. A exportação inclui todo o histórico.
5. Em **Zoom e câmera**, teste a pinça e negue a permissão. Confira o painel.
   Libere a câmera, abra a prévia e retorne ao formulário.

Os dados ficam no armazenamento privado do aplicativo. Exporte antes de
desinstalar. A leitura é demonstrativa e não certifica o estado do equipamento.
