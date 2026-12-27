---
name: receptor-docking-mfcc-prep
description: Inspecionar, reparar, auditar e minimizar estruturas locais PDB ou mmCIF de receptores proteicos para preparação de docking, com escolha explícita de cadeias, execução sem rede, auditoria de contatos e comparação com coordenadas originais. Usar para preparo estrutural; não para executar docking, predizer estruturas ou certificar alças modeladas.
argument-hint: "[caminho do arquivo PDB ou mmCIF]"
---

# receptor-docking-mfcc-prep

Conduza `inspect → repair → minimize` com `scripts/prepare_pdb.py`. Use somente arquivos locais. O resultado é uma triagem estrutural documentada, não uma certificação de montagem biológica ou adequação ao docking.

## Execução

No Claude Code, use `${CLAUDE_SKILL_DIR}` como raiz dos scripts e das referências. A versão está em `VERSION`. Resolva o arquivo informado em relação ao diretório de trabalho do usuário. Trate o argumento como caminho de dados e passe o caminho completo entre aspas; caminhos podem conter espaços, acentos, `#` e `[ ]`.

Interpretador, na ordem: a chave `python` de `~/.claude/skill-config/receptor-docking-mfcc-prep.json` ou, na falta dela, de `${CLAUDE_SKILL_DIR}/config.local.json` (ambiente criado com `instalar.py --venv`); `%LOCALAPPDATA%\skill-envs\receptor-docking-mfcc-prep\Scripts\python.exe`; na falta deles, `.venv\Scripts\python.exe` dentro da pasta da skill (instalações antigas). Execute sempre com `-X utf8`. Se nenhum existir, não simule resultados: indique `py -3.11 "${CLAUDE_SKILL_DIR}\scripts\instalar.py"`.

## Pasta de trabalho e demandas

Cada caso é uma demanda numerada (`AAAA-NNN - Descrição`) com as subpastas `01-entrada` a `05-validacao` e um `LEIAME.md`. Siga [as convenções de demandas](references/DEMANDAS.md). Escolha a pasta nesta ordem: (1) a indicada pelo usuário; (2) a demanda aberta na sessão; (3) a pasta `demandas` de `~/.claude/skill-config/receptor-docking-mfcc-prep.json` ou, na falta dela, de `${CLAUDE_SKILL_DIR}/config.local.json` (`demanda.py info` mostra a pasta em uso). Pergunte onde gravar somente se nenhuma das três existir. Crie demandas com `"<python>" -X utf8 "${CLAUDE_SKILL_DIR}/scripts/demanda.py" nova --descricao "..."`. Nunca grave entradas ou resultados dentro da pasta da skill. Registre no `LEIAME.md` da demanda a versão (`VERSION`) e o commit (`git -C "${CLAUDE_SKILL_DIR}" rev-parse --short HEAD`).

Antes de recomendar um reparo, leia `short_sulfur_pairs`. Relate os pares S–S abaixo de 1,8 Å, mesmo que o arquivo não declare uma ligação. A saída com divergência de conectividade deve ser apresentada para revisão. Não use a energia omitida como zero. Na auditoria, verifique se uma ligação cis já estava anotada e se a ocupação ou a identidade dos átomos exige revisão.

## Auditoria estrutural 2.1

Para revisar uma preparação existente, execute somente `audit` com o original, a estrutura preparada e o pH informado. Para um caso novo, o reparo e a minimização já incluem as verificações adicionais. Consulte [os critérios e limites](references/QUALITY.md).

Leia `structural_qc` antes de recomendar minimização. Compare as pontes dissulfeto com o original e examine distâncias atípicas. Mudança de conectividade ou uma distância S–S fora da faixa interrompe a via de minimização. Verifique os identificadores, a ligação declarada e o modelo experimental antes de refazer a preparação. Nunca crie ou remova a ligação apenas para eliminar um alerta.

Apresente separadamente estados de protonação em conflito com o PROPKA, grupos próximos ao pH, contatos curtos, sobreposições por raios e sinais de geometria incomum. Identifique qualquer método indisponível. O PROPKA orienta a revisão, sem substituir os hidrogênios automaticamente. Compare também o RMSD por cadeia com o mesmo alinhamento global para detectar deslocamentos relativos.

## Antes de executar

