import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from conftest import criar
from gerenciador.gui.aba_verificacao import AbaVerificacao


@pytest.fixture
def pasta(tmp_path):
    criar(tmp_path, "NVC00138/A/NVC00138A-DE-002.pdf", "NVC00741A-DE-002.docx")
    return tmp_path


@pytest.fixture
def aba(qtbot, config_temp):
    widget = AbaVerificacao(config_temp)
    qtbot.addWidget(widget)
    return widget


def verificar(qtbot, aba, pasta, lista):
    aba.seletor.definir_pasta(pasta)
    aba.campo_lista.setPlainText(lista)
    aba.botao_verificar.click()
    qtbot.waitUntil(lambda: aba.tabela.quantidade() > 0, timeout=5000)


def test_verificar_preenche_resumo_e_status(qtbot, aba, pasta):
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, NVC00741A-DE-002.DWG")
    assert aba.rotulo_resumo.text() == (
        "1 de 2 presentes · 1 faltando")
    assert [aba.tabela.status(i) for i in range(2)] == ["Presente", "Faltando"]
    modelo = aba.tabela.model()
    assert modelo.index(1, 1).data() == "DE"
    assert modelo.index(1, 2).data() == "NVC00741A-DE-002.pdf"
    assert modelo.index(0, 3).data() == "NVC00138/A/NVC00138A-DE-002.pdf"


def test_filtro_faltando(qtbot, aba, pasta):
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, NVC00741A-DE-002.DWG, X-LI-001")
    aba.filtro.setCurrentText("Faltando")
    assert aba.tabela.model().rowCount() == 2
    aba.filtro.setCurrentText("Presentes")
    assert aba.tabela.model().rowCount() == 1
    aba.filtro.setCurrentText("Todos")
    assert aba.tabela.model().rowCount() == 3


def test_copiar_faltando(qtbot, aba, pasta):
    assert not aba.botao_copiar_faltando.isEnabled()
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, NVC00741A-DE-002.DWG, X-LI-001")
    assert aba.botao_copiar_faltando.isEnabled()
    aba.botao_copiar_faltando.click()
    assert QApplication.clipboard().text() == "NVC00741A-DE-002, X-LI-001"


def test_tudo_presente_desativa_copiar(qtbot, aba, pasta):
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002")
    assert not aba.botao_copiar_faltando.isEnabled()


def test_pasta_e_lista_lembradas(qtbot, config_temp, pasta):
    primeira = AbaVerificacao(config_temp)
    qtbot.addWidget(primeira)
    primeira.seletor.definir_pasta(pasta)
    primeira.campo_lista.setPlainText("A-DE-001, B-LI-002")
    segunda = AbaVerificacao(config_temp)
    qtbot.addWidget(segunda)
    assert segunda.seletor.pasta == pasta
    assert segunda.campo_lista.toPlainText() == "A-DE-001, B-LI-002"


def test_lista_vazia_avisa(qtbot, aba, pasta, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda pai, titulo, texto, *a, **k: avisos.append(texto))
    aba.seletor.definir_pasta(pasta)
    aba.campo_lista.setPlainText("  ")
    aba.botao_verificar.click()
    qtbot.waitUntil(lambda: bool(avisos), timeout=5000)
    assert "Informe ao menos um documento." in avisos[0]
    assert aba.botao_verificar.isEnabled()


@pytest.mark.parametrize("mudanca", ["lista", "pasta"])
def test_mudar_entrada_invalida_resultado(qtbot, aba, pasta, tmp_path_factory, mudanca):
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, B-DE-002")
    assert aba.botao_copiar_faltando.isEnabled()
    if mudanca == "lista":
        aba.campo_lista.setPlainText("NVC00138A-DE-002")
    else:
        aba.seletor.definir_pasta(tmp_path_factory.mktemp("outra"))
    assert not aba.botao_copiar_faltando.isEnabled()
    assert aba.tabela.quantidade() == 0
    assert "clique em Verificar" in aba.rotulo_resumo.text()


