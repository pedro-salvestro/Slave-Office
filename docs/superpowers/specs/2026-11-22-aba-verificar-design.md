# Aba "Verificar" — design (mudança pequena)

Data: 2026-11-22

**Intenção:** o usuário recebe uma lista de documentos de uma entrega e quer conferir se
cada um já existe **em PDF** numa pasta, por exemplo a entrega montada pelo Fluxo.

**Objetivos:**
- uma aba nova, "Verificar", na segunda posição, logo depois de "Fluxo de entrega";
- uma pasta, mais uma lista colada com itens separados por vírgula, ponto e vírgula ou um
  por linha;
- a busca é recursiva e mostra, para cada item, se está presente ou faltando e onde;
- o botão "Copiar faltando" copia os que faltam para colar no Fluxo.

**Fora do escopo (non-goals):**
- apontar PDFs da pasta que não estão na lista;
- gravar relatório CSV;
- aceitar sufixos de revisão.

**O que tornaria isto um fracasso (anti-goal):** gravar, mover ou apagar qualquer coisa
na pasta verificada.

**Abordagens:**
- **Aba própria (escolhida).** Reaproveita `separar_selecao` e `listar_arquivos`.
- **Encaixar no Fluxo de entrega (descartada).** Misturaria montar com conferir.

**Decisões do usuário:** item com extensão (`.DWG`, `.svg`, …) procura o `.pdf` de mesmo
nome (opção 1).

**Decisões do Claude (aprovadas pelo usuário):**
- **Comparação:** pelo nome do PDF sem extensão, sem diferenciar maiúsculas de
  minúsculas e por nome exato;
- **Repetições:** itens repetidos na lista aparecem uma vez;
- **Mesmo PDF:** `X` e `X.svg` viram duas linhas para o mesmo PDF;
- **Vários lugares:** um PDF achado em mais de um lugar aparece como
  "Presente (N lugares)", com todos os caminhos;
- **Filtro:** Todos, Presentes ou Faltando;
- **Memória:** a pasta e a lista são lembradas;
- **Execução:** em segundo plano.

## Adendo (2026-11-22): avisos para o que falta

**Pedido do usuário:** depois de 13 itens faltando na entrega real, avisar quando houver um
nome parecido.

**Comportamento:** a coluna "Observação" só aparece preenchida nos itens que faltam. Ela
mostra:
- `só existe como <ext>: <caminho>`, quando há o mesmo nome em outro formato (DWG,
  Word/Excel não convertido…);
- `nome parecido: <caminho> (sem a variante A | com a variante A | variante B em vez de A
  [, em <ext>])`, quando há um arquivo com o mesmo NVC, tipo e sequência e só a variante
  difere.

**Resumo:** acrescenta "(N com nome parecido ou outro formato)".

**Decisão do Claude:** o caso "só existe como .DWG" foi incluído junto, porque explica 9 dos 13
faltantes reais.

## Adendo (2026-11-26): só PDFs contam

**Pedido do usuário:** a aba confundia ao citar `.zip` de nome igual, que nunca vai para a
entrega final. A ideia é: lista do que **deve** estar na pasta final → o que está, o que
falta e, se houver, o PDF de nome parecido.

**Comportamento:** arquivos que não são PDF são ignorados por completo; o aviso
"só existe como <ext>" saiu e "nome parecido" só considera PDFs. O resumo passa a dizer
"(N com nome parecido)".

## Adendo (2026-11-26): tipos verificados, filtros por coluna, Status primeiro

- Campo "Tipos verificados" (padrão DE, LI, LD, PR, FO; vazio = todos; lembrado). Documento
  da lista de outro tipo vira "Ignorado" (cinza), não conta no resumo nem no
  "Copiar faltando". Documento sem tipo no nome é sempre verificado.
- Linha de filtros alinhada às colunas: lista Todos/Presentes/Faltando/Ignorados sobre a
  coluna Status e texto livre ("contém") nas demais; os filtros se somam.
- A coluna Status passa a ser a primeira.

**Revisão (mesmo dia):** a linha de filtros por coluna saiu. Ficam: "Mostrar" (situação),
"Tipos" (menu com um item marcável por tipo presente no resultado; os desmarcados continuam
desmarcados na próxima verificação) e "Pesquisar documento". A tabela ganhou a coluna Tipo.
