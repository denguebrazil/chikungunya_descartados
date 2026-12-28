# Chikungunya no Brasil | Análise das notificações descartadas

A rotina identifica registros do Sinan que merecem conferência pela vigilância epidemiológica. A unidade de análise é a **notificação encerrada como descartada**. Os indicadores descrevem a investigação documentada. Não permitem concluir que houve erro de encerramento, estimar casos adicionais ou alterar automaticamente a classificação final.

**[Abrir o notebook](chik_pontos_atencao.ipynb)** · [Regras dos indicadores](avaliacao_dimensoes.py) · [Tratamento dos campos](analise_revisada.py) · [Testes](test_dimensoes.py)

## Como interpretar os resultados

A análise principal inclui registros com CLASSI_FIN igual a 5, de 2016 a 2025 pelo ano de notificação (NU_ANO). Preserva repetições e estratifica por UF de residência e critério de encerramento. Confira duplicidades antes de interpretar os totais. Critérios ausentes ou diferentes de 1 e 2 ficam em estratos separados. O notebook destaca os critérios laboratorial (1) e clínico-epidemiológico (2).

| Dimensão | Sinal observado | Ação sugerida |
|---|---|---|
| 1. Discordância entre exame e encerramento | A01–A04 identificam RT-PCR positiva, outro método direto positivo, IgM ou PRNT reagente | Conferir o agente, o episódio, o laudo e sua vinculação à ficha |
| 2. Compatibilidade clínica e investigação | B01–B06 combinam sintomas, resultados, oportunidade de coleta e critério de encerramento | Recuperar a investigação e verificar quais evidências sustentaram a decisão |
| 3. Qualidade da informação | Q01–Q09 detectam lacunas, códigos não previstos e inconsistências temporais | Conferir as datas e o fluxo de informação entre serviço, laboratório e vigilância |

Cada percentual corresponde a 100 vezes o número de notificações sinalizadas dividido por **todos os descartes do estrato**, inclusive os sem sinalização. Um registro pode aparecer em vários indicadores. QUALQUER_PONTO conta cada linha apenas uma vez. Em COMBINACAO_DIMENSOES, 101 representa as dimensões 1 e 3. O código 000 indica ausência de sinais detectados pelas regras disponíveis.

### Regras de leitura

