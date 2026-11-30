"""Conferência de uma lista de documentos contra os PDFs de uma pasta (somente leitura).

Cada item da lista procura o PDF de mesmo nome: "NVC00741A-DE-002.DWG" procura
"NVC00741A-DE-002.pdf". A busca inclui subpastas e não diferencia maiúsculas.

Só os PDFs da pasta contam: outros formatos (.zip, .DWG, Word/Excel…) não fazem parte da
entrega final e são ignorados. Quando o PDF falta, o item ganha uma observação se existir
um PDF de nome parecido que só difere na variante (NVC00138-DE-002 x NVC00138A-DE-002).

Opcionalmente só alguns tipos são verificados (DE, LI…, como no Fluxo): os documentos da
lista de outro tipo aparecem como "Ignorado" e não contam como presentes nem faltando.

Um PDF sem a variante no nome dentro da pasta da variante (NVC00842/A/NVC00842-DE-001.pdf)
vale como NVC00842A-DE-001: fica "Presente", com uma observação.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .arquivos import listar_arquivos, tipo_documento
from .constantes import PDF
from .erros import ErroValidacao
from .espaco import EspacoTrabalho
from .fluxo import separar_selecao
from .parecidos import IndiceParecidos, nome_efetivo, sem_extensao as _nome_sem_extensao

def nome_pdf(documento: str) -> str:
    """Nome do PDF que corresponde ao documento da lista."""
    return _nome_sem_extensao(documento) + PDF


@dataclass
class ItemVerificacao:
    documento: str  # como digitado na lista
    pdf: str  # nome procurado
    encontrados: list[Path] = field(default_factory=list)
    observacao: str = ""  # faltando: PDF de nome parecido; ignorado: o motivo
    ignorado: bool = False  # tipo fora dos tipos verificados

    @property
    def presente(self) -> bool:
        return bool(self.encontrados)

    @property
    def situacao(self) -> str:
        if self.ignorado:
            return "Ignorado"
        if not self.encontrados:
            return "Faltando"
        if len(self.encontrados) == 1:
            return "Presente"
        return f"Presente ({len(self.encontrados)} lugares)"


@dataclass
class ResultadoVerificacao:
    raiz: Path
    itens: list[ItemVerificacao]

    @property
    def verificados(self) -> list[ItemVerificacao]:
        return [i for i in self.itens if not i.ignorado]

    @property
    def presentes(self) -> list[ItemVerificacao]:
        return [i for i in self.verificados if i.presente]

    @property
    def faltando(self) -> list[ItemVerificacao]:
        return [i for i in self.verificados if not i.presente]

    @property
    def ignorados(self) -> list[ItemVerificacao]:
        return [i for i in self.itens if i.ignorado]

    @property
    def resumo(self) -> str:
        texto = (f"{len(self.presentes)} de {len(self.verificados)} presentes · "
                 f"{len(self.faltando)} faltando")
        com_observacao = sum(1 for i in self.faltando if i.observacao)
        if com_observacao:
            texto += f" ({com_observacao} com nome parecido)"
        if self.ignorados:
            texto += f" · {len(self.ignorados)} ignorados (tipo não verificado)"
        return texto


def verificar_documentos(pasta: Path | str, texto: str,
                         tipos: frozenset[str] | None = None) -> ResultadoVerificacao:
    """Confere cada documento da lista. Não grava nada na pasta.

    `tipos` (ex.: {"DE", "LI"}) limita a verificação a esses tipos; None/vazio = todos.
    Documento sem tipo reconhecível no nome é sempre verificado."""
    documentos = separar_selecao(texto)
    if not documentos:
        raise ErroValidacao("Informe ao menos um documento.")
    espaco = EspacoTrabalho.abrir(pasta)
    pdfs: dict[str, list[Path]] = {}
    pela_pasta: dict[str, list[Path]] = {}  # nome com a variante da pasta -> PDFs
    parecidos = IndiceParecidos(espaco.relativo)
    for caminho in listar_arquivos(espaco):
        if caminho.suffix.casefold() != PDF:
            continue  # só PDFs vão para a entrega final
        pdfs.setdefault(caminho.stem.casefold(), []).append(caminho)
        efetivo = nome_efetivo(caminho)
        if efetivo != caminho.stem:
            pela_pasta.setdefault(efetivo.casefold(), []).append(caminho)
        parecidos.adicionar(caminho)

    def observar(nome: str) -> str:
        return "; ".join(f"nome parecido: {s}" for s in parecidos.do_documento(nome))

    itens = []
    for doc in documentos:
        nome = _nome_sem_extensao(doc)
        tipo = tipo_documento(Path(nome + PDF))
        if tipos and tipo and tipo not in tipos:
            itens.append(ItemVerificacao(doc, nome_pdf(doc), [],
                                         f"tipo {tipo} não verificado", ignorado=True))
            continue
        encontrados = list(pdfs.get(nome.casefold(), []))
        observacao = "" if encontrados else observar(nome)
        if not encontrados and nome.casefold() in pela_pasta:
            encontrados = list(pela_pasta[nome.casefold()])
            observacao = "nome do arquivo sem a variante (vale a da pasta)"
        itens.append(ItemVerificacao(doc, nome_pdf(doc), encontrados, observacao))
    return ResultadoVerificacao(espaco.raiz, itens)


def documentos_faltando(resultado: ResultadoVerificacao) -> str:
    """Nomes (sem extensão) dos que faltam, sem repetidos, prontos para colar no Fluxo."""
    vistos: dict[str, str] = {}
    for item in resultado.faltando:
        nome = _nome_sem_extensao(item.documento)
        vistos.setdefault(nome.casefold(), nome)
    return ", ".join(vistos.values())
