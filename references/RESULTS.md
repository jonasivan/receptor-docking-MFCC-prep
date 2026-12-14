# Resultados JSON e proveniência

## Auditoria ampliada

O objeto `structural_qc` é adicionado a `audit`, `repair` e `minimize`. Inclui `disulfides`, `vdw`, `geometry`, `protonation`, `versions` e `review_reasons`. As situações de revisão descritas em [QUALITY.md](QUALITY.md) somam-se aos critérios anteriores. A proveniência do reparo inclui `original_disulfides`. Arquivos auxiliares anteriores sem esse campo mantêm a conectividade original como desconhecida.

Em 2.1, o RMS de força principal é por componente cartesiano. O valor vetorial histórico está em `vector_rms_kj_mol_nm`. Em `per_chain_ca_rmsd_global_fit_angstrom`, cada cadeia usa o alinhamento global comum.

## Novos campos da revisão 2.1.1

`short_sulfur_pairs` inclui contatos entre enxofres SG de CYS a menos de 1,8 Å, mesmo sem ligação registrada. O comando `inspect` mostra esses pares antes de reconstruir. O objeto `atom_fields` detalha a transferência de ocupação e fator B e a quantidade de átomos que receberam valores de modelo. `input_metadata` e `original_metadata` indicam ocupações zero, ambiguidades e anotações cis. A auditoria sinaliza a posição de uma ligação cis já descrita na entrada por `cis_annotated_in_original`. O campo `terminal` distingue grupos terminais de cadeias laterais no PROPKA.

## Convenções

O contrato tem `schema_version=2`. Números são emitidos sem arredondamento usado como critério de decisão. `null` significa métrica ausente ou não aplicável; não significa zero. NaN e infinito não são serializados como resultados válidos. As distâncias e RMSDs usam Å; as energias usam kJ/mol; coordenadas internas do OpenMM e a expressão da restrição usam nm.

Três estados têm funções distintas:

| Campo | Interpretação |
| --- | --- |
| `status=ok` | A operação computacional concluiu |
| `quality_status` | `not_assessed`, `review_required` ou `local_checks_passed` |
| `quality_gate_passed` | Booleano presente no reparo/minimização; não certifica docking |

`recommend_minimization` e `eligible_for_minimization` só aparecem no reparo. Um resultado pode precisar de revisão e não ser elegível para minimizar. O valor false de uma recomendação nunca substitui a análise de qualidade.

## Campos comuns de sucesso

`step`, `software_version`, `input_file`, `input_sha256`, `timestamp_utc`, `runtime` e `parameters` registram a execução. `runtime` informa versões, plataforma e política de rede. Reparo/minimização também incluem `output_file` e `output_sha256`. O timestamp UTC é explícito; a data local do relatório de validação usa a referência da sessão do usuário.

## Inspeção

| Campo | Conteúdo |
| --- | --- |
| `chains` | Índice, ID, classificação e contagens por cadeia |
| `has_seq_metadata` | Existência de algum registro de sequência; não garante cobertura |
| `sequence_coverage` | Resultado conservador por cadeia |
| `sequence_groups` | Hash da sequência completa observada/normalizada, comprimento e membros |
| `suggested_nonredundant_chains` | `null`: a biologia não é inferida desse agrupamento |
| `assembly_assessment` | Declara ausência de inferência de montagem |
| `heterogen_residue_counts` | Contagens de resíduos não proteicos e não água |
| `nonstandard_residues` | Substituições que o PDBFixer reconhece |
| `missing_internal_loops_preview` | Lacunas internas inferidas de correspondências inequívocas |
| `missing_termini_preview` | Resíduos terminais de sequência ausentes |

Os estados de `sequence_coverage` são `matched`, `missing_metadata`, `sequence_mismatch`, `ambiguous_alignment` ou `unsupported_numbering`. Uma lista vazia de lacunas em uma cadeia não pareada não comprova continuidade da sequência.

## Reparo

`repairs` registra substituições e componentes removidos, previsões de átomos ausentes/terminais, resíduos reconstruídos, maior trecho reconstruído, terminais omitidos e quantidade de átomos de referência preservados. `water_chain_mapping` informa renomeações deliberadas de cadeias de água. `structure_audit` confere átomos, resíduos, cadeias finais, cadeias proteicas e componentes não proteicos.

`initial_energy.status` pode ser `ok`, `unavailable`, `skipped_no_hydrogens` ou `skipped_disulfide_review`. Somente `ok` implica energia numérica utilizável. Uma energia positiva ou negativa não é usada isoladamente como diagnóstico de qualidade.

