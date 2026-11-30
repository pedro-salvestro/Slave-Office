"""Aba "Verificar": confere, a partir de uma lista de documentos, quais têm PDF numa pasta."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMenu,
    QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from ..nucleo.arquivos import tipo_documento
from ..nucleo.constantes import TIPOS_PADRAO
from ..nucleo.fluxo import separar_tipos
from ..nucleo.verificacao import (
    ResultadoVerificacao, documentos_faltando, verificar_documentos,
)
from .configuracoes import Configuracoes
from .dialogos import mostrar_erro
from .seletor_pasta import SeletorPasta
from .tabela_itens import TabelaItens
from .trabalhador import executar_em_segundo_plano

FILTROS = ("Todos", "Presentes", "Faltando", "Ignorados")
FILTRO_STATUS = {"Todos": "", "Presentes": "Presente", "Faltando": "Faltando",
                 "Ignorados": "Ignorado"}
COLUNAS = ["Documento", "Tipo", "PDF procurado", "Onde", "Observação"]
COLUNA_DOCUMENTO, COLUNA_TIPO = 0, 1
SEM_TIPO = "—"


class MenuMarcavel(QMenu):
    """Menu que continua aberto ao marcar/desmarcar uma opção."""

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802 (API do Qt)
        acao = self.activeAction()
        if acao is not None and acao.isCheckable() and acao.isEnabled():
            acao.trigger()
            return
        super().mouseReleaseEvent(evento)


def ler_tipos(texto: str) -> frozenset[str] | None:
    """Campo vazio = todos os tipos."""
    return separar_tipos(texto) if texto.strip() else None


class AbaVerificacao(QWidget):
    def __init__(self, configuracoes: Configuracoes, pai: QWidget | None = None):
        super().__init__(pai)
        self._config = configuracoes
        self._resultado: ResultadoVerificacao | None = None

        self.seletor = SeletorPasta("", "verificar/pasta", configuracoes)
        self.campo_lista = QPlainTextEdit(str(configuracoes.valor("verificar/lista", "") or ""))
        self.campo_lista.setPlaceholderText(
            "Ex.: NVC00138A-DE-002, NVC00138A-LI-001, NVC00741A-DE-002.DWG")
        self.campo_lista.setToolTip(
            "Um por linha ou separados por vírgula/ponto e vírgula.\n"
            "Para cada documento é procurado o PDF de mesmo nome, inclusive nas subpastas "
            "(NVC00741A-DE-002.DWG → NVC00741A-DE-002.pdf).")
        self.campo_lista.setFixedHeight(self.campo_lista.fontMetrics().lineSpacing() * 5 + 12)
        self.campo_tipos = QLineEdit(str(configuracoes.valor(
            "verificar/tipos", ", ".join(TIPOS_PADRAO))))
        self.campo_tipos.setPlaceholderText("Vazio = todos. Ex.: DE, LI, LD, PR, FO")
        self.campo_tipos.setToolTip(
            "Só os documentos desses tipos são verificados (códigos de duas letras, como no "
            "Fluxo).\nO tipo vem do fim do nome: NVC00410A-DE-001 → DE. Os de outros tipos "
            "aparecem como Ignorado.")
        self.botao_verificar = QPushButton("Verificar")
        self.botao_verificar.setDefault(True)

        formulario = QFormLayout()
        formulario.addRow("Pasta:", self.seletor)
        formulario.addRow("Documentos:", self.campo_lista)
        formulario.addRow("Tipos verificados:", self.campo_tipos)

        self.rotulo_resumo = QLabel("Escolha a pasta, cole a lista de documentos e clique "
                                    "em Verificar.")
        self.rotulo_resumo.setWordWrap(True)
        self.botao_copiar_faltando = QPushButton("Copiar faltando")
        self.botao_copiar_faltando.setToolTip(
            "Copia os documentos que faltam, prontos para colar no Fluxo de entrega.")
        self.botao_copiar_faltando.setEnabled(False)
        linha = QHBoxLayout()
        linha.addWidget(self.rotulo_resumo, 1)
        linha.addWidget(self.botao_copiar_faltando)
        linha.addWidget(self.botao_verificar)

        self.tabela = TabelaItens(COLUNAS)
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.moveSection(self.tabela.coluna_status, 0)  # Presente/Faltando primeiro
        cabecalho.resizeSection(self.tabela.coluna_status, 150)

        # Filtros da tabela: situação, tipos mostrados e pesquisa pelo documento.
        self.filtro = QComboBox()
        self.filtro.addItems(FILTROS)
        self.filtro.setToolTip("Mostrar só presentes, faltando ou ignorados.")
        self.menu_tipos = MenuMarcavel(self)
        self.botao_tipos = QToolButton()
        self.botao_tipos.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.botao_tipos.setMenu(self.menu_tipos)
        self.botao_tipos.setMinimumWidth(140)
        self.botao_tipos.setToolTip("Escolha quais tipos de documento aparecem na tabela.")
        self._acoes_tipos: dict[str, object] = {}
        self._montar_menu_tipos([])
        self.campo_pesquisa = QLineEdit()
        self.campo_pesquisa.setPlaceholderText("Pesquisar documento…")
        self.campo_pesquisa.setClearButtonEnabled(True)
        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Mostrar:"))
        filtros.addWidget(self.filtro)
        filtros.addWidget(QLabel("Tipos:"))
        filtros.addWidget(self.botao_tipos)
        filtros.addWidget(self.campo_pesquisa, 1)

        layout = QVBoxLayout(self)
        layout.addLayout(formulario)
        layout.addLayout(linha)
        layout.addLayout(filtros)
        layout.addWidget(self.tabela, 1)

        self.campo_lista.textChanged.connect(self._lista_mudou)
        self.campo_tipos.textChanged.connect(self._tipos_mudaram)
        self.seletor.campo.textChanged.connect(self._invalidar)
        self.botao_verificar.clicked.connect(self._verificar)
        self.filtro.currentTextChanged.connect(self._aplicar_filtro)
        self.campo_pesquisa.textChanged.connect(
            lambda texto: self.tabela.definir_filtro_coluna(COLUNA_DOCUMENTO, texto))
        self.botao_copiar_faltando.clicked.connect(self._copiar_faltando)

    def _lista_mudou(self) -> None:
        self._config.definir("verificar/lista", self.campo_lista.toPlainText())
        self._invalidar()

    def _tipos_mudaram(self) -> None:
        self._config.definir("verificar/tipos", self.campo_tipos.text())
        self._invalidar()

    def _invalidar(self, *_args) -> None:
        """Lista, tipos ou pasta mudou: o resultado anterior deixa de valer (o "Copiar faltando"
        não pode levar uma lista desatualizada para o Fluxo)."""
        if self._resultado is None and not self.tabela.quantidade():
            return
        self._limpar_resultado()
        self.rotulo_resumo.setText("Lista, tipos ou pasta alterada — clique em Verificar.")

    def _limpar_resultado(self) -> None:
        self._resultado = None
        self.tabela.limpar()
        self.botao_copiar_faltando.setEnabled(False)

    def _verificar(self) -> None:
        pasta = self.seletor.campo.text().strip()
        texto = self.campo_lista.toPlainText()
        tipos = self.campo_tipos.text()
        self._ocupado(True)
        self.rotulo_resumo.setText("Verificando…")
        executar_em_segundo_plano(
            self, lambda ctx: verificar_documentos(pasta, texto, ler_tipos(tipos)),
            ao_concluir=self._ao_verificar, ao_falhar=self._ao_falhar)

    def _ao_verificar(self, resultado: ResultadoVerificacao) -> None:
        self._ocupado(False)
        self._resultado = resultado
        linhas = []
        for item in resultado.itens:
            onde = "; ".join(p.relative_to(resultado.raiz).as_posix() for p in item.encontrados)
            tipo = tipo_documento(Path(item.pdf)) or SEM_TIPO
            linhas.append([item.documento, tipo, item.pdf, onde, item.observacao])
        self.tabela.definir_linhas(linhas, resultado.itens)
        self._montar_menu_tipos(sorted({linha[COLUNA_TIPO] for linha in linhas}))
        for indice, item in enumerate(resultado.itens):
            self.tabela.definir_status(indice, item.situacao,
                                       erro=not item.presente, neutro=item.ignorado)
        self._aplicar_filtro(self.filtro.currentText())
        self.rotulo_resumo.setText(resultado.resumo)
        self.botao_copiar_faltando.setEnabled(bool(resultado.faltando))

    def _ao_falhar(self, mensagem: str, itens: list) -> None:
        self._ocupado(False)
        self._limpar_resultado()
        self.rotulo_resumo.setText(mensagem)
        mostrar_erro(self, "Não foi possível verificar", mensagem, itens)

    # --- Filtro de tipos ------------------------------------------------------------

    def _montar_menu_tipos(self, tipos: list[str]) -> None:
        """Uma opção marcável por tipo presente no resultado. Quem estava desmarcado
        continua desmarcado numa nova verificação."""
        desmarcados = {t for t, a in self._acoes_tipos.items() if not a.isChecked()}
        self.menu_tipos.clear()
        self._acoes_tipos = {}
        todos = self.menu_tipos.addAction("Marcar todos")
        todos.triggered.connect(lambda: self._marcar_tipos(True))
        nenhum = self.menu_tipos.addAction("Desmarcar todos")
        nenhum.triggered.connect(lambda: self._marcar_tipos(False))
        self.menu_tipos.addSeparator()
        for tipo in tipos:
            acao = self.menu_tipos.addAction(tipo if tipo != SEM_TIPO else "(sem tipo)")
            acao.setCheckable(True)
            acao.setChecked(tipo not in desmarcados)
            acao.toggled.connect(self._aplicar_tipos)
            self._acoes_tipos[tipo] = acao
        todos.setEnabled(bool(tipos))
        nenhum.setEnabled(bool(tipos))
        self._aplicar_tipos()

    def _marcar_tipos(self, marcado: bool) -> None:
        for acao in self._acoes_tipos.values():
            acao.blockSignals(True)
            acao.setChecked(marcado)
            acao.blockSignals(False)
        self._aplicar_tipos()

    def tipos_mostrados(self) -> list[str]:
        return [t for t, a in self._acoes_tipos.items() if a.isChecked()]

    def marcar_tipo(self, tipo: str, marcado: bool) -> None:
        self._acoes_tipos[tipo].setChecked(marcado)

    def _aplicar_tipos(self, *_args) -> None:
        mostrados = self.tipos_mostrados()
        if len(mostrados) == len(self._acoes_tipos):
            self.botao_tipos.setText("Todos")
            self.tabela.definir_filtro_valores(COLUNA_TIPO, None)
        else:
            self.botao_tipos.setText(", ".join(mostrados) or "Nenhum")
            self.tabela.definir_filtro_valores(COLUNA_TIPO, frozenset(mostrados))

    def _aplicar_filtro(self, texto: str) -> None:
        self.tabela.filtrar_coluna(self.tabela.coluna_status, FILTRO_STATUS.get(texto, ""))

    def _copiar_faltando(self) -> None:
        if self._resultado is not None:
            QApplication.clipboard().setText(documentos_faltando(self._resultado))
            self.rotulo_resumo.setText(f"{self._resultado.resumo} · lista dos que faltam "
                                       "copiada")

    def _ocupado(self, ocupado: bool) -> None:
        for widget in (self.seletor, self.campo_lista, self.campo_tipos, self.botao_verificar):
            widget.setEnabled(not ocupado)
        if ocupado:
            self.botao_copiar_faltando.setEnabled(False)
