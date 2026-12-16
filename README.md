# receptor-docking-mfcc-prep

**Prepara o arquivo 3D de uma proteína para ser usado em docking, conversando com o Claude.**

## O que é isto?

*Docking* é uma simulação que testa como uma molécula (por exemplo, um candidato a remédio) se encaixa em uma proteína, chamada de **receptor**.

O arquivo 3D da proteína quase nunca vem pronto para essa simulação. Podem faltar pedaços, faltar os hidrogênios ou sobrar moléculas que não interessam. Esta ferramenta encontra esses problemas, corrige o que você autorizar e entrega um relatório do que foi feito.

Ela é uma *skill*: um conjunto de instruções e programas que ensina o Claude Code a fazer essa tarefa. Você pede em português e o Claude executa os comandos.

## O que ela faz e o que não faz

| Faz | Não faz |
| --- | --- |
| Mostra o que há no arquivo e o que está faltando | Não executa o docking |
| Completa partes ausentes e adiciona hidrogênios | Não faz cálculos MFCC, apesar do nome |
| Remove o que não é proteína | Não escolhe sozinha quais partes da proteína usar |
| Ajusta de leve a estrutura para aliviar átomos muito próximos | Não prevê a estrutura de uma proteína a partir da sequência |
| Compara o resultado com o arquivo original | Não garante que o resultado esteja biologicamente correto |

> **Atenção:** a correção remove ligantes, metais, cofatores e açúcares. Se algum deles for importante no seu estudo, avise o Claude antes e não use esta ferramenta para essa etapa.

## Do que você precisa

