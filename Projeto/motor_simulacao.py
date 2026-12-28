
import math
import random

# Constantes e configuração

EVENTO_CHEGADA = "CHEGADA"
EVENTO_SAIDA = "SAIDA"
TEMPO_MINIMO = 1.0          # uma análise nunca dura menos de 1 minuto

CONFIG_PADRAO = {
    "lambda_rate": 20.0,               # amostras/hora
    "num_maquinas": 4,                 # unidades
    "service_distribution": "normal",  # "exponential", "uniform" ou "normal"
    "mean_service_time": 8.0,          # minutos
    "service_std_dev": 2.0,            # minutos (só para a normal)
    "simulation_time": 480,            # minutos (8 horas)
    "drain_queue": True,               # processar a fila depois do fecho?
    "seed": None,                      # número inteiro para repetir resultados
    # Extras
    "prioridades": False,              # urgentes passam à frente na fila?
    "pct_urgentes": 20.0,              # % de amostras urgentes
    "tempo_max_espera": None,          # minutos; None = sem limite
}


def junta_config(config: dict) -> dict:
    """Completa a configuração recebida com os valores por omissão."""
    config_final = dict(CONFIG_PADRAO)
    config_final.update(config)
    return config_final


def valida_config(config: dict) -> str:
    """Devolve uma mensagem de erro, ou "" se a configuração estiver certa."""
    erro = ""
    if config["lambda_rate"] <= 0:
        erro = "A taxa de chegada tem de ser maior que 0."
    elif config["num_maquinas"] < 1 or config["num_maquinas"] != int(config["num_maquinas"]):
        erro = "O número de máquinas tem de ser um inteiro maior ou igual a 1."
    elif config["service_distribution"] not in ("exponential", "uniform", "normal"):
        erro = "A distribuição tem de ser exponential, uniform ou normal."
    elif config["mean_service_time"] <= 0:
        erro = "O tempo médio de análise tem de ser maior que 0."
    elif config["service_std_dev"] < 0:
        erro = "O desvio-padrão não pode ser negativo."
    elif config["simulation_time"] <= 0:
        erro = "O tempo de simulação tem de ser maior que 0."
    elif config["pct_urgentes"] < 0 or config["pct_urgentes"] > 100:
        erro = "A percentagem de urgentes tem de estar entre 0 e 100."
    elif config["tempo_max_espera"] is not None and config["tempo_max_espera"] <= 0:
        erro = "O tempo máximo de espera tem de ser maior que 0."
    return erro

# Geradores aleatórios

def gera_intervalo_chegada(taxa_chegada_hora: float) -> float:
    """Intervalo (em minutos) entre duas chegadas de um processo de Poisson."""
    taxa_minuto = taxa_chegada_hora / 60.0
    u = random.random()
    return -math.log(1.0 - u) / taxa_minuto

def gera_tempo_servico(tipo_distrib: str, media: float, desvio: float) -> float:
    """Duração (em minutos) de uma análise, nunca inferior a TEMPO_MINIMO."""
    if tipo_distrib == "exponential":
        tempo = random.expovariate(1.0 / media)
    elif tipo_distrib == "uniform":
        tempo = random.uniform(max(1.0, media - 3.0), media + 3.0)
    else:
        tempo = random.gauss(media, desvio)
    return max(TEMPO_MINIMO, tempo)

# Estado da simulação (um dicionário que as funções vão atualizando)

def cria_maquinas(num_maquinas: int) -> list:
    """Cria a lista de máquinas; cada máquina é um dicionário."""
    return [
        {
            "id": f"MQ_{i + 1}",
            "ocupada": False,
            "amostra_atual": None,
            "inicio_ocupacao": 0.0,
            "tempo_total_trabalho": 0.0,
            "total_processadas": 0,
        }
        for i in range(num_maquinas)
    ]


