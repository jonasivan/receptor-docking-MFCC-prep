# receptor-docking-mfcc-prep

Skill pessoal para Claude Code no Windows x64. A versão atual (arquivo [VERSION](VERSION); histórico em [CHANGELOG.md](CHANGELOG.md)) inspeciona e prepara receptores proteicos em PDB ou mmCIF. Gera relatórios locais de qualidade e sinaliza decisões que exigem revisão. O escopo termina antes do docking.

## Instalação pelo GitHub

Pré-requisitos para a edição testada incluem Claude Code, Git e Python 3.11 de 64 bits com o inicializador `py`. O [repositório privado](https://github.com/jonasivan/receptor-docking-MFCC-prep) exige uma conta com acesso pelo GitHub. Evite colocar credenciais na URL.

Abra o PowerShell e execute o bloco abaixo. O destino é a pasta de skills pessoais do Claude Code. Se já existir uma instalação, confira sua origem antes de prosseguir.

```powershell
$url = 'https://github.com/jonasivan/receptor-docking-MFCC-prep.git'
$destino = Join-Path $HOME '.claude\skills\receptor-docking-mfcc-prep'
if (Test-Path -LiteralPath $destino) { throw 'Destino existente. Veja a secao de atualizacao.' }
git clone -- $url $destino
if ($LASTEXITCODE -ne 0) { throw 'Falha ao clonar o repositorio.' }
py -3.11 "$destino\scripts\instalar.py"
```

A instalação baixa as dependências em um ambiente Python isolado, fora da pasta da skill: `%LOCALAPPDATA%\skill-envs\receptor-docking-mfcc-prep`. Use `--venv <pasta>` para outro local e registre o interpretador na chave `python` de `config.local.json` (por exemplo, `"python": "D:\\envs\\rdock\\Scripts\\python.exe"`), para que a skill o encontre. Use `--wheels <pasta>` para instalar sem rede; nesse modo o pip ignora índices e configurações remotas. Os cálculos usam arquivos locais. O uso do próprio Claude Code segue as configurações de acesso e privacidade da conta.

Para gravar as demandas numa pasta padrão, copie [config.example.json](config.example.json) para `config.local.json` na pasta da skill e ajuste os caminhos. Esse arquivo fica fora do Git.

## Uso

Abra uma sessão do Claude Code em qualquer pasta. Digite `/receptor-docking-mfcc-prep` e confira se o comando aparece. Para inspecionar um arquivo, por exemplo, digite

```text
/receptor-docking-mfcc-prep "meu receptor.cif"
```

A primeira etapa deve apresentar a inspeção e as escolhas pendentes. Cada caso vira uma demanda numerada, fora deste repositório; veja [as convenções de demandas](references/DEMANDAS.md) e [o protocolo de decisões](references/PROTOCOL.md).

## Atualização pelo GitHub

Para a instalação feita com Git, revise a origem e obtenha as mudanças sem criar um merge local. Se houver alterações próprias, preserve-as antes de atualizar.

```powershell
$destino = Join-Path $HOME '.claude\skills\receptor-docking-mfcc-prep'
git -C $destino remote get-url origin
git -C $destino pull --ff-only
if ($LASTEXITCODE -ne 0) { throw 'Atualizacao interrompida.' }
py -3.11 "$destino\scripts\instalar.py"
```

Reabra o Claude Code e verifique a versão exibida pelo instalador. O ambiente Python e o `config.local.json` permanecem locais. Instalações anteriores à 2.2.0 tinham `.venv` dentro da pasta da skill; depois de instalar o novo ambiente, essa pasta pode ser removida.

## Instalação alternativa por ZIP

Extraia o conteúdo em `%USERPROFILE%\.claude\skills\receptor-docking-mfcc-prep`. Confira se `SKILL.md` está diretamente nessa pasta. Execute o comando do instalador acima após definir `$destino`. Instalações por ZIP precisam de nova extração para receber versões futuras. O arquivo de código-fonte não contém dependências pré-instaladas.

Consulte a [documentação de skills do Claude Code](https://code.claude.com/docs/en/skills) e a [validação do programa](VALIDATION.md).

## Verificação das seis etapas

Use [os critérios da versão 2.1](references/QUALITY.md) para interpretar os resultados de reparo, protonação, minimização, RMSD, contatos e estereoquímica. Para comparar um arquivo existente com o original sem modificar coordenadas, use o comando `audit` descrito na [interface](references/CLI.md).

## Conteúdo do pacote

| Arquivo | Uso |
| --- | --- |
| [SKILL.md](SKILL.md) | Instruções operacionais do agente |
| [scripts/prepare_pdb.py](scripts/prepare_pdb.py) | Programa `inspect`, `repair`, `audit` e `minimize` |
| [scripts/demanda.py](scripts/demanda.py) | Cria e lista demandas numeradas |
| [scripts/instalar.py](scripts/instalar.py) | Cria o ambiente Python fora da pasta da skill |
| [references/DEMANDAS.md](references/DEMANDAS.md) | Convenções de demandas e pastas de trabalho |
| [VERSION](VERSION) e [CHANGELOG.md](CHANGELOG.md) | Versão vigente e histórico |
| [references/PROTOCOL.md](references/PROTOCOL.md) | Seleção biológica, autorizações e decisões |
| [references/CLI.md](references/CLI.md) | Comandos, parâmetros, saídas e erros |
| [references/RESULTS.md](references/RESULTS.md) | Contrato JSON versão 2 e critérios de qualidade |
| [references/METHODS.md](references/METHODS.md) | Interpretação científica e modelo de métodos |
| [AUDIT_CHECKLIST.md](AUDIT_CHECKLIST.md) | Critérios de auditoria e liberação |
| [tests/test_prepare_pdb.py](tests/test_prepare_pdb.py) | Testes numéricos e de integração |
| [requirements.txt](requirements.txt) | Versões de dependências usadas na validação |

## Executar um caso

Para executar os comandos manualmente, crie a demanda, copie o arquivo original para `01-entrada` e siga as subpastas. Selecione as cadeias de acordo com a inspeção. Os IDs `A` e `C` são ilustrativos.

```powershell
$py = Join-Path $env:LOCALAPPDATA 'skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe'
$skill = Join-Path $HOME '.claude\skills\receptor-docking-mfcc-prep'
$d = (& $py -X utf8 "$skill\scripts\demanda.py" nova --descricao "Receptor exemplo" | Out-String | ConvertFrom-Json).pasta
Copy-Item -LiteralPath 'C:\dados\receptor.cif' -Destination "$d\01-entrada\"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" inspect --input "$d\01-entrada\receptor.cif" --json-out "$d\02-processamento\inspect.json"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" repair --input "$d\01-entrada\receptor.cif" --output "$d\02-processamento\repaired.cif" --chains "A,C" --ph 7.4 --json-out "$d\02-processamento\repair.json" --report "$d\04-relatorios\repair.md"
& $py -X utf8 "$skill\scripts\prepare_pdb.py" minimize --input "$d\02-processamento\repaired.cif" --output "$d\03-resultados\minimized.cif" --restrain-backbone --restraint-k 1000 --max-steps 500 --json-out "$d\05-validacao\minimize.json" --report "$d\04-relatorios\minimize.md"
```

Execute cada etapa depois de revisar a anterior. No uso por agente, o protocolo de autorização do [SKILL.md](SKILL.md) continua aplicável. A linha de comando não contém um mecanismo de autenticação ou aprovação humana.

Se o arquivo não tiver metadados de sequência utilizáveis, `repair` interrompe o processamento. Use `--allow-missing-sequence` somente depois de aceitar explicitamente que cadeias não pareadas não terão lacunas reconstruídas e continuarão em revisão.

Prefira mmCIF quando houver IDs longos. A saída PDB é recusada se os identificadores excederem seus limites; o programa não os renomeia silenciosamente.

## Guardar os resultados

Mantenha lado a lado a estrutura e o arquivo automático `<estrutura>.prep.json`. A minimização procura essa proveniência por padrão. Se a estrutura mudar depois do reparo, o hash deixará de corresponder e a minimização com essa proveniência será recusada.

As saídas estruturais não preservam integralmente todos os cabeçalhos, alternativas conformacionais, ocupações, fatores B ou metadados do arquivo bruto. Guarde o original. A proveniência não substitui o depósito experimental nem a sequência completa do original.

O JSON é escrito no arquivo solicitado e em stdout. Falhas retornam código 1 e JSON em stderr; quando os caminhos são seguros, também gravam o JSON de erro. Código 0 indica conclusão computacional, não aprovação científica.

## Reexecutar os testes

```powershell
$py = Join-Path $env:LOCALAPPDATA 'skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe'
& $py -X utf8 -m unittest discover -s tests -v
& $py -X utf8 tests/validate_release.py
```

Os testes usam estruturas locais distribuídas com OpenMM/PDBFixer, além de casos sintéticos. Não baixam estruturas e não dependem de uma conta externa. Diretórios temporários são descartados ao fim. A fixture de proteína não é o receptor do usuário.

## Limites de uso

O programa não executa docking nem valida montagem biológica. Não seleciona a interface, não prediz estados específicos de protonação por análise eletrostática avançada e não certifica alças reconstruídas. A via energética aceita proteínas padrão sem águas, com Amber14 e GBn2. Retenção seletiva de ligantes, cofatores, metais ou glicanos exige outro protocolo.

As saídas com `--keep-water` preservam todas as águas da entrada em cadeias separadas, com mapeamento explícito; não as filtram por proximidade nem completam sua geometria. Essas saídas permanecem fora da via energética atual.
