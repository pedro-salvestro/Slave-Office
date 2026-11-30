"""Fluxo de entrega: item da lista não encontrado sugere arquivos de nome parecido."""

from conftest import criar
from gerenciador.nucleo.fluxo import ParametrosFluxo, planejar_fluxo

TIPOS = frozenset({"DE", "LI", "LD", "PR", "FO"})


def problemas(tmp_path, *arquivos, selecao):
    criar(tmp_path, *[f"obra/{a}" for a in arquivos])
    plano = planejar_fluxo(ParametrosFluxo(tmp_path / "obra", "Entrega", TIPOS,
                                           selecao=selecao))
    return dict(plano.problemas)


def test_documento_com_variante_arquivo_sem(tmp_path):
    assert problemas(tmp_path, "NVC00138-DE-002.pdf",
                     selecao=("NVC00138A-DE-002",)) == {
        "NVC00138A-DE-002": "não encontrado na pasta base; parecido: "
                            "NVC00138-DE-002.pdf (sem a variante A)"}


def plano_com(tmp_path, *arquivos, selecao):
    criar(tmp_path, *[f"obra/{a}" for a in arquivos])
    return planejar_fluxo(ParametrosFluxo(tmp_path / "obra", "Entrega", TIPOS,
                                          selecao=selecao))


def test_pasta_da_variante_vale_quando_o_nome_nao_tem(tmp_path):
    # Caso real: NVC00842/A/NVC00842-DE-001.PDF é a variante A.
    plano = plano_com(tmp_path, "NVC00842/A/NVC00842-DE-001.PDF", "NVC00138/A/NVC00138-LI-001.xlsm",
                      selecao=("NVC00842A", "NVC00138A-LI-001"))
    assert plano.problemas == []
    assert sorted(i.origem.name for i in plano.itens if i.acao != "ignorar") == [
        "NVC00138-LI-001.xlsm", "NVC00842-DE-001.PDF"]


def test_pasta_da_variante_nao_casa_outra_variante(tmp_path):
    plano = plano_com(tmp_path, "NVC00842/A/NVC00842-DE-001.PDF", selecao=("NVC00842B",))
    assert dict(plano.problemas) == {
        "NVC00842B": "não encontrado na pasta base; parecido: "
                     "1 arquivo de NVC00842A (variante A em vez de B)"}


def test_letra_de_pasta_so_vale_dentro_da_pasta_do_mesmo_nvc(tmp_path):
    plano = plano_com(tmp_path, "NVC00999/A/NVC00842-DE-001.pdf", "outra/A/NVC00843-DE-001.pdf",
                      selecao=("NVC00842A", "NVC00843A"))
    assert [item for item, _ in plano.problemas] == ["NVC00842A", "NVC00843A"]


def test_documento_sem_variante_arquivo_com_em_outro_formato(tmp_path):
    assert problemas(tmp_path, "NVC01004/A/NVC01004A-LD-001.xlsm",
                     "NVC01004/A/NVC01004A-DE-001.pdf",
                     selecao=("NVC01004-LD-001", "NVC01004-DE-001")) == {
        "NVC01004-LD-001": "não encontrado na pasta base; parecido: "
                           "NVC01004/A/NVC01004A-LD-001.xlsm (com a variante A, em .xlsm)",
        "NVC01004-DE-001": "não encontrado na pasta base; parecido: "
                           "NVC01004/A/NVC01004A-DE-001.pdf (com a variante A)"}


def test_documento_com_extensao_na_lista(tmp_path):
    assert problemas(tmp_path, "NVC1-DE-001.pdf", selecao=("NVC1A-DE-001.pdf",)) == {
        "NVC1A-DE-001.pdf": "não encontrado na pasta base; parecido: "
                            "NVC1-DE-001.pdf (sem a variante A)"}


def test_varios_parecidos(tmp_path):
    texto = problemas(tmp_path, "NVC1B-DE-001.pdf", "NVC1C-DE-001.dwg",
                      selecao=("NVC1A-DE-001",))["NVC1A-DE-001"]
    assert texto == ("não encontrado na pasta base; parecido: "
                     "NVC1B-DE-001.pdf (variante B em vez de A), "
                     "NVC1C-DE-001.dwg (variante C em vez de A, em .dwg)")


def test_codigo_nvc_com_outra_variante(tmp_path):
    assert problemas(tmp_path, "NVC01004/A/NVC01004A-DE-001.pdf",
                     "NVC01004/A/NVC01004A-LD-001.xlsm",
                     selecao=("NVC01004B",)) == {
        "NVC01004B": "não encontrado na pasta base; parecido: "
                     "2 arquivos de NVC01004A (variante A em vez de B)"}


def test_sem_parecido_mantem_mensagem(tmp_path):
    assert problemas(tmp_path, "NVC2A-DE-001.pdf", "NVC1A-LI-001.pdf",
                     selecao=("NVC1A-DE-001", "NVC3")) == {
        "NVC1A-DE-001": "não encontrado na pasta base",
        "NVC3": "não encontrado na pasta base"}


def test_zero_no_lugar_da_letra_o_no_tipo(tmp_path):
    criar(tmp_path, "obra/NVC00832/A/NVC00832A-FO-002.pdf")
    plano = planejar_fluxo(ParametrosFluxo(tmp_path / "obra", "Entrega", TIPOS,
                                           selecao=("NVC00832A-F0-002",)))
    assert plano.problemas == []
    assert [i.origem.name for i in plano.itens if i.acao == "copiar"] == [
        "NVC00832A-FO-002.pdf"]
