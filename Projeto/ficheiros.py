"""Leitura e gravação de ficheiros: perfis de configuração (JSON),
amostras (CSV) e relatório da simulação (JSON)."""
import json


def grava_perfil(caminho: str, config: dict) -> None:
    """Grava a configuração num ficheiro JSON."""
    with open(caminho, "w", encoding="utf-8") as ficheiro:
        json.dump(config, ficheiro, indent=4, ensure_ascii=False)


def carrega_perfil(caminho: str) -> dict:
    """Lê uma configuração de um ficheiro JSON (devolve {} se o ficheiro for inválido)."""
    config = {}
    try:
        with open(caminho, "r", encoding="utf-8") as ficheiro:
            config = json.load(ficheiro)
    except (OSError, ValueError):
        config = {}
    return config


def texto_tempo(valor: float) -> str:
    """Formata um tempo com 2 casas decimais ("" se não existir)."""
    if valor is None:
        texto = ""
    else:
        texto = f"{valor:.2f}"
    return texto


def linha_csv(amostra: dict) -> str:
    """Uma linha do CSV com os dados de uma amostra."""
    espera = ""
    resposta = ""
    if amostra["inicio"] is not None:
        espera = texto_tempo(amostra["inicio"] - amostra["chegada"])
    if amostra["fim"] is not None:
        resposta = texto_tempo(amostra["fim"] - amostra["chegada"])
    return (f"{amostra['id']};{amostra['urgente']};{amostra['rejeitada']};"
            f"{texto_tempo(amostra['chegada'])};{texto_tempo(amostra['inicio'])};"
            f"{texto_tempo(amostra['fim'])};{espera};{resposta}\n")


def exporta_csv(res: dict, caminho: str) -> int:
    """Grava uma linha por amostra (separador ';', para abrir no Excel).

    Devolve o número de amostras gravadas.
    """
    with open(caminho, "w", encoding="utf-8") as ficheiro:
        ficheiro.write("id;urgente;rejeitada;chegada;inicio;fim;espera;resposta\n")
        for amostra in res["amostras"]:
            ficheiro.write(linha_csv(amostra))
    return len(res["amostras"])


def exporta_relatorio(res: dict, caminho: str) -> None:
    """Grava a configuração e as métricas finais num ficheiro JSON."""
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
    with open(caminho, "w", encoding="utf-8") as ficheiro:
        json.dump(relatorio, ficheiro, indent=4, ensure_ascii=False)
