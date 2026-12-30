#gravar e ler os ficheiros de configuração, amostras e relatório da simulação.

import json

#Grava a configuração num ficheiro JSON
def grava_perfil(caminho, config):
    ficheiro = open(caminho, "w", encoding="utf-8")
    json.dump(config, ficheiro, indent=4, ensure_ascii=False)
    ficheiro.close()


#Lê uma configuração de um ficheiro JSON (devolve {} se o ficheiro for inválido)
def carrega_perfil(caminho):
    config = {}
    try:
        ficheiro = open(caminho, "r", encoding="utf-8")
        config = json.load(ficheiro)
        ficheiro.close()
    except (OSError, ValueError):
        config = {}
    return config


#Formata um tempo com 2 casas decimais ("" se não existir)
def texto_tempo(valor):
    if valor is None:
        texto = ""
    else:
        texto = f"{valor:.2f}"
    return texto


#grava uma linha CSV com os dado de uma amostra
def linha_csv(amostra):
    espera = ""
    resposta = ""
    if amostra["inicio"] is not None:
        espera = texto_tempo(amostra["inicio"] - amostra["chegada"])
    if amostra["fim"] is not None:
        resposta = texto_tempo(amostra["fim"] - amostra["chegada"])
    return (f"{amostra['id']};{amostra['urgente']};{amostra['rejeitada']};"
            f"{texto_tempo(amostra['chegada'])};{texto_tempo(amostra['inicio'])};"
            f"{texto_tempo(amostra['fim'])};{espera};{resposta}\n")


# grava uma linha por amostra (separador ';', para abrir no Excel) e devolve o número de amostras gravadas
def exporta_csv(res, caminho):
    ficheiro = open(caminho, "w", encoding="utf-8")
    ficheiro.write("id;urgente;rejeitada;chegada;inicio;fim;espera;resposta\n")
    for amostra in res["amostras"]:
        ficheiro.write(linha_csv(amostra))
    ficheiro.close()
    return len(res["amostras"])


# Grava a configuração e as métricas finais num ficheiro JSON.
def exporta_relatorio(res, caminho):
    relatorio = {
        "configuracao": res["config"],
        "amostras_recebidas": res["amostras_recebidas"],
        "amostras_concluidas": res["amostras_concluidas"],
        "amostras_rejeitadas": res["amostras_rejeitadas"],
        "espera_media_min": round(res["espera_media"], 3),
        "espera_max_min": round(res["espera_max"], 3),
        "pct_sem_espera": round(res["pct_sem_espera"], 2),
        "resposta_media_min": round(res["resposta_media"], 3),
        "fila_media": round(res["fila_media"], 3),
        "fila_max": res["fila_max"],
        "ocupacao_media_pct": round(res["ocupacao_media"], 2),
        "ocupacao_por_maquina_pct": res["ocupacao_maquinas"],
        "tempo_simulado_min": round(res["tempo_final"], 2),
    }
    ficheiro = open(caminho, "w", encoding="utf-8")
    json.dump(relatorio, ficheiro, indent=4, ensure_ascii=False)
    ficheiro.close()