- Um computador com Windows de 64 bits e cerca de 500 MB livres.
- [Claude Code](https://code.claude.com/docs/en/overview), com uma conta ativa.
- [Git](https://git-scm.com/download/win), o programa que baixa esta ferramenta.
- [Python 3.11 de 64 bits](https://www.python.org/downloads/windows/). Outras versões não servem.

Não é preciso ter conta no GitHub.

## Como instalar

Faça isto uma única vez.

**1. Abra o PowerShell.** No menu Iniciar, digite `PowerShell` e tecle Enter. Use essa janela, e não o chat do Claude.

**2. Confira se o Git e o Python estão instalados.** Cada comando deve responder com um número de versão.

```powershell
git --version
```

```powershell
py -3.11 --version
```

**3. Baixe a ferramenta.**

```powershell
git clone https://github.com/jonasivan/receptor-docking-MFCC-prep.git "$HOME\.claude\skills\receptor-docking-mfcc-prep"
```

**4. Instale os componentes.** Pode levar alguns minutos.

```powershell
py -3.11 "$HOME\.claude\skills\receptor-docking-mfcc-prep\scripts\instalar.py"
```

A instalação deu certo se a última linha começar com `Dependencias verificadas`.

**5. Feche e abra o Claude Code.**

## Como usar

**1. Tenha o arquivo da proteína.** Ele deve terminar em `.cif`, `.mmcif` ou `.pdb`. Se ainda não tiver, procure a proteína no [RCSB PDB](https://www.rcsb.org/), um banco público de estruturas, e baixe no formato *PDBx/mmCIF*.

**2. Abra o Claude Code e faça o pedido,** trocando o caminho pelo do seu arquivo:

```text
/receptor-docking-mfcc-prep "C:\dados\minha-proteina.cif"
```

Se preferir, escreva com suas palavras: *"Prepare a proteína do arquivo C:\dados\minha-proteina.cif para docking."*

**3. Responda às perguntas.** O Claude mostra o que encontrou, recomenda um caminho e pede sua decisão. As perguntas mais comuns são:

- **Quais cadeias manter?** Cadeias são as partes que formam a proteína, identificadas por letras (A, B, C...).
- **Qual pH usar?** O padrão é 7,4, próximo ao do sangue. Use o do seu experimento, se souber.
- **Reconstruir os trechos que faltam?** Trechos reconstruídos são estimativas do programa, não dados experimentais.
- **Onde salvar?** Só pergunta se você ainda não tiver definido uma pasta.

Se não souber responder, peça ao Claude que explique as opções. Em uma pesquisa, confirme as escolhas com alguém da área.

**4. Veja os resultados.** Seu arquivo original não é alterado.

## O que acontece com o seu arquivo

| Etapa | O que acontece |
| --- | --- |
| 1. Inspeção | O programa lê o arquivo e lista o que há nele. Nada é modificado. |
| 2. Reparo | Depois da sua autorização, completa e limpa uma cópia. |
| 3. Ajuste fino | Também com autorização, move levemente os átomos para aliviar choques entre eles. O nome técnico é *minimização*. |

O programa confere a qualidade depois do reparo e do ajuste. Se encontrar algo suspeito, ele avisa e pode não seguir para a etapa 3.

## Onde ficam os resultados

Cada trabalho ganha uma pasta numerada, por exemplo `2026-001 - Minha proteína`:

| Pasta | O que tem dentro |
| --- | --- |
| `01-entrada` | O arquivo original |
| `02-processamento` | Arquivos intermediários |
| `03-resultados` | **A proteína preparada** |
| `04-relatorios` | **A explicação do que foi feito** |
| `05-validacao` | As conferências de qualidade |

Junto da proteína preparada há um arquivo terminado em `.prep.json`. Ele guarda o histórico da preparação: mantenha os dois juntos.

## Como entender o resultado

O relatório traz uma destas situações:

- **`review_required`**: há pontos que uma pessoa precisa avaliar. É comum e não significa que o programa falhou. Peça ao Claude: *"Explique cada motivo de revisão em linguagem simples."*
- **`local_checks_passed`**: a estrutura passou nas conferências do programa. Isso **não** prova que ela esteja pronta para o docking; a avaliação científica continua necessária.

## Problemas comuns

| O que aparece | O que fazer |
| --- | --- |
| `git` ou `py` não é reconhecido | Instale o Git ou o Python 3.11 e abra uma nova janela do PowerShell. |
| `Repository not found` | Confira se o endereço foi copiado por inteiro. |
| `destination path ... already exists` | A ferramenta já foi baixada. Vá para "Como atualizar". |
| O comando não aparece no Claude Code | Feche e abra o Claude Code. Confira se a instalação terminou sem erro. |
| A instalação foi interrompida | Repita o passo 4. |

Para outros erros, copie a mensagem e cole no Claude Code pedindo ajuda.

## Como atualizar

No PowerShell, execute os dois comandos, um de cada vez, e depois reabra o Claude Code:

```powershell
git -C "$HOME\.claude\skills\receptor-docking-mfcc-prep" pull --ff-only
```

```powershell
py -3.11 "$HOME\.claude\skills\receptor-docking-mfcc-prep\scripts\instalar.py"
```

## Seus dados

Os cálculos são feitos no seu computador, e a ferramenta não envia suas estruturas para o GitHub. Já o que aparece na conversa com o Claude é tratado conforme as configurações de privacidade da sua conta.

## Licença

Você pode usar, copiar, modificar e redistribuir esta ferramenta de graça, inclusive para fins comerciais, desde que mantenha o aviso de autoria. Ela é oferecida sem garantia. Esse é o resumo da [licença MIT](LICENSE); o que vale é o texto completo.

Os componentes baixados na instalação, como o OpenMM, têm licenças próprias. Veja os [avisos do OpenMM](references/OpenMM-Licenses.txt).

## Para quem quer mais detalhes

- [Manual técnico](references/MANUAL.md): uso sem o Claude, opções de instalação, testes e limites.
- [Organização das pastas](references/DEMANDAS.md) e como definir uma pasta padrão.
- [Comandos e opções](references/CLI.md).
- [Como as decisões são tomadas](references/PROTOCOL.md) e [critérios de qualidade](references/QUALITY.md).
- [Texto-modelo para Materiais e Métodos](references/METHODS.md).
- [Histórico de versões](CHANGELOG.md) e [testes realizados](VALIDATION.md).
