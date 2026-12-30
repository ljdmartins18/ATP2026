# Relatório do Projeto
## Algoritmos e Técnicas de programação
## Licenciatura em Engenharia Biomédica
### Autores: Lara Martins A115435, Leonor Marques A114613, Leonor Castro A114498
### Docentes: José Carlos Ramalho, Luís Filipe Cunha

#### Índice
1. [Introdução](#1-introdução)
2. [Análise e requisitos](#2-análise-e-requisitos)
   - 2.1. [Requisitos funcionais](#21-requisitos-funcionais)
   - 2.2. [Requisitos técnicos](#22-requisitos-técnicos)
3. [Conceção do algoritmo](#3-conceção-do-algoritmo)
   - 3.1. [Estruturas de dados](#31-estruturas-de-dados)
   - 3.2. [Algoritmos](#32-algoritmos)
4. [Instalação e utilização](#4-instalação-e-utilização)
5. [Resultados e análise crítica](#5-resultados-e-análise-crítica)
6. [Problemas de concretização](#6-problemas-de-concretização)
7. [Conclusão](#7-conclusão)

---

## 1. Introdução

Este projeto consiste num programa em Python que simula o funcionamento de um laboratório de análises clínicas: as amostras (sangue, urina...) chegam ao acaso, esperam numa fila se todos os analisadores estiverem ocupados e são analisadas em tempos aleatórios. No fim, o programa calcula métricas de qualidade (tempos de espera, fila, ocupação das máquinas) e mostra-as em gráficos e numa interface gráfica.

A simulação é de eventos discretos: em vez de avançar minuto a minuto, o relógio salta de evento em evento (a chegada de uma amostra ou o fim de uma análise), porque entre dois eventos nada muda.

Este relatório está organizado da seguinte forma:
- análise dos requisitos do enunciado;
- conceção dos algoritmos e das estruturas de dados;
- instalação e utilização;
- resultados e análise crítica de vários cenários do laboratório;
- problemas encontrados e conclusão.

---

## 2. Análise e requisitos

### 2.1. Requisitos funcionais

- **Chegadas:** as amostras chegam segundo um processo de Poisson de taxa λ (amostras por hora).
- **Fila e máquinas:** cada amostra é atribuída a uma máquina livre; se não houver, espera numa fila.
- **Tempo de análise:** exponencial, uniforme ou normal (esta truncada a um mínimo de 1 minuto).
- **Métricas:** amostras recebidas e concluídas; espera média, máxima e percentagem sem espera; tempo de resposta; fila média (ponderada no tempo) e máxima; ocupação de cada máquina e média global.
- **Parâmetros configuráveis:** `lambda_rate`, `num_maquinas`, `service_distribution`, `mean_service_time`, `service_std_dev`, `simulation_time` e `drain_queue`, que podem ser guardados e carregados em ficheiros JSON.
- **Gráficos:** evolução da fila, ocupação das máquinas, histograma das esperas e estudo de gargalos (taxa de chegada de 10 a 60 amostras/hora).
- **Interface gráfica:** formulário de parâmetros, botões (simular, limpar, carregar e gravar perfis), painel de indicadores (KPIs) e gráficos na própria janela.
- **Extras implementados:**
  1. **Triagem com prioridades:** as amostras urgentes passam à frente na fila.
  2. **Tempo máximo de espera:** uma amostra que espera demasiado degrada-se e é rejeitada.
  3. **Persistência:** exportação das amostras em CSV e do relatório final em JSON, além dos perfis de configuração.

### 2.2. Requisitos técnicos

- Python 3.10 ou superior, com as bibliotecas `matplotlib` e `FreeSimpleGUI`.
- Todas as grandezas de tempo em **minutos** (a taxa de chegada, dada por hora, é dividida por 60).
- Código dividido em módulos, com funções pequenas, dicionários para guardar os dados, docstrings e anotações de tipo.

---

## 3. Conceção do algoritmo

### 3.1. Estruturas de dados

| Estrutura | Tipo | O que guarda |
|---|---|---|
| `config` | dicionário | Os parâmetros da simulação (`lambda_rate`, `num_maquinas`...) |
| `estado` | dicionário | Tudo o que muda durante a simulação: lista de eventos, máquinas, amostras, filas, contadores |
| `lista_eventos` | lista de tuplos | Cada evento é `(tempo, tipo, id_amostra, id_maquina)`; está sempre ordenada por tempo |
| Amostra | dicionário | `id`, `chegada`, `inicio`, `fim`, `urgente`, `rejeitada` |
| Máquina | dicionário | `id`, `ocupada`, `amostra_atual`, `inicio_ocupacao`, `tempo_total_trabalho`, `total_processadas` |
| Filas | duas listas | `fila_urgentes` e `fila_rotina`, com os ids das amostras à espera (FIFO) |
| `res` | dicionário | O resultado: todas as métricas e os dados dos gráficos |

O programa parte do código inicial do enunciado (lista de eventos, fila de espera e máquinas em dicionários).

### 3.2. Algoritmos

#### 3.2.1. Geração das chegadas

Num processo de Poisson de taxa λ, o tempo entre chegadas é exponencial: **Δt = −ln(1 − U) / λ**, com U um número aleatório entre 0 e 1. Como λ vem em amostras/hora e o programa trabalha em minutos, divide-se λ por 60 (`gera_intervalo_chegada`).

#### 3.2.2. Tempo de análise

`gera_tempo_servico` sorteia a duração segundo a distribuição escolhida (`expovariate`, `uniform` ou `gauss`) e devolve sempre pelo menos 1 minuto.

#### 3.2.3. Ciclo principal (`simula_laboratorio`)

```text
agendar a 1.ª chegada
enquanto houver eventos (e não for para parar):
    ordenar a lista de eventos por tempo e retirar o primeiro
    acumular a área da fila (tamanho da fila x tempo decorrido)
    se for CHEGADA:  agendar a próxima chegada; atribuir a amostra a uma máquina livre ou pô-la na fila
    se for SAIDA:    libertar a máquina; se houver fila, a próxima amostra entra logo
    registar o tamanho da fila
calcular as métricas
```

```mermaid
flowchart TD
    A[Agenda a 1.ª chegada] --> B{Há eventos?}
    B -- não --> Z[Calcula as métricas]
    B -- sim --> C[Ordena e retira o evento mais cedo]
    C --> D[Acumula a área da fila]
    D --> E{Tipo de evento}
    E -- CHEGADA --> F[Agenda a próxima chegada]
    F --> G{Máquina livre?}
    G -- sim --> H[Ocupa a máquina e agenda a SAIDA]
    G -- não --> I[Entra na fila]
    E -- SAIDA --> J[Liberta a máquina e conclui a amostra]
    J --> K{Há fila?}
    K -- sim --> L[A primeira amostra entra na máquina]
    K -- não --> M[A máquina fica livre]
    H --> N[Regista o tamanho da fila]
    I --> N
    L --> N
    M --> N
    N --> B
```

O ciclo usa uma variável de controlo (`continua`) em vez de `break`, e as ações de cada evento estão em funções próprias (`trata_chegada`, `trata_saida`, `processa_evento`).

#### 3.2.4. Métricas (`calcula_resultados`)

| Métrica | Como se calcula |
|---|---|
| Espera de uma amostra | início da análise − chegada |
| Tempo de resposta (W) | fim da análise − chegada |
| Fila média (Lq) | área da fila a dividir pelo tempo observado |
| Ocupação de uma máquina | 100 × tempo de trabalho ÷ tempo observado |

A fila média é **ponderada pelo tempo**: antes de cada evento soma-se `tamanho da fila × tempo desde o evento anterior`. Uma fila de 10 amostras durante 1 minuto pesa menos do que uma fila de 1 amostra durante 100 minutos.

#### 3.2.5. O parâmetro `drain_queue`

Com `drain_queue = True`, depois do fecho (480 min) deixam de entrar amostras mas a fila é esvaziada, e o tempo observado vai até à última saída. Com `False`, a simulação pára às 480 minutos e a fila e o trabalho em curso contam-se até esse instante.

#### 3.2.6. Extras

- **Prioridades:** cada amostra é urgente com probabilidade `pct_urgentes` %. Há duas filas; ao libertar-se uma máquina, atende-se primeiro a das urgentes (`retira_proxima_da_fila`). Uma análise já iniciada nunca é interrompida.
- **Tempo máximo de espera:** quando uma máquina fica livre, as amostras da fila que já esperaram mais do que `tempo_max_espera` são rejeitadas (e contadas à parte) e passa-se à seguinte.
- **Ficheiros:** `exporta_csv` grava uma linha por amostra; `exporta_relatorio` grava as métricas em JSON; `grava_perfil` e `carrega_perfil` guardam e leem os parâmetros.

#### 3.2.7. Gráficos e interface

Os gráficos (`graficos.py`) usam `matplotlib` com cores vivas: a ocupação de cada máquina é verde (menos de 70%), amarela (70 a 90%) ou vermelha (mais de 90%). A interface (`interface.py`) lê o formulário (`le_formulario`, que valida os valores), chama o motor e mostra os resultados. Fica à espera de cliques num ciclo `janela.read()`, e cada botão chama uma função própria. As cores dos botões têm significado: **verde** para confirmar e gravar, **amarelo** para limpar e carregar, **vermelho** para sair, **roxo** para o estudo de gargalos e **azul-claro** para exportar.


## 4. Instalação e utilização

Requer Python 3.10 ou superior.

```bash
pip install -r requirements.txt
python main.py
```

| Ficheiro | Função |
|---|---|
| `main.py` | Abre a interface |
| `motor_simulacao.py` | O motor de simulação e as métricas |
| `graficos.py` | Os gráficos e o estudo de gargalos |
| `interface.py` | A janela (FreeSimpleGUI) |
| `ficheiros.py` | Perfis JSON, CSV das amostras e relatório JSON |

**Como usar a janela:** preencher os parâmetros à esquerda e carregar em **Simular** (verde). O separador *Dashboard* mostra os indicadores e os restantes separadores mostram os gráficos. **Limpar** (amarelo) repõe os valores iniciais, **Carregar** e **Gravar perfil** guardam os parâmetros em JSON, **Exportar** grava os resultados, **Estudo gargalos** (roxo) calcula o último gráfico e **Sair** (vermelho) fecha o programa.

---

## 5. Resultados e análise crítica

Cada cenário foi repetido **30 vezes** com sementes diferentes (5000 a 5029), com 480 min e `drain_queue = True`. Os valores são médias das 30 repetições. Cenário-base: λ = 20/h, 4 máquinas, serviço normal (8 ± 2 min). Os resultados foram obtidos correndo o motor de simulação diretamente.

**ρ = λ × tempo médio ÷ nº de máquinas** mede a carga do laboratório: com ρ ≥ 1 as máquinas não conseguem escoar a procura e a fila só cresce.

### 5.1. Cenário base

![Evolução da fila](imagens/fila_tempo.png)

Com ρ = 0,67, o laboratório funciona com folga: espera média de **1,3 min**, **64%** das amostras sem esperar, ocupação média de 66% e fila média de 0,44. O tempo de resposta (9,3 min) é quase só o tempo de análise. Há fila em **picos curtos** porque as chegadas aleatórias formam rajadas.

| Ocupação por máquina | Histograma das esperas |
|---|---|
| ![Ocupação](imagens/ocupacao.png) | ![Esperas](imagens/histograma_esperas.png) |

A primeira máquina trabalha mais do que a última porque o programa escolhe sempre a primeira que estiver livre. O histograma é muito assimétrico: muitas esperas nulas e poucas longas.


### 5.2. Pico de procura (4 máquinas)

| λ (amostras/h) | ρ | Espera média (min) | Espera máxima (min) | Sem esperar | Fila média | Fim (min) |
|---|---|---|---|---|---|---|
| 20 | 0,67 | 1,3 | 9,6 | 63,9% | 0,44 | 487 |
| 30 | 1,00 | 15,7 | 37,7 | 12,8% | 7,4 | 512 |
| 40 | 1,33 | 82,4 | 167,4 | 2,2% | 40,7 | 652 |

Um aumento de 50% da procura (20 para 30) multiplica a espera por mais de 10. A relação **não é linear**: perto de ρ = 1, um pequeno aumento de carga provoca um grande aumento da espera.

### 5.3. Estudo de gargalos

![Estudo de gargalos](imagens/gargalos.png)

Taxa de chegada de 10 a 60/h, 4 máquinas, 10 repetições por ponto:

| λ | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Espera média (min) | 0,1 | 0,4 | 1,5 | 3,9 | 14,1 | 43,4 | 83,0 | 125,6 | 158,3 | 193,7 | 230,1 |

A capacidade teórica é 4 × 60 / 8 = **30 amostras/hora**. Abaixo disso a espera é pequena; perto dos 30/h está o **ponto de rutura**, e acima a fila acumula-se durante todo o dia e a espera dispara.

### 5.4. Reforço de máquinas para um pico (λ = 40/h)

| Máquinas | ρ | Espera média (min) | Espera máxima (min) | Fim (min) |
|---|---|---|---|---|
| 4 | 1,33 | 82,4 | 167,4 | 652 |
| 5 | 1,07 | 26,7 | 54,3 | 533 |
| 6 | 0,89 | 5,0 | 17,7 | 492 |
| 7 | 0,76 | 1,2 | 8,7 | 489 |

Para λ = 40/h são precisas **mais de 5,3 máquinas** para o sistema ser estável. Com 6 a espera cai de 82 para 5 min, e a 7.ª só poupa cerca de 4 min. Convém dimensionar com ρ entre 0,75 e 0,9.

### 5.5.. Substituir 3 analisadores convencionais por 2 de alta velocidade

**Hipótese:** o enunciado não diz quão rápidas são as máquinas de alta velocidade. Assumiu-se que demoram **4 minutos** (o dobro da velocidade), por isso a conclusão depende desta hipótese. Cada configuração é simulada com `num_maquinas` e `mean_service_time` diferentes (as máquinas são idênticas em cada caso).

| λ | Configuração | Espera média (min) | Tempo de resposta (min) |
|---|---|---|---|
| 15 | 3 convencionais | 2,0 | 10,1 |
| 15 | 2 alta velocidade | 0,8 | 4,9 |
| 20 | 3 convencionais | 7,8 | 15,8 |
| 20 | 2 alta velocidade | 1,7 | 5,7 |
| 22 | 3 convencionais | 17,1 | 25,1 |
| 22 | 2 alta velocidade | 2,2 | 6,2 |

Com máquinas duas vezes mais rápidas a melhoria é grande, mas parte vem de haver **mais capacidade total** (30 contra 22,5 amostras/h). Para isolar o efeito comparou-se com **capacidade igual** (2 máquinas de 5,33 min):

| λ | Configuração | Espera média (min) | Tempo de resposta (min) |
|---|---|---|---|
| 20 | 3 × 8 min | 7,8 | 15,8 |
| 20 | 2 × 5,33 min | 7,4 | 12,8 |
| 22 | 3 × 8 min | 17,1 | 25,1 |
| 22 | 2 × 5,33 min | 15,6 | 20,9 |

Com capacidade igual a **espera na fila é praticamente a mesma**, e só o tempo de resposta baixa (cerca de 3 a 4 min), porque cada análise é mais curta. Máquinas mais rápidas ajudam sobretudo no tempo de resposta; as filas só desaparecem se a capacidade total aumentar.


---

## 6. Problemas de concretização

Durante o desenvolvimento do projeto, surgiram alguns desafios que exigiram pesquisa e alguns ajustes na abordagem inicial.

A nível visual, sendo o FreeSimpleGUI uma biblioteca relativamente nova para nós, deu algum trabalho organizar os parâmetros, os indicadores e os gráficos de forma clara na mesma janela, bem como integrar e redimensionar corretamente as figuras do matplotlib.

A nível lógico, a principal dificuldade prendeu-se com a consistência das unidades de tempo (converter a taxa de chegada de horas para minutos) e com o fecho da simulação quando drain_queue = False, de modo a não distorcer a taxa de ocupação das máquinas. Além disso, tivemos de adicionar validações (try...except) para impedir que o programa fechasse ao introduzir valores inválidos na interface.
Os restantes percalços foram pequenos erros de código resolvidos através de testes e tentativa e erro.

---

## 7. Conclusão

Concluindo, conseguimos desenvolver uma aplicação funcional, intuitiva e capaz de simular com rigor o funcionamento de um laboratório de análises clínicas, cumprindo todos os objetivos propostos. 

A análise dos resultados permitiu perceber que o principal gargalo depende diretamente da taxa de ocupação: abaixo de 0,8 o sistema opera de forma estável, mas à medida que se aproxima ou ultrapassa 1 (como acima das 30 amostras/hora com 4 máquinas de 8 minutos) as filas e os tempos de espera disparam. 

Verificámos ainda que reforçar a capacidade é muito mais eficaz do que apenas aumentar a velocidade sem elevar o limite total do laboratório, que as prioridades redistribuem a espera em vez de a reduzir, e que o tempo máximo de espera garante qualidade clínica, mas não resolve a sobrecarga.

Embora existam algumas limitações nesta versão (como a simulação de apenas um dia com máquinas iguais, dois níveis de prioridade e a ausência de avarias ou calibrações), consideramos o projeto muito bem-sucedido. Este trabalho foi essencial para consolidar os conhecimentos da unidade curricular, nomeadamente na manipulação de estruturas de dados, modularização e integração de bibliotecas, aplicando-os num contexto prático ligado à Engenharia Biomédica. 

Como evoluções futuras, faria sentido incluir a simulação de avarias e calibrações programadas, máquinas especializadas por tipo de análise e a execução de simulações contínuas ao longo de vários dias.
