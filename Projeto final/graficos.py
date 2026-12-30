
import os
from matplotlib.figure import Figure
from motor_simulacao import simula_laboratorio

VERDE = "#00C853"
AMARELO = "#FFD600"
VERMELHO = "#FF1744"
AZUL = "#2979FF"
ROXO = "#AA00FF"
LARANJA = "#FF9100"
CIANO = "#00B8D4"

#Cria uma figura vazia com um único conjunto de eixos
def cria_figura(largura=7.0, altura=3.8):
    figura = Figure(figsize=(largura, altura), tight_layout=True)
    eixos = figura.add_subplot(111)
    return figura, eixos


#Evolução do número de amostras em espera ao longo do tempo.
def grafico_fila(res):
    tempos = []
    tamanhos = []
    for tempo, tamanho in res["historico_fila"]:
        tempos.append(tempo)
        tamanhos.append(tamanho)

    figura, eixos = cria_figura()
    # "post": o tamanho da fila mantém-se igual até ao evento seguinte
    eixos.step(tempos, tamanhos, where="post", color=AZUL, linewidth=1.6)
    eixos.fill_between(tempos, tamanhos, step="post", color=AZUL, alpha=0.25)
    eixos.axhline(res["fila_media"], color=VERMELHO, linestyle="--", linewidth=2,
                  label=f"Média ponderada no tempo ({res['fila_media']:.2f})")
    eixos.set_title("Evolução da fila de espera", fontweight="bold")
    eixos.set_xlabel("Tempo (min)")
    eixos.set_ylabel("Amostras em espera")
    eixos.set_ylim(bottom=0)
    eixos.legend()
    eixos.grid(alpha=0.3)
    return figura

# Verde se a máquina tem folga, amarelo se está a ficar cheia, vermelho se está no limite.
def cor_da_ocupacao(ocupacao):
    if ocupacao < 70:
        cor = VERDE
    elif ocupacao < 90:
        cor = AMARELO
    else:
        cor = VERMELHO
    return cor


# Barras com a taxa de ocupação (%) de cada analisador.
def grafico_ocupacao(res):
    ids = list(res["ocupacao_maquinas"].keys())
    valores = list(res["ocupacao_maquinas"].values())
    cores = []
    for valor in valores:
        cores.append(cor_da_ocupacao(valor))

    figura, eixos = cria_figura()
    barras = eixos.bar(ids, valores, color=cores, edgecolor="black")
    eixos.bar_label(barras, fmt="%.1f%%", padding=3, fontweight="bold")
    eixos.axhline(res["ocupacao_media"], color=AZUL, linestyle="--", linewidth=2,
                  label=f"Média global ({res['ocupacao_media']:.1f}%)")
    eixos.set_title("Taxa de ocupação dos analisadores", fontweight="bold")
    eixos.set_ylabel("Ocupação (%)")
    eixos.set_ylim(0, 112)
    eixos.legend()
    eixos.grid(axis="y", alpha=0.3)
    return figura


# Esperas (min) das amostras atendidas de uma prioridade.
def esperas_da_prioridade(res, urgente):
    esperas = []
    for amostra in res["amostras"]:
        if amostra["inicio"] is not None and amostra["urgente"] == urgente:
            esperas.append(amostra["inicio"] - amostra["chegada"])
    return esperas

# Distribuição dos tempos de espera (com prioridades, separa urgentes e rotina).
def grafico_histograma(res):
    figura, eixos = cria_figura()
    if res["config"]["prioridades"]:
        eixos.hist([esperas_da_prioridade(res, True), esperas_da_prioridade(res, False)],
                   bins=20, color=[VERMELHO, CIANO], edgecolor="white",
                   label=["Urgentes", "Rotina"])
    else:
        eixos.hist(res["esperas"], bins=20, color=LARANJA, edgecolor="white")
    eixos.axvline(res["espera_media"], color=ROXO, linestyle="--", linewidth=2,
                  label=f"Média ({res['espera_media']:.2f} min)")
    eixos.set_title("Histograma dos tempos de espera", fontweight="bold")
    eixos.set_xlabel("Tempo de espera (min)")
    eixos.set_ylabel("Número de amostras")
    eixos.legend()
    eixos.grid(axis="y", alpha=0.3)
    return figura

# Espera média obtida a repetir a simulação várias vezes com uma taxa de chegada.
def espera_media_para_taxa(config, taxa, repeticoes):
    soma = 0.0
    for repeticao in range(repeticoes):
        config_corrida = dict(config)
        config_corrida["lambda_rate"] = taxa
        config_corrida["seed"] = 1000 * taxa + repeticao
        soma += simula_laboratorio(config_corrida)["espera_media"]
    return soma / repeticoes


# Espera média para cada taxa de chegada da lista (média de várias repetições).
def estudo_gargalos(config, taxas, repeticoes=10):
    medias = []
    for taxa in taxas:
        medias.append(espera_media_para_taxa(config, taxa, repeticoes))
    return medias


# Espera média em função da taxa de chegada, com a capacidade teórica.
def grafico_gargalos(config, taxas, medias):
    capacidade = config["num_maquinas"] * 60.0 / config["mean_service_time"]

    figura, eixos = cria_figura()
    eixos.plot(taxas, medias, marker="o", color=ROXO, linewidth=2.5, markersize=8,
               label="Espera média")
    eixos.axvline(capacidade, color=VERMELHO, linestyle="--", linewidth=2,
                  label=f"Capacidade teórica ({capacidade:.0f} amostras/h)")
    eixos.set_title("Estudo de gargalos: espera média vs taxa de chegada", fontweight="bold")
    eixos.set_xlabel("Taxa de chegada (amostras/hora)")
    eixos.set_ylabel("Espera média (min)")
    eixos.legend()
    eixos.grid(alpha=0.3)
    return figura


# Grava os gráficos em PNG numa pasta e devolve os caminhos criados.
# "estudo" é o tuplo (config, taxas, medias) do estudo de gargalos, se existir.
def guarda_graficos(res, pasta, estudo=None):
    os.makedirs(pasta, exist_ok=True)
    figuras = {
        "fila_tempo.png": grafico_fila(res),
        "ocupacao.png": grafico_ocupacao(res),
        "histograma_esperas.png": grafico_histograma(res),
    }
    if estudo is not None:
        figuras["gargalos.png"] = grafico_gargalos(estudo[0], estudo[1], estudo[2])

    caminhos = []
    for nome in figuras:
        caminho = os.path.join(pasta, nome)
        figuras[nome].savefig(caminho, dpi=150)
        caminhos.append(caminho)
    return caminhos