"""Gestão integrada. Execute python -m exemplos.interface.exemplo_gestao [--web]."""
import sys

from pymtiger.business import SQLiteStore
from pymtiger.ui import Action, App, Column, DataTable, Field, Label, Page, Row


def preparar(banco):
    with banco.transaction() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, contato TEXT NOT NULL,
            etapa TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1)""")
        db.execute("""CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT NOT NULL UNIQUE COLLATE NOCASE,
            nome TEXT NOT NULL, saldo INTEGER NOT NULL DEFAULT 0
                CHECK(typeof(saldo)='integer' AND saldo >= 0),
            version INTEGER NOT NULL DEFAULT 1)""")
        db.execute("""CREATE TABLE IF NOT EXISTS lotes (
            id INTEGER PRIMARY KEY, lote TEXT NOT NULL UNIQUE COLLATE NOCASE, maquina TEXT NOT NULL,
            produto INTEGER NOT NULL REFERENCES produtos, quantidade INTEGER NOT NULL CHECK(quantidade > 0),
            data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("""CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY, cliente INTEGER NOT NULL REFERENCES clientes,
            produto INTEGER NOT NULL REFERENCES produtos, quantidade INTEGER NOT NULL CHECK(quantidade > 0),
            data TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, estorno TEXT)""")


def positivo(texto, rotulo):
    if not (texto.isascii() and texto.isdecimal() and len(texto) <= 18 and int(texto) > 0):
        raise ValueError(f"{rotulo} deve ser um inteiro positivo de até 18 dígitos.")
    return int(texto)


def criar_app(arquivo):
    banco = SQLiteStore(arquivo)
    preparar(banco)

    clientes = banco.record_page("Clientes", "clientes",
        Field("nome", "Nome", required=True), Field("contato", "Contato", required=True),
        Field("etapa", "Etapa", ("Prospecção", "Negociação", "Cliente"),
              default="Prospecção", required=True))
    produtos = banco.record_page("Produtos", "produtos",
        Field("codigo", "Código", required=True), Field("nome", "Produto", required=True))

    def atualizar(estado, campos):
        return "Estoque atualizado."

    estoque = Page("Estoque", actions=(Action("Atualizar", atualizar),),
        summary=lambda e: "Cadastre clientes e produtos, registre um lote e faça um pedido.",
        table=DataTable(("ID", "Código", "Produto", "Disponível"), lambda e: banco.rows(
            "SELECT id, codigo, nome, saldo FROM produtos ORDER BY codigo"), 20))

    def produto(db, codigo):
        linha = db.execute("SELECT id FROM produtos WHERE codigo=?", (codigo,)).fetchone()
        if not linha:
            raise ValueError("Código de produto não cadastrado.")
        return linha[0]

    def produzir(estado, campos):
        qtd = positivo(campos["quantidade"], "Quantidade")
        with banco.transaction() as db:
            item = produto(db, campos["codigo"])
            db.execute("INSERT INTO lotes(lote, maquina, produto, quantidade) VALUES (?, ?, ?, ?)",
                       (campos["lote"], campos["maquina"], item, qtd))
            db.execute("UPDATE produtos SET saldo=saldo+? WHERE id=?", (qtd, item))
        return f"Lote registrado. Entrada de {qtd} unidades."

    producao = Page("Produção", layout=Column(
        Row(Field("lote", "Lote", required=True), Field("maquina", "Máquina", required=True)),
        Row(Field("codigo", "Código do produto", required=True),
            Field("quantidade", "Quantidade", required=True)),
        Action("Registrar lote", produzir)),
        table=DataTable(("Lote", "Máquina", "Código", "Unidades", "Data UTC"), lambda e: banco.rows(
            """SELECT l.lote, l.maquina, p.codigo, l.quantidade, l.data
               FROM lotes l JOIN produtos p ON p.id=l.produto ORDER BY l.id DESC"""), 20))

    def vender(estado, campos):
        cliente = positivo(campos["cliente"], "ID do cliente")
        qtd = positivo(campos["quantidade"], "Quantidade")
        with banco.transaction() as db:
            if not db.execute("SELECT 1 FROM clientes WHERE id=?", (cliente,)).fetchone():
                raise ValueError("Cliente não cadastrado.")
            item = produto(db, campos["codigo"])
            baixa = db.execute("UPDATE produtos SET saldo=saldo-? WHERE id=? AND saldo>=?",
                               (qtd, item, qtd))
            if baixa.rowcount != 1:
                raise ValueError("Estoque insuficiente para o pedido.")
            numero = db.execute("INSERT INTO pedidos(cliente, produto, quantidade) VALUES (?, ?, ?)",
                                (cliente, item, qtd)).lastrowid
            db.execute("""UPDATE clientes SET etapa='Cliente', version=version+1
                          WHERE id=? AND etapa!='Cliente'""", (cliente,))
        estado.pop("estornar", None)
        return f"Pedido #{numero} registrado. Saída de {qtd} unidades."

    def selecionar(estado, campos, linha):
        if linha[-1] != "Ativo":
            raise ValueError("Pedido já estornado.")
        estado["estornar"] = linha[0]

    def cancelar(estado, campos):
        estado.pop("estornar", None)

    def estornar(estado, campos):
        numero = estado["estornar"]
        with banco.transaction() as db:
            linha = db.execute("SELECT produto, quantidade FROM pedidos WHERE id=? AND estorno IS NULL",
                               (numero,)).fetchone()
            if not linha:
                raise ValueError("Pedido indisponível ou já estornado.")
            item, qtd = linha
            db.execute("UPDATE pedidos SET estorno=CURRENT_TIMESTAMP WHERE id=?", (numero,))
            db.execute("UPDATE produtos SET saldo=saldo+? WHERE id=?", (qtd, item))
        cancelar(estado, campos)
        return f"Pedido #{numero} estornado. Devolução de {qtd} unidades."

    def selecionado(estado):
        return "estornar" in estado

    pedidos = Page("Pedidos", layout=Column(
        Row(Field("cliente", "ID do cliente", required=True),
            Field("codigo", "Código do produto", required=True),
            Field("quantidade", "Quantidade", required=True)),
        Action("Registrar pedido", vender, enabled=lambda e: not selecionado(e)),
        Label(lambda e: f"Estornar pedido #{e['estornar']}?" if selecionado(e)
              else "Para estornar, selecione um pedido ativo na tabela."),
        Row(Action("Confirmar estorno", estornar, enabled=selecionado, validate=False),
            Action("Cancelar", cancelar, enabled=selecionado, validate=False))),
        table=DataTable(("Pedido", "Cliente", "Código", "Unidades", "Situação"), lambda e: banco.rows(
            """SELECT v.id, c.nome, p.codigo, v.quantidade,
                      CASE WHEN v.estorno IS NULL THEN 'Ativo' ELSE 'Estornado' END
               FROM pedidos v JOIN clientes c ON c.id=v.cliente JOIN produtos p ON p.id=v.produto
               ORDER BY v.id DESC"""), 20, row_action=Action("Selecionar", selecionar, validate=False)))
    return App("Gestão integrada", estoque, clientes, produtos, producao, pedidos, sidebar=True)


if __name__ == "__main__":
    criar_app("saidas/gestao.sqlite3").run("web" if "--web" in sys.argv else "desktop")
