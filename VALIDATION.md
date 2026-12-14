# Verificação da versão 2.1.1

A execução local de 14 de dezembro de 2026 completou 42 testes, sem falhas, erros ou casos ignorados. Consulte o [registro de execução](validation/tests.txt) e os [resultados com versões e hashes](validation/results.json).

Os 28 testes preexistentes cobrem os comandos de preparação, leitura de PDB/mmCIF, contatos, RMSD e sistemas de teste com OpenMM e PDBFixer. Os 14 novos testes cobrem mudanças de dissulfetos e bloqueio antes da simulação, raios atômicos e exclusões covalentes, perda de átomos de referência, deslocamento relativo de cadeias, sinal dos diedros, inversão do Cα, métodos indisponíveis e auditoria sem alteração de uma proteína de exemplo com PROPKA.

Execute `python tests/validate_release.py` no ambiente com as dependências de `requirements.txt` para atualizar as evidências. Para empacotar, execute `python scripts/build_package.py --output ../receptor-docking-mfcc-prep-2.1.1.zip` com um caminho novo. O pacote exclui o ambiente e os dados do caso particular.

A bateria verifica o comportamento do programa. Não mede sensibilidade, especificidade, qualidade de poses ou acurácia dos estados de protonação em receptores diversos.

Consulte [critérios de interpretação](references/QUALITY.md) para limites, faixas e cobertura da avaliação estereoquímica.
