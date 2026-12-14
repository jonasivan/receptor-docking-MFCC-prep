# Histórico de versões

O arquivo `VERSION` é a fonte da versão vigente. A tag Git `vX.Y.Z` e o ZIP de distribuição usam o mesmo número.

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
