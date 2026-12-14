# Interpretação científica e relato dos métodos

## O que o cálculo mede

A minimização resolve um problema local de energia potencial sob o campo de força e a composição escolhidos. A configuração implementada usa `amber14-all.xml` e `implicit/gbn2.xml`, `NoCutoff` e ausência de vínculos holonômicos. O integrador é criado somente para o contexto; não são executados passos de dinâmica molecular. A combinação Amber/solvente implícito e os métodos de interação suportados são descritos no [guia do OpenMM](https://docs.openmm.org/latest/userguide/application/02_running_sims.html).

A restrição harmônica tem a forma `E = 0,5 × k × Σ||r − r₀||²`. A constante k é expressa em kJ/(mol·nm²). O conjunto restrito e as posições de referência precisam constar do relato. A avaliação da energia física antes e depois desativa esse termo; a avaliação da força residual da função objetivo mantém o termo ativo quando utilizado.

Distâncias fixas entre átomos pesados servem para localizar contatos extremos. Elas não equivalem a uma análise completa por raios de van der Waals, não examinam contatos de hidrogênios e não substituem validação de ligações, ângulos, quiralidade, rotâmeros e conformação do backbone.

A reconstrução de uma sequência ausente produz um modelo. A minimização desse modelo não demonstra que a conformação reconstruída é a observada experimentalmente. Essa distinção se mantém para alças curtas, longas e terminais incluídos.

## Metadados e formato

`keepIds=True` depende de identificadores compatíveis com o formato de destino. Esta implementação valida os limites do PDB e verifica a saída por releitura; mmCIF é a alternativa para identificadores longos. Consulte os contratos de [PDBFile](https://docs.openmm.org/latest/api-python/generated/openmm.app.pdbfile.PDBFile.html) e [PDBxFile](https://docs.openmm.org/latest/api-python/generated/openmm.app.pdbxfile.PDBxFile.html).

O fluxo preserva a referência de coordenadas no arquivo auxiliar; não conserva integralmente todos os metadados do depósito. Conserve o arquivo bruto, sua origem e as informações sobre montagem, resolução e seleção de modelo em seu registro do estudo.

## Modelo de Materiais e Métodos

Preencha os campos abaixo somente depois de executar e revisar o caso. Exclua as partes não realizadas.

> A estrutura de [receptor, identificador e origem local] foi preparada com receptor-docking-mfcc-prep [versão], Python [versão], PDBFixer [versão] e OpenMM [versão]. Foram mantidas as cadeias [IDs], representando [montagem/hipótese], e removidos [componentes e justificativa]. Foram substituídos [resíduos] e reconstruídos [trechos], a partir de [metadados de sequência]. [Terminais específicos] foram [omitidos/incluídos]. Hidrogênios foram adicionados para pH [valor]. O reparo incluiu as operações internas de otimização do PDBFixer. A estrutura foi então minimizada com Amber14 e solvente implícito GBn2, sem vínculos holonômicos, com limite de [iterações] e tolerância de [valor] kJ/(mol·nm), [sem restrição/com restrição harmônica de backbone de k = valor kJ/(mol·nm²), aplicada a conjunto]. Na estrutura gravada e relida, a energia física variou de [antes] para [depois] kJ/mol, desconsiderando o termo de restrição na comparação. O RMSD de Cα após alinhamento foi [valor] Å em relação à entrada reparada e [valor ou indisponibilidade] Å em relação aos átomos experimentais preservados. A triagem apresentou [contatos severos/moderados], força residual de [valor] kJ/(mol·nm) e [situação de revisão]. Os trechos reconstruídos e a adequação da montagem/interface foram avaliados por [procedimento efetivamente realizado].

Não substitua os campos por valores dos exemplos ou testes. Não escreva que houve validação experimental, estabilidade dinâmica, convergência ou aprovação da interface se esses procedimentos não tiverem sido realizados.

## Reprodução e fontes

Registre hashes, ambiente, comandos, plataforma, sementes, composição, pH, mapas de resíduos/átomos e razões de revisão. O PDBFixer pode usar otimizações internas e possui caminhos de obtenção de definições externas; o wrapper implementado bloqueia esses downloads durante a execução. Detalhes podem variar com a versão da dependência. [Implementação do PDBFixer](https://github.com/openmm/pdbfixer/blob/master/pdbfixer/pdbfixer.py)