def cria_estado(config: dict) -> dict:
    """Cria o estado inicial: lista de eventos vazia, filas vazias, máquinas livres."""
    return {
        "lista_eventos": [],           # tuplos (tempo, tipo, id_amostra, id_maquina)
        "maquinas": cria_maquinas(config["num_maquinas"]),
        "amostras": {},                # id -> dicionário com os dados da amostra
        "fila_urgentes": [],           # ids das amostras urgentes à espera
        "fila_rotina": [],             # ids das restantes amostras à espera
        "contador_amostras": 0,
        "rejeitadas": 0,
        "tempo_anterior": 0.0,
        "area_fila": 0.0,              # soma de (tamanho da fila x tempo)
        "pico_fila": 0,
        "historico_fila": [(0.0, 0)],  # pares (tempo, tamanho da fila)
    }


def tamanho_da_fila(estado: dict) -> int:
    """Número total de amostras à espera."""
    return len(estado["fila_urgentes"]) + len(estado["fila_rotina"])


def procura_maquina_livre(maquinas: list) -> dict:
    """Devolve a primeira máquina livre, ou None se estiverem todas ocupadas."""
    return next((m for m in maquinas if not m["ocupada"]), None)


def procura_maquina_por_id(maquinas: list, id_maquina: str) -> dict:
    """Devolve a máquina com o identificador indicado."""
    return next(m for m in maquinas if m["id"] == id_maquina)


def agenda_chegada(estado: dict, tempo: float) -> None:
    """Agenda a chegada de uma nova amostra no instante indicado."""
    estado["contador_amostras"] += 1
    id_amostra = f"A_{estado['contador_amostras']}"
    estado["lista_eventos"].append((tempo, EVENTO_CHEGADA, id_amostra, None))


def inicia_servico(estado: dict, config: dict, maquina: dict, id_amostra: str, tempo: float) -> None:
    """Ocupa a máquina com a amostra e agenda o evento de saída."""
    maquina["ocupada"] = True
    maquina["amostra_atual"] = id_amostra
    maquina["inicio_ocupacao"] = tempo
    estado["amostras"][id_amostra]["inicio"] = tempo
    duracao = gera_tempo_servico(config["service_distribution"],
                                 config["mean_service_time"],
                                 config["service_std_dev"])
    estado["lista_eventos"].append((tempo + duracao, EVENTO_SAIDA, id_amostra, maquina["id"]))


def retira_proxima_da_fila(estado: dict, config: dict, tempo: float) -> str:
    """Devolve o id da próxima amostra a atender, ou "" se a fila estiver vazia.

    As urgentes passam à frente das de rotina. Se existir um tempo máximo de
    espera, as amostras que esperaram demais estão degradadas: são rejeitadas
    e passa-se à seguinte.
    """
    escolhida = ""
    limite = config["tempo_max_espera"]
    while escolhida == "" and tamanho_da_fila(estado) > 0:
        if len(estado["fila_urgentes"]) > 0:
            candidata = estado["fila_urgentes"].pop(0)
        else:
            candidata = estado["fila_rotina"].pop(0)
        espera = tempo - estado["amostras"][candidata]["chegada"]
        if limite is not None and espera > limite:
            estado["amostras"][candidata]["rejeitada"] = True
            estado["rejeitadas"] += 1
        else:
            escolhida = candidata
    return escolhida

# Tratamento dos dois tipos de evento

