# Controle estrutural da versão 2.1

A auditoria compara um arquivo preparado com o depósito local. Ela também integra os comandos de reparo e minimização. Os limites abaixo são critérios operacionais de triagem. O relatório mantém o estado de revisão se uma biblioteca ou referência necessária estiver indisponível. Uma verificação incompleta não conta como aprovação.

## Reparo e conectividade

O relatório guarda o conjunto de pares SG–SG identificados na leitura original, restrito às cadeias selecionadas. Compara esse conjunto com a saída relida e sinaliza perdas, adições e comprimentos fora do intervalo de triagem de 1,8 a 2,3 Å. O programa suspende a recomendação de minimizar diante dessas discrepâncias e repete a checagem antes de criar a simulação. Nos arquivos anteriores sem mapa de dissulfetos, o comprimento ainda é examinado, mas a mudança só pode ser estabelecida comparando com o original via `audit`. Ausência de anotação não prova ausência química de uma ligação. Use a evidência experimental antes de alterar conectividade.

A referência conserva todos os átomos pesados padrão das cadeias escolhidas para que perdas permaneçam visíveis. A versão 2.0 usava previamente a interseção dos átomos encontrados. Resíduos modificados e identificadores ambíguos continuam exigindo revisão específica.

Na versão 2.1.1, a inspeção checa a distância entre enxofres de cisteínas antes de consultar se há ligação. Pares abaixo de 1,8 Å exigem revisão. A energia inicial é omitida se a conectividade for suspeita. A comparação usa os pares reconhecidos pelo leitor de estrutura e pode incluir inferências no formato PDB. O comando audit com o mmCIF bruto é preferível.

O Gemmi transfere ocupação e fator B de átomos com identificadores inequívocos. Para os átomos sem correspondência, usam-se ocupação 1 e fator B 0 como convenção de modelo, sem atribuir observação experimental. A contagem fica registrada. A presença de conformações alternativas exige revisão. Guarde o original, pois a saída não restaura integralmente seu cabeçalho, ocupações alternativas ou demais metadados.

## Protonação

O reparo adiciona hidrogênios com PDBFixer. O [PROPKA](https://propka.readthedocs.io/en/latest/) estima pKa em uma representação PDB temporária em memória. O programa verifica a correspondência de identificadores e compara os estados observados de Asp, Glu, His, Cys, Lys e Tyr com o estado majoritário sugerido pelo pKa e pelo pH. Para histidinas, HD1 e HE2 distinguem HID, HIE e HIP. O pKa isolado não seleciona o tautômero neutro. Outros grupos, inclusive terminais, podem contribuir para a lista de pKa sem comparação explícita de estado.

Valores a até uma unidade do pH, discordâncias e histidinas de estado desconhecido levam à revisão. Heterógenos removidos e alterações de conectividade podem alterar o ambiente usado na estimativa. Nenhuma previsão reprotona a estrutura por conta própria. IDs incompatíveis com PDB ou códigos de inserção impedem a estimativa quando o mapeamento não for seguro.

## Minimização

A configuração Amber14/GBn2 foi mantida. O critério local na saída relida compara a tolerância com o RMS sobre as 3N componentes cartesianas de força, conforme a definição do [OpenMM](https://docs.openmm.org/latest/api-python/generated/openmm.openmm.LocalEnergyMinimizer.html). O RMS vetorial anterior também é informado. A convenção é diferente por um fator de √3. A checagem na saída relida é uma verificação adicional e não recupera o motivo interno da parada. Mantenha os dados de cada execução com sua versão.

## Desvio estrutural

Kabsch usa rotações próprias. O relatório compara o resultado com o arquivo da rodada e com a referência original quando disponível. Além de ajustes independentes por cadeia, o novo cálculo por cadeia usa uma única superposição global de Cα. Assim, uma cadeia que se deslocou como corpo rígido pode apresentar um RMSD baixo em seu ajuste isolado e elevado no sistema de referência global.

## Contatos

A contagem anterior por 1,8 e 2,2 Å permanece disponível. A segunda triagem usa vizinhos espaciais e calcula r₁ + r₂ − distância para átomos pesados. Raios elementares em Å são C 1,70, N 1,55, O 1,52, S e P 1,80 e Se 1,90. Pares a até três ligações no grafo são excluídos dessa segunda triagem. A sobreposição mínima para revisão é 0,4 Å. O JSON registra o total e os quinze maiores valores. Elementos sem raio são contados como não avaliados.

A triagem pode sinalizar contatos polares legítimos. Ela não modela explicitamente ligações de hidrogênio, tipos químicos refinados ou hidrogênios no cálculo de sobreposição. O número obtido não é o clashscore do MolProbity. As duas contagens se sobrepõem e não devem ser somadas.

## Estereoquímica

São avaliadas a orientação do Cα por determinante de N, C e Cβ em relação ao Cα, a continuidade peptídica, comprimentos N–Cα, Cα–C e C–O e os diedros ω, φ, ψ, χ1 e χ2 quando definidos. Limites amplos de triagem em Å são N–Cα 1,30–1,60, Cα–C 1,36–1,69, C–O 1,10–1,36 e C–N peptídico 1,15–1,55. Valores de |ω| abaixo de 150° são listados para revisão. Uma ligação cis, especialmente antes de prolina, pode ser real.

Os gráficos de referência [Ramachandran e Janin do MDAnalysis](https://docs.mdanalysis.org/stable/documentation_pages/analysis/dihedrals.html) fornecem distribuições agregadas. O programa usa a célula periódica mais próxima em uma grade de 4° para φ/ψ e 6° para χ1/χ2. Uma contagem inferior a 1 sinaliza região esparsa. Essa aproximação não reproduz os contornos interpolados nem separa todas as classes de resíduos. Confirme especialmente glicinas e prolinas. Janin cobre apenas cadeias laterais com os dois diedros implementados. A análise não substitui uma biblioteca de rotâmeros por resíduo, uma avaliação de todos os ângulos de ligação ou validação independente pelo MolProbity.

## Interpretação

Sinais de conectividade têm prioridade, pois afetam a topologia e as energias. Verifique depois a protonação e a geometria local. O campo `quality_status` resume as condições de revisão do comando executado. `audit` não realiza reparo nem minimização. A geometria da interface, a montagem pretendida e a precisão do docking continuam fora desta avaliação.