`experimental_rmsd_audit` compara átomos pesados de resíduos padrão originalmente observados e retidos com a saída reparada. Resíduos modificados que não pertenciam ao conjunto padrão original não entram nessa referência; essa cobertura restrita está declarada na proveniência.

## Contatos e RMSD

`steric_clashes` no reparo e `before`/`after` na minimização incluem:

- Contagem de átomos pesados examinados.
- `severe_clashes_count`: distância estritamente menor que 1,8 Å.
- `moderate_clashes_count`: distância entre 1,8 Å inclusive e 2,2 Å exclusive.
- `min_nonbonded_distance_angstrom`: mínimo real entre pares elegíveis, ou null se não houver pares.
- `top_clashes`: até dez contatos mais curtos, com identidades atômicas e distância.
- `exclusion_policy`: pares 1–2 e 1–3 excluídos pelo grafo de ligações; 1–4 incluídos.

As exclusões não dependem da igualdade de resíduos, da adjacência na lista ou do nome SG. Um dissulfeto só é excluído como par 1–2 quando a ligação está presente na topologia. A conectividade continua dependente da interpretação do arquivo pelo leitor e deve ser inspecionada em casos incomuns.

Cada relatório RMSD contém `ca_rmsd_angstrom`, `backbone_rmsd_angstrom`, `heavy_rmsd_angstrom`, `ca_atoms_compared`, `matched_heavy_atoms`, `unmatched_reference_atoms`, `max_ca_shift` e `per_chain_ca_rmsd_angstrom`. Cada seleção tem seu próprio alinhamento de Kabsch. O deslocamento máximo de Cα usa o alinhamento global de Cα; os RMSDs por cadeia usam alinhamentos independentes e não substituem a avaliação das interfaces.

O Kabsch aceita conjuntos degenerados de um ou dois átomos com uma solução de alinhamento, mas a triagem de qualidade exige ao menos três Cα. Isso evita usar um RMSD trivial como evidência de conservação estrutural.

## Minimização

`before`/`after` acrescentam energia potencial física sem a restrição externa. `energy_delta_kj_mol` é depois menos antes. `rmsd_audit` usa a entrada desta rodada; `experimental_rmsd_audit` usa o arquivo de proveniência, ou null se ausente.

`backbone_restraint` descreve ativação, constante, quantidade de átomos e seleção. `convergence.saved_output_objective_force_rms_kj_mol_nm` é √[ΣᵢΣα(Fᵢα²)/(3N)], incluindo a força da restrição quando ativa. A comparação com `tolerance_kj_mol_nm` ocorre depois da gravação simulada e releitura da estrutura. Arredondamento de coordenadas pode impedir que a saída gravada satisfaça a tolerância mesmo que o minimizador tenha encerrado internamente.

## Critérios locais implementados

No reparo, permanecem em revisão: cobertura de sequência não confirmada, resíduos reconstruídos, terminais de sequência omitidos, energia indisponível, qualquer choque severo/contato moderado, menos de três Cα de referência ou RMSD experimental de Cα ≥0,5 Å.

Na minimização, permanecem em revisão: contatos remanescentes, força residual acima da tolerância, referência experimental ausente, menos de três Cα, átomos de referência sem correspondência, RMSD local ou experimental de Cα ≥0,5 Å, deslocamento máximo local ou experimental de Cα ≥2 Å, cobertura de sequência não confirmada, reconstrução de resíduos ou omissão de terminais registrada na proveniência.

Os valores 0,5 Å e 2 Å são critérios conservadores escolhidos para esta ferramenta. Não constituem limiares universais de validade biológica. `review_reasons` informa quais condições se aplicaram, em identificadores legíveis por máquina. O agente deve explicá-las em linguagem comum.

## Proveniência

`<estrutura>.prep.json` contém `schema_version`, `source_sha256`, `prepared_sha256`, `reference_atoms`, `reference_scope`, `sequence_coverage`, `rebuilt_residues`, `skipped_termini`, `requested_chains`, `ph` e `replacements`.

Cada referência atômica contém uma chave `[chain_id, residue_id, insertion_code, residue_name, atom_name]` e uma coordenada em Å. O hash detecta alteração acidental/incompatibilidade da estrutura; não é assinatura digital nem prova contra adulteração conjunta dos dois arquivos. Ao minimizar novamente, a referência original permanece e o hash preparado é atualizado para a nova saída.

## Erros

Erros possuem `status=error`, `error_type`, `message`, `step` e `schema_version`. O programa retorna código 1. Não presume aprovação por não ter conseguido calcular uma métrica. `stdout` contém JSON apenas em sucesso; `stderr` contém o JSON de erro.