1. Localize Python 3 com as versões de `requirements.txt`, incluindo PROPKA, SciPy e MDAnalysis. Verifique a versão real: no Windows, o comando `python` pode apontar para o Python 2 do MGLTools. Não use esse interpretador.
2. Se faltarem dependências, indique a instalação do arquivo `requirements.txt` no ambiente selecionado. A instalação é uma etapa de provisionamento, separada da execução offline. Não simule resultados. Veja [instalação](README.md) e [manual técnico](references/MANUAL.md).
3. Use `${CLAUDE_SKILL_DIR}` só para scripts e referências; os arquivos do usuário continuam relativos à pasta de trabalho dele. Coloque as saídas nas subpastas da demanda e use nomes novos em cada tentativa. Não sobrescreva entrada, proveniência ou resultados anteriores.
4. Leia [protocolo](references/PROTOCOL.md) para decisões biológicas e autorizações; [interface](references/CLI.md) para opções; [resultados](references/RESULTS.md) para interpretar JSON.

## Inspeção e plano

Execute `inspect` e leia o JSON. Apresente cadeias e índices, contagem de resíduos, grupos de sequência idêntica, heterógenos, cobertura de sequência por cadeia e lacunas detectáveis.

Não interprete `sequence_groups` como simetria ou redundância biológica. `suggested_nonredundant_chains` é deliberadamente `null`. Use a montagem e a hipótese de docking para recomendar cadeias. Se essa informação faltar, proponha um plano conservador com a incerteza explícita; não deduza a montagem apenas da sequência.

Em decisões necessárias, apresente uma recomendação justificada pelos dados e uma alternativa útil, se existir. Peça uma escolha objetiva somente quando a autorização ou informação não tiver sido fornecida. Preserve autorizações já dadas na conversa.

Antes de `repair`, obtenha ou reconheça a autorização para cadeias, remoções de componentes, pH e eventual reconstrução de lacunas. O comando remove componentes não proteicos; não há retenção seletiva de cofatores nesta versão. Se essa retenção for necessária, interrompa este caminho e indique a limitação.

Metadados ausentes, ambíguos ou incompatíveis exigem decisão explícita: solicitar o arquivo bruto local ou prosseguir com `--allow-missing-sequence`. Essa opção não inventa lacunas para as cadeias sem correspondência; o resultado permanece em revisão.

## Reparo

Execute apenas as opções autorizadas. Terminais de sequência ausentes não são reconstruídos por padrão. `--include-termini`, `--keep-water` e `--no-hydrogens` alteram o protocolo e precisam constar do plano. O reparo inclui otimizações internas do PDBFixer; não o descreva como operação sem relaxamento energético.

Audite o JSON: cadeias finais, substituições, remoções, lacunas reconstruídas, metadados, energia e contatos. Entregue juntos a estrutura e `<estrutura>.prep.json`; esse arquivo conserva a referência experimental e liga a proveniência à estrutura por hash.

`recommend_minimization=false` não significa aprovação. Consulte separadamente `eligible_for_minimization`, `quality_status` e `review_reasons`. Uma falha energética, presença de águas ou ausência de hidrogênios não pode virar aprovação automática.

## Minimização

Obtenha ou reconheça autorização para o modo e o orçamento da minimização. Recomende inicialmente `--restrain-backbone --restraint-k 1000 --max-steps 500` quando apropriado. Com proveniência, a restrição cobre o backbone originalmente observado; os resíduos reconstruídos não são automaticamente presos por esse conjunto. Não libere todo o receptor apenas porque uma alça tem mais de seis resíduos.

O modo livre é uma alternativa deliberada. Não minimize saídas com águas nesta via Amber14/GBn2. Confira os resultados no arquivo gravado e relido: energia física sem o termo de restrição, contatos, força residual, RMSD local, RMSD experimental, deslocamento máximo e métricas por cadeia.

`quality_gate_passed=true` significa apenas que os critérios locais implementados passaram. Use a expressão “triagem local atendida”. Não escreva “receptor validado para docking” nem “enovelamento experimental preservado” como conclusão automática.

## Encerramento e reavaliação

- Apresente uma tabela antes/depois e explique os motivos de revisão, se houver.
- Desvio excessivo em modo livre: proponha retornar à saída reparada e usar restrição; não continue de uma estrutura já desviada sem justificativa.
- Choques residuais ou força acima da tolerância: identifique pares/regiões antes de propor mais iterações ou modificar a restrição.
- Desvio alto mesmo sob restrição, alças reconstruídas ou montagem incerta: mantenha revisão; mais passos não substituem avaliação estrutural.
- Antes de cada nova rodada, confirme que ela está coberta pela autorização vigente. Após duas tentativas corretivas sem melhora material, interrompa a repetição e apresente diagnóstico e opções.
- Entregue estrutura, proveniência, JSON e relatório; use o modelo de [Materiais e Métodos](references/METHODS.md) preenchido somente com valores realmente obtidos.

Para validar mudanças de código, siga [AUDIT_CHECKLIST.md](AUDIT_CHECKLIST.md). A evidência de testes desta versão está em [VALIDATION.md](VALIDATION.md).