def trata_chegada(estado: dict, config: dict, id_amostra: str, tempo: float) -> None:
    """Chegada: regista a amostra, agenda a seguinte e atribui-a a uma máquina ou à fila."""
    estado["amostras"][id_amostra] = {
        "id": id_amostra, "chegada": tempo, "inicio": None, "fim": None,
        "urgente": False, "rejeitada": False,
    }

    # Próxima chegada (só se ainda estivermos dentro do horário)
    proximo = tempo + gera_intervalo_chegada(config["lambda_rate"])
    if proximo <= config["simulation_time"]:
        agenda_chegada(estado, proximo)

    # Extra: triagem por prioridades
    if config["prioridades"] and random.random() * 100 < config["pct_urgentes"]:
        estado["amostras"][id_amostra]["urgente"] = True

    maquina = procura_maquina_livre(estado["maquinas"])
    if maquina is not None:
        inicia_servico(estado, config, maquina, id_amostra, tempo)
    elif estado["amostras"][id_amostra]["urgente"]:
        estado["fila_urgentes"].append(id_amostra)
    else:
        estado["fila_rotina"].append(id_amostra)


def trata_saida(estado: dict, config: dict, id_amostra: str, id_maquina: str, tempo: float) -> None:
    """Saída: conclui a amostra, liberta a máquina e atende a próxima da fila."""
    maquina = procura_maquina_por_id(estado["maquinas"], id_maquina)
    maquina["tempo_total_trabalho"] += tempo - maquina["inicio_ocupacao"]
    maquina["total_processadas"] += 1
    maquina["ocupada"] = False
    maquina["amostra_atual"] = None
    estado["amostras"][id_amostra]["fim"] = tempo

    proxima = retira_proxima_da_fila(estado, config, tempo)
    if proxima != "":
        inicia_servico(estado, config, maquina, proxima, tempo)


def processa_evento(estado: dict, config: dict, evento: tuple) -> None:
    """Avança o relógio até ao evento, trata-o e regista o tamanho da fila."""
    tempo, tipo, id_amostra, id_maquina = evento

    # A área da fila acumula-se ANTES de a fila mudar (média ponderada no tempo)
    estado["area_fila"] += tamanho_da_fila(estado) * (tempo - estado["tempo_anterior"])
    estado["tempo_anterior"] = tempo

    if tipo == EVENTO_CHEGADA:
        trata_chegada(estado, config, id_amostra, tempo)
    else:
        trata_saida(estado, config, id_amostra, id_maquina, tempo)

    tamanho = tamanho_da_fila(estado)
    if tamanho > estado["pico_fila"]:
        estado["pico_fila"] = tamanho
    estado["historico_fila"].append((tempo, tamanho))

# Métricas finais

def calcula_media(valores: list) -> float:
    """Média de uma lista (0 se a lista estiver vazia)."""
    if len(valores) == 0:
        media = 0.0
    else:
        media = sum(valores) / len(valores)
    return media


def calcula_horizonte(estado: dict, config: dict) -> float:
    """Período de observação: com drain_queue vai até à última saída (se passar do fecho)."""
    fecho = float(config["simulation_time"])
    if config["drain_queue"]:
        horizonte = max(estado["tempo_anterior"], fecho)
    else:
        horizonte = fecho
    return horizonte


def fecha_contas(estado: dict, config: dict, horizonte: float) -> None:
    """Sem drain_queue, conta a fila e o trabalho em curso até ao instante de fecho."""
    if not config["drain_queue"]:
        estado["area_fila"] += tamanho_da_fila(estado) * (horizonte - estado["tempo_anterior"])
        for maquina in estado["maquinas"]:
            if maquina["ocupada"]:
                maquina["tempo_total_trabalho"] += horizonte - maquina["inicio_ocupacao"]