- A combinação clínica exige febre e pelo menos uma manifestação articular (artralgia ou artrite). Febre ausente ou ambas as manifestações explicitamente ausentes excluem a combinação. A informação insuficiente fica indeterminada. Essa aproximação não reproduz toda a definição de caso.
- A versão 3.1.0 amplia de cinco para **oito dias** o limite da RT-PCR. A diferença entre coleta e início dos sintomas é calculada em dias corridos, com o mesmo dia igual a zero. Uma RT-PCR negativa entre 0 e 8 dias está na janela operacional. A partir de 9 dias fica fora. Datas ausentes ou invertidas impedem avaliar a oportunidade e geram Q03 ou Q04 quando aplicável. Um resultado positivo permanece sinalizado independentemente da data.
- O [Ministério da Saúde](https://www.gov.br/saude/pt-br/assuntos/saude-de-a-a-z/c/chikungunya) menciona coleta até o oitavo dia para confirmação molecular. O uso desse intervalo para revisar negativos é uma escolha analítica. Um negativo isolado não determina o descarte. O mesmo corte é aplicado retrospectivamente a toda a série.
- Para IgM, o algoritmo usa diferença mínima de 6 dias. Para PRNT negativo, aplica o mesmo limite como hipótese operacional. O perfil auxiliar de amostras pareadas exige intervalo mínimo de 15 dias. Confirme método, agente e protocolo local antes da interpretação.
- B01 exige seis campos explicitamente marcados como não realizados. B02 identifica informação incompleta sem resultado e B03 apenas inconclusivos, sempre com a combinação clínica presente. B04 sinaliza PCR negativa tardia ou IgM negativa precoce na ausência de positivos e com a combinação presente. B05 identifica encerramento laboratorial sem positivo ou negativo nos campos analisados. B06 sinaliza a combinação clínica com negativo, sem positivo e sem negativo na janela adotada para PCR, IgM ou PRNT.
- Exemplo hipotético. Uma ficha com febre, artralgia e apenas RT-PCR negativa nove dias após os sintomas aciona B04 e B06. Se houver também IgM negativa no décimo dia, B04 permanece e B06 deixa de ocorrer. O total por união continua sendo uma notificação.

## Reprodução local

Use Python 3.12 e execute a partir da raiz do repositório. A base de saúde deve permanecer em ambiente autorizado. Não a envie ao GitHub, inclusive em issues ou resultados de células.

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
jupyter lab chik_pontos_atencao.ipynb
~~~

No Windows, ative o ambiente com `.venv\Scripts\Activate.ps1`. Ajuste a variável **base** no notebook para o arquivo autorizado e execute as células em ordem. Por padrão a rotina procura CHIK_2016_2025.csv na pasta do projeto. Para executar sem interface gráfica, use o comando abaixo.

~~~bash
python avaliacao_dimensoes.py --input /caminho/CHIK_2016_2025.csv --output resultados_dimensoes_8d
~~~

### Contrato de entrada

CSV UTF-8 com separador ponto e vírgula e cabeçalho em maiúsculas. Datas em AAAA-MM-DD ou DD/MM/AAAA. O processamento é feito em blocos de 100 mil linhas. A rotina verifica a presença das colunas obrigatórias. Harmonize os diferentes anos antes de consolidar a base.

| Informação | Colunas obrigatórias |
|---|---|
| Notificação e residência | NU_ANO, CLASSI_FIN, CRITERIO, SG_UF |
| Clínica (1 sim, 2 não) | FEBRE, ARTRALGIA, ARTRITE |
| Início e encerramento | DT_SIN_PRI, DT_ENCERRA |
| Coletas | DT_PCR, DT_CHIK_S1, DT_CHIK_S2, DT_PRNT |
| Exames | RESUL_PCR_, RES_CHIKS1, RES_CHIKS2, RESUL_PRNT, RESUL_VI_N, IMUNOH_N |

Os resultados usam 1 para positivo ou reagente, 2 para negativo ou não reagente, 3 para inconclusivo e 4 para não realizado. Branco, zero e código inesperado são tratados separadamente. Confira o dicionário da exportação e a identificação do vírus pesquisado. Os campos compartilhados não identificam sozinhos o agente.

### Saídas e controle de qualidade

- **pontos_criterio.csv** e respectivas versões por ano e UF apresentam contagens, denominadores e percentuais. **dicionario_indicadores.csv** identifica os 19 indicadores.
- **matriz_clinica_investigacao.csv** cruza clínica e documentação. **sobreposicao_criterio.csv** permite conferir a união sem dupla contagem.
- A análise sem 2016 e o cenário exploratório que acrescenta o código 2 da classificação final, quando presente, ficam separados. Esse código não deve ser presumido como descarte sem verificar o dicionário histórico.
- **manifesto_dimensoes.json** registra parâmetros, totais, versão e hashes. Use uma pasta de saída distinta por execução. A exportação por linha permanece desativada por padrão. Revise o risco de identificação em células pequenas antes de divulgar agregados.
- Em epidemias, registre a data de extração e compare períodos com tempo semelhante para investigação. O algoritmo trabalha com encerramentos e não corrige atrasos das semanas recentes.

## Como citar

ARAÚJO, Pedro Arthur da Silva. **Chikungunya no Brasil: pontos de atenção nas notificações descartadas**. Versão 3.1.0. GitHub, 2026. Disponível em https://github.com/denguebrazil/chikungunya_descartados. Registre a data de acesso e o commit utilizado para reproduzir a análise.
