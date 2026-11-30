import pytest

from conftest import criar
from gerenciador.nucleo.erros import ErroValidacao
from gerenciador.nucleo.verificacao import documentos_faltando, nome_pdf, verificar_documentos


def test_nome_pdf():
    assert nome_pdf("NVC00138A-DE-002") == "NVC00138A-DE-002.pdf"
    assert nome_pdf("NVC00741A-DE-002.DWG") == "NVC00741A-DE-002.pdf"
    assert nome_pdf("NVC00990A-DE-001.svg") == "NVC00990A-DE-001.pdf"
    assert nome_pdf("pasta\\sub/NVC1A-DE-001.pdf") == "NVC1A-DE-001.pdf"


def test_presente_faltando_e_subpasta(tmp_path):
    criar(tmp_path, "NVC00138/A/NVC00138A-DE-002.pdf", "NVC00138A-FO-001.PDF")
    r = verificar_documentos(tmp_path, "NVC00138A-DE-002, nvc00138a-fo-001; NVC00138A-LI-001")
    situacoes = {i.documento: i.situacao for i in r.itens}
    assert situacoes == {"NVC00138A-DE-002": "Presente", "nvc00138a-fo-001": "Presente",
                         "NVC00138A-LI-001": "Faltando"}
    assert r.itens[0].encontrados == [(tmp_path / "NVC00138/A/NVC00138A-DE-002.pdf").resolve()]
    assert r.resumo == "2 de 3 presentes · 1 faltando"


def test_varios_lugares(tmp_path):
    criar(tmp_path, "a/X-DE-001.pdf", "b/X-DE-001.pdf")
    item = verificar_documentos(tmp_path, "X-DE-001").itens[0]
    assert item.situacao == "Presente (2 lugares)" and len(item.encontrados) == 2


def test_docx_sem_pdf_continua_faltando(tmp_path):
    criar(tmp_path, "X-DE-001.docx", "X-DE-001.dwg")
    assert verificar_documentos(tmp_path, "X-DE-001.DWG").itens[0].situacao == "Faltando"


def test_extensao_na_lista_procura_pdf(tmp_path):
    criar(tmp_path, "NVC00741A-DE-002.pdf")
    item = verificar_documentos(tmp_path, "NVC00741A-DE-002.DWG").itens[0]
    assert item.pdf == "NVC00741A-DE-002.pdf" and item.presente


def test_repetido_aparece_uma_vez_e_svg_em_linha_propria(tmp_path):
    criar(tmp_path, "NVC00990A-DE-001.pdf")
    r = verificar_documentos(tmp_path, "NVC00990A-DE-001\nnvc00990a-de-001, NVC00990A-DE-001.svg")
    assert [i.documento for i in r.itens] == ["NVC00990A-DE-001", "NVC00990A-DE-001.svg"]
    assert all(i.presente for i in r.itens)


def test_item_com_aspas_e_espacos(tmp_path):
    criar(tmp_path, "NVC1A-DE-001.pdf")
    assert verificar_documentos(tmp_path, ' " pasta\\NVC1A-DE-001.pdf " ').itens[0].presente


def test_ignora_relatorios_e_temporarias(tmp_path):
    criar(tmp_path, ".pdf_entrega_x/X-DE-001.pdf", "arquivos_convertidos.csv")
    r = verificar_documentos(tmp_path, "X-DE-001")
    assert r.itens[0].situacao == "Faltando"


@pytest.mark.parametrize("texto", ["", " ; ,\n"])
def test_lista_vazia(tmp_path, texto):
    with pytest.raises(ErroValidacao):
        verificar_documentos(tmp_path, texto)


def test_pasta_inexistente(tmp_path):
    with pytest.raises(ErroValidacao):
        verificar_documentos(tmp_path / "nao_existe", "X-DE-001")


def test_documentos_faltando(tmp_path):
    criar(tmp_path, "A-DE-001.pdf")
    r = verificar_documentos(tmp_path, "A-DE-001, B-DE-002.DWG, B-DE-002, C-LI-001")
    assert documentos_faltando(r) == "B-DE-002, C-LI-001"


def test_nao_grava_nada(tmp_path):
    criar(tmp_path, "a/A-DE-001.pdf")
    antes = sorted(tmp_path.rglob("*"))
    verificar_documentos(tmp_path, "A-DE-001, B-DE-002")
    assert sorted(tmp_path.rglob("*")) == antes


# --- Avisos de nome parecido (só PDFs contam) ----------------------------------------

def observacoes(tmp_path, lista):
    return {i.documento: i.observacao for i in verificar_documentos(tmp_path, lista).itens}


