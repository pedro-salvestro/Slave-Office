"""Arquivos de nome parecido: mesmo NVC, tipo e sequência, só a variante muda.

Usado para explicar por que um documento não foi encontrado, por exemplo
"NVC00138A-DE-002" quando na pasta existe "NVC00138-DE-002.pdf" (sem a variante A).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path, PurePath

from .constantes import PDF

# NVC + número + variante opcional + tipo + sequência: NVC00138A-DE-002.
_DOCUMENTO = re.compile(r"NVC(\d+)([A-Z]?)-([A-Z]{2})-(\d+)", re.IGNORECASE)
# NVC no começo do nome: NVC00138A-DE-002 -> ("00138", "A").
_NVC = re.compile(r"NVC(\d+)([A-Z]?)(?![A-Z0-9])", re.IGNORECASE)
# NVC sem variante no começo do nome: NVC00842-DE-001 -> "NVC00842".
_NVC_SEM_VARIANTE = re.compile(r"NVC(\d+)(?![A-Z0-9])", re.IGNORECASE)
_PASTA_VARIANTE = re.compile(r"[A-Z]", re.IGNORECASE)
_PASTA_NVC = re.compile(r"NVC(\d+)", re.IGNORECASE)


def variante_da_pasta(caminho: PurePath) -> str:
    """Variante dada pela pasta quando o nome do arquivo não tem a letra:
    NVC00842/A/NVC00842-DE-001.PDF -> "A". Vazio se o nome já tiver variante ou a pasta
    não seguir o padrão NVC<número>/<letra>/."""
    achado = _NVC_SEM_VARIANTE.match(caminho.stem)
    pai, avo = caminho.parent, caminho.parent.parent
    if not achado or not _PASTA_VARIANTE.fullmatch(pai.name):
        return ""
    pasta_nvc = _PASTA_NVC.fullmatch(avo.name)
    if not pasta_nvc or pasta_nvc.group(1) != achado.group(1):
        return ""
    return pai.name.upper()


def nome_efetivo(caminho: PurePath) -> str:
    """Nome (sem extensão) com a variante da pasta, quando o arquivo não a tem:
    NVC00842/A/NVC00842-DE-001.PDF -> "NVC00842A-DE-001"; senão, o próprio nome."""
    variante = variante_da_pasta(caminho)
    if not variante:
        return caminho.stem
    fim = _NVC_SEM_VARIANTE.match(caminho.stem).end()
    return caminho.stem[:fim] + variante + caminho.stem[fim:]


def sem_extensao(documento: str) -> str:
    """Só o nome, sem pasta e sem extensão: 'a\\NVC1A-DE-001.DWG' -> 'NVC1A-DE-001'."""
    nome = PurePath(documento.replace("\\", "/")).name.strip()
    sufixo = PurePath(nome).suffix
    return nome[:-len(sufixo)] if sufixo else nome


def chave_documento(nome: str) -> tuple[str, str, str, str] | None:
    """(número, variante, tipo, sequência) de um nome NVC; None se não seguir o padrão."""
    achado = _DOCUMENTO.fullmatch(nome)
    if not achado:
        return None
    numero, variante, tipo, sequencia = achado.groups()
    return numero, variante.upper(), tipo.upper(), sequencia


def descrever_variante(procurada: str, encontrada: str) -> str:
    if not encontrada:
        return f"sem a variante {procurada}"
    if not procurada:
        return f"com a variante {encontrada}"
    return f"variante {encontrada} em vez de {procurada}"


class IndiceParecidos:
    """Índice dos arquivos de uma pasta para achar nomes que só diferem na variante."""

    def __init__(self, relativo: Callable[[Path], str]):
        self._relativo = relativo
        self._por_documento: dict[tuple[str, str, str], list[tuple[str, Path]]] = {}
        self._por_nvc: dict[str, dict[str, int]] = {}

    def adicionar(self, caminho: Path) -> None:
        nome = nome_efetivo(caminho)  # a pasta NVC…/A/ vale como variante A
        chave = chave_documento(nome)
        if chave:
            numero, variante, tipo, sequencia = chave
            self._por_documento.setdefault((numero, tipo, sequencia), []).append(
                (variante, caminho))
        nvc = _NVC.match(nome)
        if nvc:
            contagem = self._por_nvc.setdefault(nvc.group(1), {})
            variante = nvc.group(2).upper()
            contagem[variante] = contagem.get(variante, 0) + 1

    def do_documento(self, documento: str) -> list[str]:
        """'caminho (sem a variante A[, em .xlsm])' para cada arquivo do mesmo documento
        com outra variante. Vazio se o nome não seguir o padrão NVC."""
        chave = chave_documento(sem_extensao(documento))
        if not chave:
            return []
        numero, variante, tipo, sequencia = chave
        sugestoes = []
        for outra, caminho in self._por_documento.get((numero, tipo, sequencia), []):
            if outra == variante:
                continue
            detalhe = descrever_variante(variante, outra)
            if caminho.suffix.casefold() != PDF:
                detalhe += f", em {caminho.suffix}"
            sugestoes.append(f"{self._relativo(caminho)} ({detalhe})")
        return sugestoes

    def do_nvc(self, numero: str, variante: str) -> list[str]:
        """'N arquivos de NVC01004A (variante A em vez de B)' para cada outra variante."""
        sugestoes = []
        for outra, quantidade in sorted(self._por_nvc.get(numero, {}).items()):
            if outra == variante:
                continue
            plural = "arquivo" if quantidade == 1 else "arquivos"
            sugestoes.append(f"{quantidade} {plural} de NVC{numero}{outra} "
                             f"({descrever_variante(variante, outra)})")
        return sugestoes
