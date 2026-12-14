# Protocolo de preparação e decisão

## Definir o objeto do docking

Antes da limpeza, identifique quais cadeias compõem o receptor pretendido, se o docking exige o oligômero completo e se há componentes não proteicos com papel estrutural ou funcional. Cadeias com a mesma sequência podem representar subunidades biologicamente necessárias. Cadeias curtas também podem ser cofatores proteicos relevantes.

O programa agrupa apenas sequências observadas completas e idênticas, após normalização de substituições conhecidas. Não expande operadores de montagem, não escolhe uma montagem biológica e não estabelece equivalência espacial entre cadeias. Quando o arquivo bruto contiver essa informação, o agente deve usá-la explicitamente; se não contiver, a decisão permanece dependente do contexto do experimento.

Em uma montagem com várias cópias de um complexo, documente a unidade selecionada e a justificativa antes de remover cadeias.

## Inspeção

1. Verifique arquivo, formato e presença de um único modelo.
2. Leia a classificação de cada cadeia, incluindo cadeias mistas e peptídeos curtos.
3. Confira os heterógenos e as substituições propostas.
4. Consulte `sequence_coverage` para cada cadeia proteica; um booleano global não basta.
5. Diferencie lacunas internas de terminais ausentes e informe o comprimento de cada trecho.

Uma correspondência de sequência deve ser inequívoca. Repetições que admitem mais de um alinhamento não são resolvidas arbitrariamente. Numeração não suportada ou discrepância entre sequência e coordenadas exige revisão. O pareamento é conservador por ID, nomes e numeração; não substitui um alinhador geral nem interpreta todas as convenções de depósitos mmCIF.

## Plano de reparo

O plano registra: arquivo, cadeias, pH, componentes removidos, substituições, lacunas a reconstruir, terminais omitidos ou incluídos e tratamento de águas. O pH 7,4 é o padrão inicial do programa, não uma determinação da condição experimental.

Uma decisão objetiva pode seguir este formato:

> Recomendo manter [cadeias] para representar [montagem/hipótese], usar pH [valor] e remover [componentes], porque [evidência]. A alternativa [opção] faz sentido se [condição]. O plano inclui [lacunas] e as otimizações internas do reparo. Posso executar esse plano?

Se o usuário já autorizou esses parâmetros na conversa, execute sem repetir a pergunta. A autorização para implementar ou testar a ferramenta cobre os testes controlados; não deve ser tratada como uma decisão biológica sobre qualquer receptor futuro.

## Reparo e registro

O reparo valida toda a seleção solicitada, separa águas quando solicitado, remove componentes fora do escopo, verifica a sequência, substitui resíduos reconhecidos, completa átomos/resíduos e adiciona hidrogênios da proteína. A semente configurada é passada a `addMissingAtoms`; não é uma promessa de resultados bit a bit entre plataformas ou de controle de toda aleatoriedade interna das bibliotecas.

Não use `--include-termini` para completar átomos terminais: essa opção controla resíduos inteiros ausentes nas extremidades da sequência. Átomos terminais, como OXT, pertencem à etapa de completar átomos.

`--no-hydrogens` impede adicionar hidrogênios; não remove os que já existem. O protocolo, conservadoramente, omite a energia e não recomenda minimização nessa modalidade. `--keep-water` gera saída para inspeção ou processamento posterior, sem elegibilidade energética na configuração atual.

A escritura e releitura devem preservar o conjunto de átomos e ligações e a sequência de IDs das cadeias. Qualquer diferença impede publicar uma saída aparentemente correta. Alterações deliberadas em IDs de águas ficam no mapeamento do JSON.

## Revisão antes da minimização

Leia [QUALITY.md](QUALITY.md) e compare as ligações antes e depois do reparo. Uma nova ligação pode retirar um contato da contagem de pares não ligados, mesmo que as coordenadas sejam idênticas. Resolva discrepâncias de conectividade antes de interpretar uma redução de choques. Examine os alertas de protonação e estereoquímica no contexto do caso.

## Minimização e interpretação

Com proveniência, a restrição harmônica é aplicada aos átomos N, CA, C e O originalmente observados e retidos. O ponto de referência da restrição é a posição na entrada desta rodada, normalmente a saída reparada. A comparação experimental utiliza separadamente as coordenadas guardadas do original.

Sem proveniência, o modo restrito usa todo o backbone e o resultado permanece em revisão por falta de referência experimental. A minimização livre não usa restrição externa. Aumentar o orçamento de iterações é uma tentativa de convergir um problema local; não garante uma conformação biologicamente correta.

O relatório compara energias físicas antes/depois sem o termo harmônico, mas avalia a força residual da função objetivo com a restrição ativa quando existente. Na minimização restrita, a energia física isolada não precisa diminuir em toda situação: o algoritmo minimiza a função objetivo total.

## Critérios de decisão

| Situação | Conduta |
| --- | --- |
| Falha de execução ou parâmetros inválidos | Corrigir a causa; nenhuma aprovação |
| Energia indisponível, sequência incerta ou referência ausente | Manter `review_required` |
| Resíduos reconstruídos ou terminais de sequência omitidos | Revisão explícita do modelo e do domínio representado |
| Choques severos ou contatos moderados remanescentes | Examinar pares e conectividade |
| Força acima da tolerância na saída gravada | Convergência local não demonstrada nesse orçamento/formato |
| RMSD ou deslocamento máximo acima do limite local | Examinar região; em modo livre, considerar retornar ao reparado e restringir |
| Todos os critérios locais satisfeitos | Relatar `local_checks_passed`; avaliar separadamente montagem, interface e finalidade |

Após duas tentativas corretivas sem melhora material, parar e apresentar o diagnóstico é o padrão do agente. O programa não cria um contador global de tentativas: esse controle pertence ao acompanhamento do caso.
