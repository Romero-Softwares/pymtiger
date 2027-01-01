# Como medir 500 ms de carga quando a corrente já caiu abaixo de 10 A

Na simulação da PyMTiger 3.6.1, a corrente chega a 12 A com 21 V na amostra 1.500. A potência nesse instante é 252 W. A corrente cai antes do alívio. Por isso, contar as amostras acima de 10 A subestima a duração da carga.

Na raiz dos [fontes da versão](https://github.com/Romero-Softwares/pymtiger/tree/v3.6.1), execute `python -m exemplos.graficos.exemplo_motor --html`. Abra `saidas/motor.html` com JavaScript ativo, mesmo sem internet. Posicione A em Carga e B em Alívio. A 1 kHz, (2.000 − 1.500) / 1.000 = 0,5 s. Amplie a região entre 2,6 e 2,9 s. Só a rotação perde 100 leituras. Preencher com zero indicaria uma parada que o sensor não registrou.

O [guia em português](https://merotec.online/pymtiger/inspecao-sinais.html) inclui uma versão curta a 4 Hz para quem instalou o pacote pelo pip. Os dados são simulados e não estabelecem limites de proteção de um motor real.

# Measuring a 500 ms load after current drops below 10 A

At sample 1,500 in the PyMTiger 3.6.1 simulation, the motor draws 12 A at 21 V, or 252 W. The rising edge marks the start. Counting readings above 10 A underestimates the load duration because current settles before release.

From the [release source tree](https://github.com/Romero-Softwares/pymtiger/tree/v3.6.1), run `python -m exemplos.graficos.exemplo_motor --html`. Open `saidas/motor.html` offline with JavaScript enabled. Place A on Carga and B on Alívio. At 1 kHz, (2,000 − 1,500) / 1,000 = 0.5 s. Zoom to 2.6–2.9 s. Only shaft speed loses 100 readings. Filling those gaps with zeros would imply a stop the sensor never recorded.

The [English guide](https://merotec.online/pymtiger/motor-overload.html) includes a four-point example at 4 Hz for pip users. These simulated readings cannot establish safe trip settings for a real motor.