def calcula_resultados(estado: dict, config: dict) -> dict:
    """Calcula todas as métricas pedidas no enunciado."""
    horizonte = calcula_horizonte(estado, config)
    fecha_contas(estado, config, horizonte)

    esperas = []
    esperas_urgentes = []
    esperas_rotina = []
    respostas = []
    for amostra in estado["amostras"].values():
        if amostra["inicio"] is not None:
            espera = amostra["inicio"] - amostra["chegada"]
            esperas.append(espera)
            if amostra["urgente"]:
                esperas_urgentes.append(espera)
            else:
                esperas_rotina.append(espera)
        if amostra["fim"] is not None:
            respostas.append(amostra["fim"] - amostra["chegada"])

    sem_espera = 0
    for espera in esperas:
        if espera < 0.000001:
            sem_espera += 1
    if len(esperas) > 0:
        pct_sem_espera = 100.0 * sem_espera / len(esperas)
    else:
        pct_sem_espera = 0.0

    ocupacao = {}
    for maquina in estado["maquinas"]:
        ocupacao[maquina["id"]] = 100.0 * maquina["tempo_total_trabalho"] / horizonte

    recebidas = len(estado["amostras"])
    if recebidas > 0:
        pct_rejeitadas = 100.0 * estado["rejeitadas"] / recebidas
    else:
        pct_rejeitadas = 0.0

    return {
        "config": config,
        "amostras_recebidas": recebidas,
        "amostras_concluidas": len(respostas),
        "amostras_rejeitadas": estado["rejeitadas"],
        "pct_rejeitadas": pct_rejeitadas,
        "espera_media": calcula_media(esperas),
        "espera_max": max(esperas, default=0.0),
        "pct_sem_espera": pct_sem_espera,
        "resposta_media": calcula_media(respostas),
        "fila_media": estado["area_fila"] / horizonte,
        "fila_max": estado["pico_fila"],
        "ocupacao_maquinas": ocupacao,
        "ocupacao_media": calcula_media(list(ocupacao.values())),
        "espera_media_urgentes": calcula_media(esperas_urgentes),
        "espera_media_rotina": calcula_media(esperas_rotina),
        "tempo_final": horizonte,
        "historico_fila": estado["historico_fila"],
        "esperas": esperas,
        "amostras": list(estado["amostras"].values()),
        "maquinas": estado["maquinas"],
    }

# Função principal

def simula_laboratorio(config: dict) -> dict:
    """Corre uma simulação completa e devolve o dicionário com os resultados."""
    config = junta_config(config)
    if config["seed"] is not None:
        random.seed(config["seed"])

    estado = cria_estado(config)
    primeira_chegada = gera_intervalo_chegada(config["lambda_rate"])
    if primeira_chegada <= config["simulation_time"]:
        agenda_chegada(estado, primeira_chegada)

    continua = True
    while len(estado["lista_eventos"]) > 0 and continua:
        # Ordenar e retirar o evento cronologicamente mais próximo
        estado["lista_eventos"].sort(key=lambda ev: ev[0])
        proximo_tempo = estado["lista_eventos"][0][0]
        if (not config["drain_queue"]) and proximo_tempo > config["simulation_time"]:
            continua = False        # sem drain_queue ignora-se o que acontece depois do fecho
        else:
            evento = estado["lista_eventos"].pop(0)
            processa_evento(estado, config, evento)

    return calcula_resultados(estado, config)


def imprime_resultados(res: dict) -> None:
    """Mostra as métricas principais no terminal."""
    print(f"Amostras recebidas:   {res['amostras_recebidas']}")
    print(f"Amostras concluídas:  {res['amostras_concluidas']}")
    print(f"Amostras rejeitadas:  {res['amostras_rejeitadas']}")
    print(f"Espera média (Wq):    {res['espera_media']:.2f} min")
    print(f"Espera máxima:        {res['espera_max']:.2f} min")
    print(f"Sem esperar:          {res['pct_sem_espera']:.1f} %")
    print(f"Tempo resposta (W):   {res['resposta_media']:.2f} min")
    print(f"Fila média (Lq):      {res['fila_media']:.2f}")
    print(f"Fila máxima:          {res['fila_max']}")
    for id_maquina, ocupacao in res["ocupacao_maquinas"].items():
        print(f"  {id_maquina}: {ocupacao:.1f} %")
    print(f"Ocupação média:       {res['ocupacao_media']:.1f} %")


if __name__ == "__main__":
    imprime_resultados(simula_laboratorio({"seed": 42}))
