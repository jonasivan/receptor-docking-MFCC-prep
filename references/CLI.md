# Interface de linha de comando

Todos os caminhos podem ser absolutos ou relativos ao diretório de execução. Os exemplos assumem um Python 3 com as dependências instaladas e execução a partir da pasta do pacote.

## Opções comuns

| Opção | Etapas | Comportamento |
| --- | --- | --- |
| `--input CAMINHO` | Todas | Obrigatória; arquivo local `.pdb`, `.cif` ou `.mmcif`, com um único modelo |
| `--json-out CAMINHO` | Todas | Opcional; grava JSON, além de stdout; destino não pode existir |
| `--platform CPU` | Todas | Padrão; CPU com uma thread configurada nas operações usadas |
| `--platform Reference` | Todas | Alternativa do OpenMM usada nos testes de integração |
| `--help` | Programa ou subcomando | Mostra ajuda sem importar dependências científicas |
| `--version` | Programa | Mostra a versão do programa |

## Auditoria sem alteração de coordenadas

```text
python scripts/prepare_pdb.py audit --original original.cif --input repaired.cif --ph 7.4 --json-out audit.json
```

Forneça o depósito experimental em `--original`, a estrutura preparada em `--input` e o pH usado no preparo. A comparação seleciona no original os IDs proteicos presentes na saída. Verifique separadamente se eles correspondem à composição que se pretendia manter. Essa etapa calcula métricas geométricas e estimativas de protonação. Não calcula energia nem altera coordenadas. Uma mudança ou comprimento atípico de dissulfeto produz revisão e impede que a via de minimização com proveniência compatível prossiga. Veja os [critérios](QUALITY.md).

## Inspeção

```text
python scripts/prepare_pdb.py inspect --input receptor.cif --json-out inspect.json
```

Não escreve uma estrutura modificada. Os grupos de sequência cobrem cadeias inteiramente proteicas; cadeias mistas são identificadas e precisam de análise de seus componentes. Os grupos não indicam redundância biológica.

## Reparo

```text
python scripts/prepare_pdb.py repair --input receptor.cif --output repaired.cif --chains A,C --ph 7.4 --json-out repair.json --report repair.md
```

| Opção | Padrão | Efeito |
| --- | --- | --- |
| `--output` | Obrigatória | Estrutura de saída; extensão define PDB ou mmCIF |
| `--chains` | Obrigatória | IDs de cadeias proteicas separados por vírgula; todos devem existir e ser inequívocos |
| `--ph` | `7.4` | Valor finito entre 0 e 14 para adicionar hidrogênios à proteína |
| `--include-termini` | Desativada | Inclui resíduos de sequência ausentes nas extremidades |
| `--keep-water` | Desativada | Preserva todas as águas da entrada, separando suas cadeias e registrando o mapeamento |
| `--no-hydrogens` | Desativada | Não adiciona hidrogênios; não remove hidrogênios existentes; omite energia |
| `--allow-missing-sequence` | Desativada | Aceita cadeias sem pareamento de sequência; não reconstrói lacunas desconhecidas |
| `--seed` | `2026` | Inteiro positivo passado ao reparo de átomos do PDBFixer |
| `--report` | Ausente | Relatório Markdown adicional |

O arquivo `<output>.prep.json` é automático. Ele contém o mapa de coordenadas originais retidas, cobertura de sequência, resíduos reconstruídos, pH e hashes. Não pode ser usado com outra estrutura alterada.

Todos os componentes que não sejam proteínas reconhecidas são removidos por padrão. Não existem `--keep-ligand`, `--keep-metal`, `--keep-glycan` ou seleção por distância. Águas mantidas não são completadas pelo protocolo de proteína e não podem seguir para a minimização atual.

## Minimização

```text
python scripts/prepare_pdb.py minimize --input repaired.cif --output minimized.cif --restrain-backbone --restraint-k 1000 --max-steps 500 --tolerance 10 --json-out minimize.json --report final.md
```

