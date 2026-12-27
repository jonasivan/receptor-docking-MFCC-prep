# Manual técnico

Complemento do [README](../README.md) para quem administra a instalação ou executa os comandos sem o Claude. A versão vigente está em [VERSION](../VERSION).

## Opções de instalação

O instalador cria um ambiente Python isolado em `%LOCALAPPDATA%\skill-envs\receptor-docking-mfcc-prep`, fora da pasta da skill.

- `--venv <pasta>` usa outro local. Registre o interpretador na chave `python` do arquivo de configuração descrito abaixo (por exemplo, `"python": "D:\\envs\\rdock\\Scripts\\python.exe"`), para que a skill o encontre.
- `--wheels <pasta>` instala sem rede, a partir de arquivos `.whl`. Nesse modo o pip ignora índices e configurações remotas.

Execute o instalador em um PowerShell comum. Comandos executados de dentro do aplicativo Claude para Windows podem gravar `%LOCALAPPDATA%` em uma área visível só para o aplicativo.

Instalações anteriores à 2.2.0 tinham `.venv` dentro da pasta da skill. Depois de criar o novo ambiente, essa pasta pode ser removida.

### Pasta padrão das demandas

Copie [config.example.json](../config.example.json) para `%USERPROFILE%\.claude\skill-config\receptor-docking-mfcc-prep.json` e ajuste os caminhos. Esse arquivo fica fora da pasta da skill e vale também para a skill instalada como plugin da conta do Claude. O `config.local.json`, na pasta da skill e fora do Git, continua aceito quando o outro não existe. Veja [as convenções de demandas](DEMANDAS.md).

### Instalação por ZIP

Extraia o conteúdo em `%USERPROFILE%\.claude\skills\receptor-docking-mfcc-prep`, com `SKILL.md` diretamente nessa pasta, e execute o instalador. O ZIP não contém as dependências. Para atualizar, extraia a nova versão.

Consulte também a [documentação de skills do Claude Code](https://code.claude.com/docs/en/skills).

## Executar um caso sem o Claude

Este exemplo exige o arquivo de configuração descrito acima; sem ele, acrescente `--demandas <pasta>` ao comando `nova`. Execute cada etapa depois de revisar a anterior. Os IDs de cadeia `A` e `C` são ilustrativos: escolha-os de acordo com a inspeção.

```powershell
$py = Join-Path $env:LOCALAPPDATA 'skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe'
$skill = Join-Path $HOME '.claude\skills\receptor-docking-mfcc-prep'
$d = (& $py -X utf8 "$skill\scripts\demanda.py" nova --descricao "Receptor exemplo" | Out-String | ConvertFrom-Json).pasta
Copy-Item -LiteralPath 'C:\dados\receptor.cif' -Destination "$d\01-entrada\"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" inspect --input "$d\01-entrada\receptor.cif" --json-out "$d\02-processamento\inspect.json"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" repair --input "$d\01-entrada\receptor.cif" --output "$d\02-processamento\repaired.cif" --chains "A,C" --ph 7.4 --json-out "$d\02-processamento\repair.json" --report "$d\04-relatorios\repair.md"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" minimize --input "$d\02-processamento\repaired.cif" --output "$d\03-resultados\minimized.cif" --restrain-backbone --restraint-k 1000 --max-steps 500 --json-out "$d\05-validacao\minimize.json" --report "$d\04-relatorios\minimize.md"
```

A linha de comando não pede autorização humana. No uso com o Claude, vale o protocolo do [SKILL.md](../SKILL.md).

Para comparar um arquivo já preparado com o original, sem modificar coordenadas, use o comando `audit` descrito na [interface](CLI.md).

Se o arquivo não tiver metadados de sequência utilizáveis, `repair` interrompe o processamento. Use `--allow-missing-sequence` somente depois de aceitar que cadeias não pareadas não terão lacunas reconstruídas e continuarão em revisão.

Prefira mmCIF quando houver IDs longos. A saída PDB é recusada se os identificadores excederem seus limites; o programa não os renomeia silenciosamente.

## Arquivos de resultado

Mantenha lado a lado a estrutura e o arquivo automático `<estrutura>.prep.json`. A minimização procura essa proveniência por padrão. Se a estrutura mudar depois do reparo, o hash deixará de corresponder e a minimização com essa proveniência será recusada.

As saídas não preservam integralmente os cabeçalhos, alternativas conformacionais, ocupações, fatores B ou metadados do arquivo bruto. Guarde o original. A proveniência não substitui o depósito experimental nem a sequência completa.

O JSON é escrito no arquivo solicitado e em stdout. Falhas retornam código 1 e JSON em stderr; quando os caminhos são seguros, também gravam o JSON de erro. Código 0 indica conclusão computacional, não aprovação científica. Consulte [os campos do JSON](RESULTS.md) e [os critérios de qualidade](QUALITY.md).

## Limites

O programa não executa docking nem valida a montagem biológica. Não seleciona a interface, não prediz estados específicos de protonação por análise eletrostática avançada e não certifica alças reconstruídas. A via energética aceita proteínas padrão sem águas, com Amber14 e GBn2. Retenção seletiva de ligantes, cofatores, metais ou glicanos exige outro protocolo.

As saídas com `--keep-water` preservam todas as águas da entrada em cadeias separadas, com mapeamento explícito; não as filtram por proximidade nem completam sua geometria. Essas saídas permanecem fora da via energética atual.

## Reexecutar os testes

Execute na pasta da skill. O segundo comando também atualiza as evidências em `validation/`.

```powershell
$py = Join-Path $env:LOCALAPPDATA 'skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe'
& $py -X utf8 -m unittest discover -s tests -v
& $py -X utf8 tests/validate_release.py
```

Os testes usam estruturas locais distribuídas com OpenMM e PDBFixer, além de casos sintéticos. Não baixam estruturas e não dependem de conta externa.

## Conteúdo do pacote

| Arquivo | Uso |
| --- | --- |
| [SKILL.md](../SKILL.md) | Instruções operacionais do agente |
| [scripts/prepare_pdb.py](../scripts/prepare_pdb.py) | Programa `inspect`, `repair`, `audit` e `minimize` |
| [scripts/demanda.py](../scripts/demanda.py) | Cria e lista demandas numeradas |
| [scripts/instalar.py](../scripts/instalar.py) | Cria o ambiente Python |
| [DEMANDAS.md](DEMANDAS.md) | Convenções de demandas e pastas de trabalho |
| [PROTOCOL.md](PROTOCOL.md) | Seleção biológica, autorizações e decisões |
| [CLI.md](CLI.md) | Comandos, parâmetros, saídas e erros |
| [RESULTS.md](RESULTS.md) | Contrato JSON versão 2 |
| [QUALITY.md](QUALITY.md) | Critérios de qualidade |
| [METHODS.md](METHODS.md) | Interpretação científica e modelo de métodos |
| [AUDIT_CHECKLIST.md](../AUDIT_CHECKLIST.md) | Critérios de auditoria e liberação |
| [tests/test_prepare_pdb.py](../tests/test_prepare_pdb.py) | Testes numéricos e de integração |
| [requirements.txt](../requirements.txt) | Versões das dependências usadas na validação |