def test_falha_limpa_resultado_anterior(qtbot, aba, pasta, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, B-DE-002")
    aba.seletor.campo.setText(str(pasta / "nao_existe"))
    aba.botao_verificar.click()
    qtbot.waitUntil(lambda: aba.botao_verificar.isEnabled(), timeout=5000)
    assert aba.tabela.quantidade() == 0 and not aba.botao_copiar_faltando.isEnabled()


def test_coluna_observacao(qtbot, aba, tmp_path):
    criar(tmp_path, "NVC00138-DE-002.pdf", "NVC00741/A/NVC00741A-DE-002.DWG")
    verificar(qtbot, aba, tmp_path, "NVC00138A-DE-002, NVC00741A-DE-002")
    modelo = aba.tabela.model()
    cabecalhos = [modelo.headerData(c, Qt.Orientation.Horizontal) for c in range(modelo.columnCount())]
    assert cabecalhos[:5] == ["Documento", "Tipo", "PDF procurado", "Onde", "Observação"]
    assert modelo.index(0, 4).data() == (
        "nome parecido: NVC00138-DE-002.pdf (sem a variante A)")
    assert modelo.index(1, 4).data() == ""  # .DWG não vai para a entrega: não é citado
    assert "(1 com nome parecido)" in aba.rotulo_resumo.text()


def test_status_e_a_primeira_coluna(aba):
    cabecalho = aba.tabela.horizontalHeader()
    assert cabecalho.logicalIndex(0) == aba.tabela.coluna_status


def test_tipos_verificados(qtbot, aba, pasta, config_temp):
    assert aba.campo_tipos.text() == "DE, LI, LD, PR, FO"
    aba.campo_tipos.setText("li")
    assert config_temp.valor("verificar/tipos") == "li"
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, X-LI-001")
    assert [aba.tabela.status(i) for i in range(2)] == ["Ignorado", "Faltando"]
    aba.filtro.setCurrentText("Ignorados")
    assert aba.tabela.model().rowCount() == 1


def test_tipo_invalido_avisa(qtbot, aba, pasta, monkeypatch):
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning",
                        lambda pai, titulo, texto, *a, **k: avisos.append(texto))
    aba.seletor.definir_pasta(pasta)
    aba.campo_lista.setPlainText("X-LI-001")
    aba.campo_tipos.setText("LIX")
    aba.botao_verificar.click()
    qtbot.waitUntil(lambda: bool(avisos), timeout=5000)
    assert "Tipos inválidos" in avisos[0]


def test_pesquisa_documento_e_status_se_somam(qtbot, aba, pasta):
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, NVC00138A-DE-003, X-LI-001")
    aba.campo_pesquisa.setText("nvc00138")
    assert aba.tabela.model().rowCount() == 2
    aba.filtro.setCurrentText("Faltando")
    assert aba.tabela.model().rowCount() == 1
    aba.campo_pesquisa.clear()
    assert aba.tabela.model().rowCount() == 2


def test_filtro_de_tipos(qtbot, aba, pasta):
    aba.campo_tipos.setText("")  # verifica todos
    verificar(qtbot, aba, pasta, "NVC00138A-DE-002, NVC1A-DE-003, X-LI-001, X-ET-001, LEIAME")
    assert aba.tipos_mostrados() == ["DE", "ET", "LI", "—"]
    assert aba.botao_tipos.text() == "Todos"
    aba.marcar_tipo("DE", False)
    aba.marcar_tipo("—", False)
    assert aba.tabela.model().rowCount() == 2
    assert aba.botao_tipos.text() == "ET, LI"
    aba.campo_pesquisa.setText("et")
    assert aba.tabela.model().rowCount() == 1
    aba.campo_pesquisa.clear()
    # nova verificação mantém desmarcado o que estava desmarcado
    aba.campo_lista.setPlainText("NVC00138A-DE-002, X-LI-001")
    aba.botao_verificar.click()
    qtbot.waitUntil(lambda: aba.tabela.quantidade() > 0, timeout=5000)
    assert aba.tipos_mostrados() == ["LI"]
    assert aba.tabela.model().rowCount() == 1
    aba._marcar_tipos(True)
    assert aba.tabela.model().rowCount() == 2 and aba.botao_tipos.text() == "Todos"