| Opção | Padrão | Efeito |
| --- | --- | --- |
| `--output` | Obrigatória | Estrutura gravada e relida antes da auditoria final |
| `--max-steps` | `500` | Máximo de iterações da minimização; inteiro positivo; zero é recusado |
| `--restrain-backbone` | Desativada | Ativa restrição harmônica no conjunto elegível N/CA/C/O |
| `--restraint-k` | `1000` | Constante positiva finita em kJ/(mol·nm²), usada somente se a restrição estiver ativa |
| `--tolerance` | `10` | Tolerância positiva finita em kJ/(mol·nm) |
| `--provenance` | `<input>.prep.json` | Caminho alternativo da proveniência; se explícito, deve existir |
| `--report` | Ausente | Relatório Markdown adicional |

Sem o arquivo de proveniência automático, a minimização pode executar, mas não pode passar na triagem final porque falta a referência experimental. Se um arquivo de proveniência existir e estiver incompatível, a execução é recusada.

O orçamento máximo não é a contagem executada; a interface atual registra `iterations_executed=null`. A força residual da função objetivo na saída relida fornece o critério local de convergência. Não há dinâmica molecular neste comando.

## Controles da versão 2.1.1

Quando `error_type=disulfide_review`, a minimização é interrompida antes da criação do sistema energético. Examine a conectividade do original e da saída. O estado `skipped_disulfide_review` na energia do reparo indica a mesma necessidade de revisão. Os campos experimentais com correspondência inequívoca têm ocupação e fator B recuperados com o Gemmi.

## Arquivos e falhas

O programa verifica conflitos antes do processamento. Os resultados são preparados em arquivos temporários e publicados sem sobrescrita. Uma falha de publicação tratável remove as saídas recém-criadas daquela tentativa. Queda do processo ou do computador não tem garantia transacional entre múltiplos arquivos; nessa situação, confira hashes e presença do conjunto completo.

| `error_type` | Significado ou ação |
| --- | --- |
| `invalid_arguments` | Corrigir parâmetros, faixas ou opções |
| `input_not_found` / `unsupported_format` | Corrigir caminho ou formato |
| `missing_dependency` | Selecionar Python 3 e provisionar bibliotecas |
| `multiple_models` | Separar o modelo desejado antes do preparo |
| `invalid_chains` / `ambiguous_atom_id` | Resolver IDs ausentes, repetidos ou ambíguos |
| `sequence_metadata_required` | Fornecer metadados utilizáveis ou aceitar a limitação explicitamente |
| `unsupported_residue` / `network_disabled` | Fornecer definição local compatível por outro protocolo; não baixar durante a execução |
| `pdb_identifier_limit` / `pdb_atom_limit` | Escolher mmCIF |
| `roundtrip_mismatch` / `chain_mapping_changed` | Revisar a representação; saída não publicada |
| `unsupported_energy_system` | A via energética não aceita a composição presente |
| `invalid_coordinates` / `nonfinite_energy` / `nonfinite_force` | Revisar dados ou geometria |
| `provenance_missing` / `provenance_mismatch` | Restaurar a proveniência correspondente ou usar a entrada correta |
| `path_conflict` / `output_exists` | Escolher caminhos novos e distintos |
| `processing_error` | Consultar mensagem da biblioteca ou do sistema de arquivos |

Energia indisponível em `repair` é um resultado de revisão dentro de uma operação concluída; não necessariamente um erro de execução. Em `minimize`, falha de parametrização impede a operação.

## Diferenças da proposta colada

O contrato JSON mudou para `schema_version=2`. `pdb_audit` foi substituído por `structure_audit`, válido para ambos os formatos. `unique_protein_groups` foi substituído por `sequence_groups`. A seleção automática de uma cópia por grupo foi desativada. As previsões de átomos ausentes são nomeadas como previsões, não como contagens completas de átomos adicionados. A unidade da restrição foi explicitada e a configuração energética usa `constraints=None` para auditar diretamente o gradiente residual.
