# Histórico de versões

O arquivo `VERSION` é a fonte da versão vigente. A tag Git `vX.Y.Z` e o ZIP de distribuição usam o mesmo número.

## 2.2.2 — 2026-12-27

- `demanda.py`: a pasta de demandas passa a ser lida de `~/.claude/skill-config/receptor-docking-mfcc-prep.json`, fora da pasta da skill, para funcionar também na skill instalada como plugin da conta do Claude. `config.local.json` continua aceito quando esse arquivo não existe ou não tem a chave `demandas`. Os dois arquivos podem ter a marca BOM do Windows.
- `demanda.py info` informa a origem `skill-config`, `config.local.json` ou `argumento`.
- Três testes novos da configuração externa; os testes de configuração usam uma pasta de usuário isolada.
- README reescrito em linguagem simples, para quem não é da área. Os detalhes técnicos passaram para `references/MANUAL.md`.
- Licença MIT (`LICENSE`), incluída também no pacote de `build_package.py`.
- Sem mudança no preparo das estruturas.

## 2.2.1 — 2026-12-14

Correções apontadas por auditoria independente (Codex), sem mudança nos algoritmos:

- `demanda.py`: trava contra números repetidos em criações simultâneas; a pasta só aparece depois de criada por inteiro; validação de `config.local.json`; erros de argumentos e de arquivo sempre em JSON com código 2; `--ano 0` passa a ser recusado.
- `instalar.py`: modo `--wheels` ignora índices e configurações remotas do pip; mensagens indicam a etapa que falhou e como recuperar um ambiente incompleto.
- `build_package.py`: removida a opção `--wheels`, que dependia de arquivos inexistentes.
- Documentação: base dos caminhos, ambiente personalizado (chave `python` de `config.local.json`), comandos de demanda que funcionam de qualquer pasta e exemplo manual com as subpastas da demanda.

## 2.2.0 — 2026-12-14

- Nome da skill padronizado como `receptor-docking-mfcc-prep`, igual ao da pasta. O formato anterior, com barra e maiúsculas, não é um nome válido de skill.
- Ambiente Python movido para fora da pasta da skill: `%LOCALAPPDATA%\skill-envs\receptor-docking-mfcc-prep`. O instalador aceita `--venv` e `--wheels` (instalação sem rede).
- Demandas numeradas (`AAAA-NNN - Descrição`) com `scripts/demanda.py`, `references/DEMANDAS.md` e `config.example.json`. O caminho local fica em `config.local.json`, fora do Git.
- Arquivos `VERSION` e `CHANGELOG.md`, com teste de coerência entre versão, nome e programa.
- `.gitignore` ampliado para configuração local, pacotes, dados de demandas e temporários.
- Sem mudança nos algoritmos de `inspect`, `repair`, `audit` e `minimize`.

## 2.1.1 — 2026-12-14

- Distribuição para Claude Code pelo GitHub, com instalador e validação por clone.
- 42 testes; ver o histórico Git da tag `v2.1.1`.

## 2.1.0 e anteriores

- Publicadas como `pdb-docking-prep`. Pacotes guardados localmente, fora do repositório.
