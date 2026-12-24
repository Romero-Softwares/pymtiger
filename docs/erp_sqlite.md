# ERP, CRM e chamados com SQLite

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

## ERP, CRM e produção com a mesma aplicação Python

O exemplo **Gestão integrada** usa as mesmas páginas e regras de negócio no
desktop e na web. Execute a partir da raiz deste código-fonte, em terminais
separados para usar as duas interfaces ao mesmo tempo.

```sh
python -m exemplos.interface.exemplo_gestao
python -m exemplos.interface.exemplo_gestao --web
```

1. No desktop, cadastre um cliente em **Clientes** e anote o ID. Em
   **Produtos**, cadastre o código `P1` com o nome `Motor`.
2. Em **Produção**, registre o lote `L1` da máquina `Linha A` com 5 unidades
   de `P1`. Em **Estoque**, confira o saldo.
3. Em http://127.0.0.1:8000/, abra **Pedidos** e registre um pedido de
   2 unidades de `P1` para o ID anotado. A etapa comercial passa a
   **Cliente**. Clique em **Atualizar** no estoque do desktop para ver 3 unidades.
4. Na tabela de pedidos, clique em **Selecionar** e **Confirmar estorno**.
   O saldo volta a 5 e o pedido permanece no histórico.

O banco local `saidas/gestao.sqlite3` começa vazio e persiste entre execuções.
O exemplo usa lançamentos manuais de produção. Para criar outros cadastros,
consulte [`SQLiteStore.record_page` na referência da API](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/api.md).

## Central de chamados para desktop e web

Na raiz desta cópia do projeto, execute um dos comandos abaixo. Para testar
edição simultânea, execute os dois em terminais separados.

```sh
python -m exemplos.interface.exemplo_chamados
python -m exemplos.interface.exemplo_chamados --web
```

Abra http://127.0.0.1:8000/ para acessar a versão web. Os dois modos usam
o mesmo arquivo `saidas/chamados.sqlite3`. Cada janela ou navegador mantém
seu próprio filtro e formulário. Clique em **Editar** na tabela, altere o
status e salve. Use **Pesquisar** na outra janela para atualizar a lista.
Se as duas sessões editarem a mesma versão, a segunda gravação será recusada
e os campos continuarão disponíveis para conferência.

O exemplo usa `DataTable(row_action=...)` e `SQLiteRows`.
No desktop, use Tab para chegar aos botões da tabela, setas para
cima e para baixo para escolher uma linha e Enter para editar.
