# Aba "Verificar" — plano de implementação

> **Para agentes:** use superpowers:executing-plans. Os passos usam `- [ ]`.

**Objetivo:** criar uma aba que confere, a partir de uma lista de documentos, quais têm PDF
numa pasta.

**Arquitetura:**
- o núcleo `gerenciador/nucleo/verificacao.py` não tem Qt e não grava nada;
- a aba `gerenciador/gui/aba_verificacao.py` roda o núcleo com `executar_em_segundo_plano`.

**Especificação:** `docs/superpowers/specs/2026-11-22-aba-verificar-design.md`

## Restrições globais

- A pasta verificada nunca é escrita.
- Textos:
  - situação: `"Presente"`, `"Presente (N lugares)"` ou `"Faltando"`;
  - resumo: `"{p} de {t} presentes · {f} faltando"`;
  - filtros: `("Todos", "Presentes", "Faltando")`;
  - botão: `"Copiar faltando"`.
- Chaves de configuração: `verificar/pasta` e `verificar/lista`.
- Ordem das abas: Fluxo de entrega, **Verificar**, Converter, Limpeza, Copiar por código,
  Relatórios.

## Pontos de atenção na revisão

1. **Item com caminho ou com espaços e aspas** (`" pasta\NVC1A-DE-001.pdf "`): usa só o
   nome. Teste na Tarefa 1.
2. **Lista vazia ou pasta inexistente:** gera `ErroValidacao` com mensagem clara. Teste na
   Tarefa 1.
3. **Um `.docx` com o mesmo nome, mas sem o PDF:** o item continua "Faltando". Teste na
   Tarefa 1.
4. **Extensão `.PDF` em maiúsculas na pasta:** conta como presente. Teste na Tarefa 1.
5. **Relatórios CSV e pastas temporárias `.pdf_*` na pasta:** são ignorados, porque
   `listar_arquivos` já os ignora. Teste na Tarefa 1.

---

### Tarefa 1: Núcleo

**Arquivos:** criar `gerenciador/nucleo/verificacao.py` e o teste
`tests/test_verificacao.py`.

**Interfaces que produz:**
- `nome_pdf(documento: str) -> str`: pega só o nome (descarta `\` e `/`), tira a
  extensão se houver e acrescenta `.pdf`.
- `@dataclass ItemVerificacao`, com:
  - `documento: str`;
  - `pdf: str`;
  - `encontrados: list[Path]`;
  - a propriedade `presente -> bool`;
  - a propriedade `situacao -> str`.
- `@dataclass ResultadoVerificacao`, com:
  - `raiz: Path`;
  - `itens: list[ItemVerificacao]`;
  - as propriedades `presentes`, `faltando` e `resumo -> str`.
- `verificar_documentos(pasta: Path | str, texto: str) -> ResultadoVerificacao`:
  - usa `separar_selecao` (de `fluxo.py`) e `EspacoTrabalho.abrir`;
  - monta um índice `stem.casefold() -> [Path]` só com PDFs, via `listar_arquivos`;
  - uma lista vazia gera `ErroValidacao("Informe ao menos um documento.")`.
- `documentos_faltando(resultado) -> str`: os nomes sem extensão, sem repetidos, na ordem,
  unidos com `", "`.

- [ ] **Passo 1: Escrever os testes.**
  - nome com extensão;
  - presente e faltando;
  - subpasta;
  - vários lugares;
  - `.PDF` em maiúsculas;
  - `.docx` sem PDF;
  - item repetido;
  - `X` e `X.svg`;
  - relatório e pasta temporária ignorados;
  - erros de validação;
  - `documentos_faltando`.
- [ ] **Passo 2:** rodar e confirmar que falha (RED).
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** rodar e confirmar que passa (GREEN).

### Tarefa 2: Aba

**Arquivos:**
- criar `gerenciador/gui/aba_verificacao.py`;
- modificar `gerenciador/gui/janela_principal.py` e `tests/test_gui_base.py` (ordem das
  abas);
- criar o teste `tests/test_gui_verificacao.py`.

**Interfaces que produz:** `AbaVerificacao(configuracoes)`, com:
- os widgets públicos `seletor`, `campo_lista`, `botao_verificar`, `rotulo_resumo`,
  `filtro` e `botao_copiar_faltando`;
- `tabela`, uma `TabelaItens(["Documento", "PDF procurado", "Onde"])`. A situação vai na
  coluna Status: verde quando presente, vermelho quando falta (`erro=True`);
- o filtro usa `filtrar_coluna(coluna_status, "Presente" | "Faltando")`;
- "Copiar faltando" grava `documentos_faltando` no `QApplication.clipboard()` e só fica
  habilitado quando há algo faltando.

- [ ] **Passo 1: Escrever os testes.**
  - verificar preenche o resumo, a tabela e o status;
  - o filtro "Faltando" mostra só os que faltam;
  - copiar faltando vai para a área de transferência;
  - pasta e lista são lembradas;
  - um erro de validação mostra aviso;
  - a ordem das abas.
- [ ] **Passos 2–4:** RED, implementar, GREEN e rodar a suíte inteira.

### Tarefa 3: README, `.exe` e revisão independente final