def test_lista_com_variante_arquivo_sem(tmp_path):
    criar(tmp_path, "NVC00138-DE-002.pdf")
    assert observacoes(tmp_path, "NVC00138A-DE-002") == {
        "NVC00138A-DE-002": "nome parecido: NVC00138-DE-002.pdf (sem a variante A)"}


def test_pdf_sem_variante_na_pasta_da_variante_esta_presente(tmp_path):
    criar(tmp_path, "NVC00842/A/NVC00842-DE-001.PDF")
    r = verificar_documentos(tmp_path, "NVC00842A-DE-001, NVC00842B-DE-001")
    assert [i.situacao for i in r.itens] == ["Presente", "Faltando"]
    assert r.itens[0].observacao == "nome do arquivo sem a variante (vale a da pasta)"
    assert r.itens[1].observacao == (
        "nome parecido: NVC00842/A/NVC00842-DE-001.PDF (variante A em vez de B)")


def test_lista_sem_variante_arquivo_com(tmp_path):
    criar(tmp_path, "NVC01004/A/NVC01004A-DE-001.pdf")
    assert observacoes(tmp_path, "NVC01004-DE-001") == {
        "NVC01004-DE-001": "nome parecido: NVC01004/A/NVC01004A-DE-001.pdf (com a variante A)"}


def test_variante_diferente(tmp_path):
    criar(tmp_path, "NVC1B-LI-001.PDF")
    assert observacoes(tmp_path, "nvc1a-li-001")["nvc1a-li-001"] == (
        "nome parecido: NVC1B-LI-001.PDF (variante B em vez de A)")


def test_outros_formatos_sao_ignorados(tmp_path):
    # .zip, .DWG, Word... não vão para a entrega final: não contam nem geram aviso.
    criar(tmp_path, "V01/NVC00292/A/NVC00292A-RL-001.zip", "NVC00741A-DE-002.DWG",
          "NVC1A-DE-001.docx")
    r = verificar_documentos(tmp_path, "NVC00292A-RL-001, NVC00741A-DE-002, NVC1-DE-001")
    assert [(i.situacao, i.observacao) for i in r.itens] == [("Faltando", "")] * 3
    assert r.resumo == "0 de 3 presentes · 3 faltando"


def test_presente_e_sem_parecido_nao_tem_observacao(tmp_path):
    criar(tmp_path, "NVC1A-DE-001.pdf", "NVC1A-DE-002.pdf", "NVC1A-DE-003.pdf")
    obs = observacoes(tmp_path, "NVC1A-DE-001, NVC1A-DE-004, NVC1A-LI-003")
    assert obs == {"NVC1A-DE-001": "", "NVC1A-DE-004": "", "NVC1A-LI-003": ""}


def test_resumo_conta_observacoes(tmp_path):
    criar(tmp_path, "NVC1-DE-001.pdf", "NVC2A-DE-001.pdf")
    r = verificar_documentos(tmp_path, "NVC1A-DE-001, NVC2A-DE-001, NVC3A-DE-001")
    assert r.resumo == "1 de 3 presentes · 2 faltando (1 com nome parecido)"


def test_parecido_so_entre_pdfs(tmp_path):
    criar(tmp_path, "NVC01004/A/NVC01004A-LD-001.xlsm", "NVC01004/A/NVC01004A-DE-001.pdf")
    assert observacoes(tmp_path, "NVC01004-LD-001, NVC01004-DE-001") == {
        "NVC01004-LD-001": "",
        "NVC01004-DE-001": "nome parecido: NVC01004/A/NVC01004A-DE-001.pdf (com a variante A)"}


# --- Tipos verificados ----------------------------------------------------------------

def test_tipos_fora_da_lista_sao_ignorados(tmp_path):
    criar(tmp_path, "NVC1A-DE-001.pdf", "NVC1A-ET-001.pdf")
    r = verificar_documentos(tmp_path, "NVC1A-DE-001, NVC1A-DE-002, NVC1A-ET-001, LEIAME",
                             frozenset({"DE"}))
    assert [i.situacao for i in r.itens] == ["Presente", "Faltando", "Ignorado", "Faltando"]
    assert r.itens[2].observacao == "tipo ET não verificado"
    assert r.resumo == "1 de 3 presentes · 2 faltando · 1 ignorados (tipo não verificado)"
    assert documentos_faltando(r) == "NVC1A-DE-002, LEIAME"


@pytest.mark.parametrize("tipos", [None, frozenset()])
def test_sem_tipos_verifica_todos(tmp_path, tipos):
    criar(tmp_path, "NVC1A-ET-001.pdf")
    assert verificar_documentos(tmp_path, "NVC1A-ET-001", tipos).itens[0].presente
