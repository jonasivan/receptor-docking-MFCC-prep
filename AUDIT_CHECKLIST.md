# Auditoria técnica da preparação estrutural

## Integridade do pacote

- [ ] `SKILL.md` possui metadados válidos e todos os links locais existem.
- [ ] `scripts/prepare_pdb.py` compila em Python 3 e `--help` funciona sem dependências científicas.
- [ ] Versões testadas, resultado dos testes e limitações estão documentados.
- [ ] O ZIP não inclui ambiente virtual, caches, dados de usuário ou saídas temporárias.

## Rede e arquivos

- [ ] Inspeção, reparo e minimização usam caminhos locais e são executados sob o bloqueio de rede.
- [ ] Definição desconhecida é recusada; não há download oculto aceito como sucesso.
- [ ] Entrada, proveniência e destinos não colidem; destinos existentes não são sobrescritos.
- [ ] Erros retornam JSON legível e código diferente de zero.
- [ ] Estruturas são verificadas por escrita/releitura antes da publicação.

## Seleção e reparo

- [ ] A seleção completa de cadeias é validada, incluindo IDs ausentes ou ambíguos.
- [ ] Sequência idêntica não é tratada como permissão de excluir uma subunidade.
- [ ] Metadados são avaliados por cadeia, com correspondência inequívoca.
- [ ] Substituições não quebram silenciosamente a associação com a sequência.
- [ ] Resíduos internos, terminais e átomos terminais têm decisões distintas.
- [ ] Resíduos reconstruídos continuam sujeitos a revisão de modelo.
- [ ] IDs longos são preservados em mmCIF ou recusados em PDB.
- [ ] Águas ficam fora da configuração energética atual e seu remapeamento é explícito.

- [ ] Conferir a ocupação e o fator B de átomos observados após a escrita.
- [ ] Verificar pares curtos de enxofre mesmo sem ligação declarada.
- [ ] Excluir grupos terminais da comparação de protonação das cadeias laterais.

## Cálculos

- [ ] Choques intrarresíduo, entre resíduos adjacentes e entre SG não ligados são detectados.
- [ ] Pares 1–2/1–3 são excluídos por conectividade, com política 1–4 explícita.
- [ ] O mínimo de distância inclui pares acima do limiar de choques.
- [ ] Kabsch remove rotação/translação, não aceita reflexão e trata conjuntos pequenos.
- [ ] Energia pura não inclui a restrição externa na comparação antes/depois.
- [ ] Dissulfetos internos e histidinas são verificados após serialização e parametrização.
- [ ] O RMSD local é distinguido do RMSD da referência experimental preservada.
- [ ] A força residual é medida na saída relida; limite de iterações não é prova de convergência.

## Decisões e comunicação

- [ ] Energia indisponível, ausência de referência ou ausência de hidrogênios não geram aprovação.
- [ ] Limiares de RMSD são apresentados como critérios locais, não universais.
- [ ] Autorizações existentes são respeitadas; novas decisões biológicas são explicitadas.
- [ ] Repetições corretivas têm condição de parada.
- [ ] Métodos e relatórios usam somente valores efetivamente obtidos.

## Casos adicionais para uso em produção

Além dos testes incluídos, validar entradas reais do domínio: depósitos com `auth_asym_id`/`label_asym_id` divergentes, códigos de inserção complexos, numeração não monotônica, alternativas conformacionais, estruturas muito grandes e ligantes covalentes. Esses casos não são implicitamente cobertos por um teste de proteína pequena.

Classifique novos achados como **críticos** quando houver aprovação falsa, alteração silenciosa ou impossibilidade de execução; **moderados** quando houver limitação de entrada/saída, cálculo ou tratamento de erro; **opcionais** para desempenho e ergonomia sem impacto sobre correção. Anexe um caso mínimo reproduzível e separe falha computacional de decisão biológica.
