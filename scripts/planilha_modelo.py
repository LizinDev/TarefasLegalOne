"""Gera a planilha modelo do modo --tarefa planilha, pronta para preencher.

A aba "Tarefas" tem so o cabecalho, com as colunas que a rodada le; a aba
"Instruções" explica cada uma e traz um exemplo preenchido.

    python scripts/planilha_modelo.py
    python scripts/planilha_modelo.py --saida "Planilhas/Custas outubro.xlsx"

Os nomes das colunas vem do config.py, e nao digitados aqui: se um dia mudarem
la, o modelo muda junto, em vez de gerar uma planilha que a rodada nao le.
Nao abre o Chrome e nao le o ledger.
"""
import argparse
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import config

SAIDA_PADRAO = config.BASE_DIR / "Planilhas" / "Modelo - Tarefas.xlsx"
# Linhas ja formatadas e com validacao. Passar disso funciona do mesmo jeito;
# so perde a lista de status e o formato de texto.
LINHAS_PREPARADAS = 2000

# (coluna, largura, obrigatoria, explicacao). A explicacao vai no comentario do
# cabecalho e na aba de instrucoes — um texto so, para os dois nao divergirem.
COLUNAS = [
    (config.COLUNA_PROCESSO, 28, True,
     "Número CNJ do processo, ex.: 0001234-56.2025.8.05.0001. "
     "O mesmo processo pode aparecer em várias linhas com tarefas diferentes."),
    (config.COLUNA_DESCRICAO_TAREFA, 30, True,
     "Texto do campo Descrição. Linha sem ele é pulada. Se for a descrição de "
     "um perfil do tarefas.toml (ex.: FATURAMENTO FINAL), o perfil completa o "
     "que a linha deixar em branco."),
    (config.COLUNA_TIPO_TAREFA, 30, False,
     "Tipo na árvore do Legal One: \"Diversos\" ou \"Diversos / Contato "
     "Telefônico\" para subtipo. Vazio: --tipo, senão o perfil, senão Diversos."),
    (config.COLUNA_STATUS_TAREFA, 18, False,
     "Pendente, Cumprido, Não cumprido, Cancelado, Iniciado ou Recusado. "
     "Vazio: --status, senão o perfil. Pendente não aceita conclusão no passado."),
    (config.COLUNA_RESPONSAVEL_TAREFA, 32, False,
     "Usuário ativo do Legal One; basta parte do nome se só um casar. "
     "Vazio: --responsavel, senão o perfil."),
    (config.COLUNA_INICIO_TAREFA, 20, False,
     "DD/MM/AAAA ou DD/MM/AAAA HH:MM. Vazio: --data, senão o dia do cadastro."),
    (config.COLUNA_CONCLUSAO_TAREFA, 20, False,
     "DD/MM/AAAA ou DD/MM/AAAA HH:MM. Vazio: o dia do início (com hora de "
     "início, 30 minutos depois)."),
    (config.COLUNA_PUBLICACAO_TAREFA, 20, False,
     "Só data, DD/MM/AAAA. Vazio: a que o formulário sugerir."),
    (config.COLUNA_DISPONIBILIZACAO_TAREFA, 22, False,
     "Só data, DD/MM/AAAA. Vazio: a que o formulário sugerir."),
]

# Exemplo da aba de instrucoes. Numeros de processo ficticios de proposito.
EXEMPLO = [
    ["0001234-56.2025.8.05.0001", "CONFERIR CUSTAS", "Diversos", "Pendente",
     "Fulana Regina de Araujo", "01/10/2026 09:00", "", "", ""],
    ["0001234-56.2025.8.05.0001", "FATURAMENTO FINAL", "", "", "", "", "", "", ""],
    ["0007654-32.2024.8.26.0100", "LIGAR PARA O CLIENTE",
     "Diversos / Contato Telefônico", "Pendente", "fulana",
     "02/10/2026", "03/10/2026", "", ""],
]

CABECALHO = Font(bold=True, color="FFFFFF")
FUNDO_OBRIGATORIA = PatternFill("solid", fgColor="1F4E78")
FUNDO_OPCIONAL = PatternFill("solid", fgColor="5B7FA6")
TITULO = Font(bold=True, size=14)
SUBTITULO = Font(bold=True, size=11)


def _letra(i: int) -> str:
    """Letra da coluna i (0 = A). Nao passa de 26 colunas aqui."""
    return chr(ord("A") + i)


def aba_tarefas(ws) -> None:
    ws.title = "Tarefas"
    for i, (nome, largura, obrigatoria, explicacao) in enumerate(COLUNAS):
        cel = ws.cell(row=1, column=i + 1, value=nome)
        cel.font = CABECALHO
        cel.fill = FUNDO_OBRIGATORIA if obrigatoria else FUNDO_OPCIONAL
        cel.alignment = Alignment(horizontal="center", vertical="center",
                                  wrap_text=True)
        cel.comment = Comment(explicacao, "Automação")
        letra = _letra(i)
        ws.column_dimensions[letra].width = largura
        # Tudo como texto. Numero de processo nao pode virar numero, e data
        # digitada numa planilha de Excel em ingles troca dia e mes (01/10 vira
        # 10 de janeiro). Como texto, a rodada le exatamente o que foi escrito
        # e recusa, antes de abrir o Chrome, a data que nao entender.
        for linha in range(2, LINHAS_PREPARADAS + 2):
            ws.cell(row=linha, column=i + 1).number_format = "@"
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{_letra(len(COLUNAS) - 1)}1"

    # A lista de status e o unico campo fechado; o resto e conferido no Legal
    # One antes da rodada. Com erro "warning" e nao "stop": a rodada aceita
    # "nao cumprido" sem acento, e o Excel nao deve impedir isso.
    status = list(config.STATUS_VALIDOS)
    i_status = [c[0] for c in COLUNAS].index(config.COLUNA_STATUS_TAREFA)
    letra = _letra(i_status)
    dv = DataValidation(type="list", formula1='"' + ",".join(status) + '"',
                        allow_blank=True, errorStyle="warning",
                        errorTitle="Status desconhecido",
                        error="Use um dos seis status do Legal One.")
    ws.add_data_validation(dv)
    dv.add(f"{letra}2:{letra}{LINHAS_PREPARADAS + 1}")


