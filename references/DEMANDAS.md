# Demandas

Cada caso atendido com esta skill é uma **demanda**: uma pasta própria, fora da pasta da skill, que pode ser retomada num chat novo.

## Nome e numeração

- Formato: `AAAA-NNN - Descrição curta`, por exemplo `2026-003 - Receptor exemplo cadeia A`.
- A numeração recomeça a cada ano. Antes de criar, verifique o maior número existente do ano.
- Não ponha dados pessoais no nome da pasta.
- Continuação de um caso reutiliza a mesma pasta.

## Onde criar

Escolha a pasta nesta ordem:

1. a pasta indicada pelo usuário;
2. a pasta da demanda aberta na sessão;
3. a pasta `demandas` definida em `config.local.json`, na pasta da skill.

Sem nenhuma delas, pergunte ao usuário. O arquivo `config.local.json` é local e fica fora do Git; o modelo é `config.example.json`.

Comandos, que funcionam de qualquer pasta (troque `$py` se o ambiente estiver em outro local, como indicado na chave `python` de `config.local.json`):

```powershell
$py = Join-Path $env:LOCALAPPDATA 'skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe'
$skill = Join-Path $HOME '.claude\skills\receptor-docking-mfcc-prep'
& $py -X utf8 "$skill\scripts\demanda.py" nova --descricao "Receptor exemplo cadeia A"
& $py -X utf8 "$skill\scripts\demanda.py" listar
& $py -X utf8 "$skill\scripts\demanda.py" info
```

Todos aceitam `--demandas <pasta>`. `nova` aceita `--ano AAAA`. A saída é JSON; erros saem em JSON com código 2. `nova` usa uma trava na pasta de demandas para que duas chamadas simultâneas não recebam o mesmo número, e só torna a pasta visível depois de criada por inteiro.

## Subpastas

| Pasta | O que esta skill grava |
|---|---|
| `01-entrada` | PDB ou mmCIF original, nunca alterado |
| `02-processamento` | JSON de `inspect`, estrutura reparada e seu `.prep.json`, saídas intermediárias |
| `03-resultados` | Estrutura final (minimizada ou reparada) com o `.prep.json` ao lado |
| `04-relatorios` | Relatórios `.md`, texto de Materiais e Métodos |
| `05-validacao` | JSON de `audit`, logs e alertas |

## LEIAME.md

Cada demanda tem um `LEIAME.md` com identificador, título, objetivo, datas, skill, versão (`VERSION`), commit, ambiente, entradas, parâmetros, procedimentos, decisões, resultados, validações, limitações, pendências e estado.

Estados: Planejada, Em processamento, Aguardando decisão, Em validação, Concluída, Concluída com ressalvas, Arquivada.

## Independência

- Cada demanda roda num chat novo, sem depender da memória de conversas anteriores.
- Nada de uma demanda é usado em outra sem pedido do usuário.
- Nada é gravado na pasta da skill.
- Reexecuções vão para uma subpasta `rev-AAAA-MM-DD_HHMM` dentro da subpasta afetada e não apagam resultados anteriores.
- Atualizar a skill não altera demandas concluídas: o `LEIAME.md` registra a versão e o commit usados.
