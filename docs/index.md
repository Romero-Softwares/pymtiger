# Guias da PyMTiger

Com a PyMTiger 3.6.1, [meça uma sobrecarga de 500 ms](inspecao-sinais.md) ou [exporte gráficos para HTML offline e simule alarmes Modbus sem CLP](tasks.md). O HTML usa a biblioteca instalada. O simulador exige os fontes.

[English quickstart](english.md) · [Medições de desempenho](benchmarks.md) · [Índice para assistentes de IA](../llms.txt)

Comece pelo [primeiro aplicativo](../README.md#instalação-e-primeiro-aplicativo). Para os exemplos, abra o terminal na raiz do código-fonte.

| Quero experimentar | Guia | Primeiro comando |
| --- | --- | --- |
| Vender na web e conferir o saldo no desktop | [ERP, CRM e SQLite](erp_sqlite.md) | `python -m exemplos.interface.exemplo_gestao` |
| Testar a perda de sinal de um sensor | [Automação e Modbus](automacao_modbus.md) | `python -m exemplos.automacao.exemplo_automacao --modbus` |
| Inspecionar duas curvas no mesmo intervalo | [Sinais, FFT e histórico](dados.md) | `python -m exemplos.dados.exemplo_sinais` |
| Criar telas, temas e sessões | [Interfaces](interfaces.md) | `python -m exemplos.interface.exemplo_universal` |
| Personalizar campos, seleção e links | [pymtiger.ui](pymtiger.ui.md) | `python -m exemplos.interface.exemplo_personalizacao` |
| Testar quadros e assistência local | [pymtiger.remote](pymtiger.remote.md) · [Painel de assistência remota](remote.md) · [Remote por conta](remote-contas.md) | `python -m exemplos.remote.assistencia` |
| Desenhar painéis com luz e materiais | [Gráficos e ícones](graficos.md) | `python -m exemplos.graficos.exemplo_efeitos` |
| Explorar uma cena interativa | [Motor 3D](motor_3d.md) | `python -m exemplos.cenas.exemplo_orbita` |

## Cenas 3D

[![Estúdio de materiais com vidro e metal](pc/estudio.png)](motor_3d.md)

[Explorar a galeria 3D](motor_3d.md) · [Configurar materiais e luz](graficos.md#materiais-e-luz)

## Referências

- [API](api.md) e [catálogo de exemplos](../exemplos/README.md)
- [Bancada de medições](bancada.md) e [captura contínua](captura-continua.md)
- [Studio 3D](studio3d.md)
- [Integrações da série 1.x](v1.md) e [migração para 2.0](migracao-2.0.md)
- [Histórico de versões](../CHANGELOG.md) e [como contribuir](../CONTRIBUTING.md)