def aba_instrucoes(wb) -> None:
    ws = wb.create_sheet("Instruções")
    # A primeira linha nao pode ter PROCESSO: e o que faz a rodada ignorar esta
    # aba (com um aviso no log) em vez de ler o exemplo como tarefa de verdade.
    ws["A1"] = "Como preencher a aba Tarefas"
    ws["A1"].font = TITULO
    linhas = [
        "Uma linha por tarefa. PROCESSO e DESCRIÇÃO DA TAREFA são obrigatórias "
        "(cabeçalho azul-escuro); o resto pode ficar vazio.",
        "Coluna vazia vale o que a linha de comando disser (--tipo, --status, "
        "--responsavel, --data...); sem flag, o perfil do tarefas.toml de mesma "
        "descrição. Sem status ou sem responsável em nenhum dos três, a rodada "
        "não começa e lista as linhas.",
        "Não mude os nomes das colunas nem a primeira linha. Colunas a mais "
        "(observações, cliente...) podem ser acrescentadas e são ignoradas.",
        "O mesmo processo com a mesma descrição em duas linhas precisa ter os "
        "mesmos valores nas duas; se diferirem, a rodada não começa.",
        "Passe o mouse no cabeçalho de cada coluna para ver a explicação.",
    ]
    for n, texto in enumerate(linhas, 3):
        ws.cell(row=n, column=1, value=f"• {texto}")

    n = len(linhas) + 4
    ws.cell(row=n, column=1, value="Colunas").font = SUBTITULO
    for nome, _, obrigatoria, explicacao in COLUNAS:
        n += 1
        ws.cell(row=n, column=1, value=nome).font = Font(bold=obrigatoria)
        ws.cell(row=n, column=2, value=explicacao)

    n += 2
    ws.cell(row=n, column=1, value="Como rodar (de dentro de src\\)").font = SUBTITULO
    comandos = [
        ("Simulação (não cadastra nada; confira as linhas \"Tarefa:\" do cabeçalho):",
         'python main.py --planilha "..\\Planilhas\\Modelo - Tarefas.xlsx" '
         "--tarefa planilha --abas Tarefas"),
        ("Para valer:",
         'python main.py --planilha "..\\Planilhas\\Modelo - Tarefas.xlsx" '
         "--tarefa planilha --abas Tarefas --executar"),
    ]
    for rotulo, comando in comandos:
        n += 1
        ws.cell(row=n, column=1, value=rotulo)
        ws.cell(row=n, column=2, value=comando).font = Font(name="Consolas")

    n += 2
    ws.cell(row=n, column=1,
            value="Exemplo (números fictícios — não copie para a aba Tarefas)"
            ).font = SUBTITULO
    n += 1
    for i, (nome, *_rest) in enumerate(COLUNAS):
        cel = ws.cell(row=n, column=i + 1, value=nome)
        cel.font = CABECALHO
        cel.fill = FUNDO_OPCIONAL
    for linha in EXEMPLO:
        n += 1
        for i, valor in enumerate(linha):
            ws.cell(row=n, column=i + 1, value=valor or None)
    n += 2
    notas = [
        "Linha 1: tudo explícito; às 09:00, dura até 09:30.",
        "Linha 2: FATURAMENTO FINAL é um perfil do tarefas.toml, que completa "
        "tipo, status e responsável. Mesmo processo, outra tarefa: vale.",
        "Linha 3: subtipo, responsável por parte do nome, de 02 a 03/10.",
    ]
    for texto in notas:
        ws.cell(row=n, column=1, value=texto)
        n += 1

    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 110
    for i in range(2, len(COLUNAS)):
        ws.column_dimensions[_letra(i)].width = 22


def argumentos(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--saida", default=str(SAIDA_PADRAO),
                   help=f"caminho do .xlsx (padrao: {SAIDA_PADRAO})")
    p.add_argument("--sobrescrever", action="store_true",
                   help="grava por cima de um arquivo que ja exista")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = argumentos(argv)
    saida = Path(args.saida)
    # Sem --sobrescrever, nao grava por cima: o modelo ja preenchido tem o
    # mesmo nome do vazio, e perder um dia de digitacao por rodar o script de
    # novo nao tem volta.
    if saida.exists() and not args.sobrescrever:
        print(f"{saida} ja existe; use --sobrescrever ou outro --saida",
              file=sys.stderr)
        return 2
    saida.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    aba_tarefas(wb.active)
    aba_instrucoes(wb)
    wb.active = 0
    wb.save(saida)
    print(f"{saida}: modelo gravado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
