# Verificação da versão 2.2.2

A execução local de 27 de dezembro de 2026 completou 63 testes, sem falhas, erros ou casos ignorados, em Python 3.11.3 no Windows x64. Consulte o [registro de execução](validation/tests.txt) e os [resultados com versões e hashes](validation/results.json).

Os 42 testes da versão 2.1.1 continuam cobrindo os comandos de preparação, leitura de PDB/mmCIF, contatos, RMSD, dissulfetos, estereoquímica e PROPKA; os algoritmos não mudaram. Os 21 testes novos (versões 2.2.0 a 2.2.2) cobrem a criação e a listagem de demandas, criações simultâneas, configuração inválida, configuração fora da pasta da skill, caminhos com espaços, acentos, `#` e colchetes, e a coerência entre `VERSION`, `CHANGELOG.md`, o nome da skill e o programa.

Execute `python tests/validate_release.py` no ambiente com as dependências de `requirements.txt` para atualizar as evidências. Para o ZIP de distribuição, use `git archive` sobre a tag da versão (ver [CHANGELOG.md](CHANGELOG.md)); `scripts/build_package.py --output <caminho novo>` gera a variante com `MANIFEST.json`. Para instalar sem rede, use `scripts/instalar.py --wheels <pasta>`. Os pacotes excluem o ambiente, a configuração local e os dados de casos.

A bateria verifica o comportamento do programa. Não mede sensibilidade, especificidade, qualidade de poses ou acurácia dos estados de protonação em receptores diversos.

Consulte [critérios de interpretação](references/QUALITY.md) para limites, faixas e cobertura da avaliação estereoquímica.
