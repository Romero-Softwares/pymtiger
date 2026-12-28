# Tiger Diagnóstico

Na raiz do repositório, com JDK 21, Gradle 8.7 e SDK Android 34, execute

```sh
gradle -p exemplos/mobile/android -Pdiagnostico assembleDebug
adb install -r exemplos/mobile/android/build/diagnostico/outputs/apk/debug/PyMTigerMobile-debug.apk
```

O pacote `org.pymtiger.diagnostico` é independente do Tiger Campo. A tela
usa AndroidHardware e HardwareIO diretamente, sem carregar CPython ou JNI.
Os resultados ficam na tela. A troca de aba descarta os campos preenchidos.

1. **Sensores** — movimente o celular e toque em Atualizar medições para comparar amostras.
2. **GPS** — conceda localização precisa e solicite uma posição ao ar livre. Confira data e precisão.
3. **Bluetooth** — pareie nos ajustes, selecione o dispositivo e confira o UUID RFCOMM. O padrão é SPP.
4. **BLE** — informe o endereço ou escolha um pareado. Os UUIDs iniciais consultam o nível de bateria se o periférico oferecer esse serviço. Não há varredura BLE.
5. **USB OTG** — atualize as portas, escolha IN para leitura ou OUT para envio. Após autorizar o dispositivo, repita a ação. Somente transferências Bulk são suportadas.

Para escrever, use pares de dígitos hexadecimais e revise o destino antes de confirmar.
Use apenas comandos documentados pelo fabricante em equipamento de teste.
O limite de envio é 20 bytes em BLE e 16384 nos outros modos. Em caso de tempo
esgotado, confira o estado do equipamento antes de repetir o envio.
