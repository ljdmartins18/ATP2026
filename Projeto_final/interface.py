import FreeSimpleGUI as sg

from ficheiros import (carrega_perfil, exporta_csv, exporta_relatorio, grava_perfil)
from graficos import (estudo_gargalos, grafico_fila, grafico_gargalos, grafico_histograma,
                      grafico_ocupacao, guarda_graficos)
from motor_simulacao import (CONFIG_PADRAO, junta_config, simula_laboratorio, valida_config)

# Lista das cores usadas 
VERDE = "#00E676"
AMARELO = "#FFD600"
VERMELHO = "#FF1744"
AZUL = "#2979FF"
CIANO = "#00E5FF"
ROXO = "#D500F9"
LARANJA = "#FF9100"
PRETO = "#000000"
BRANCO = "#FFFFFF"

TAMANHO_CANVAS = (700, 380)

# Campos numéricos do formulário: (chave, nome na configuração, rótulo)
CAMPOS_NUMEROS = [
    ("-LAMBDA-", "lambda_rate", "Taxa de chegada"),
    ("-MAQUINAS-", "num_maquinas", "Número de máquinas"),
    ("-MEDIA-", "mean_service_time", "Tempo médio de análise"),
    ("-DESVIO-", "service_std_dev", "Desvio-padrão"),
    ("-TEMPO-", "simulation_time", "Tempo de simulação"),
    ("-PCT_URG-", "pct_urgentes", "% de urgentes"),
]

# Cartões do dashboard: (título, chave, cor de fundo, cor do texto)
KPIS = [
    ("Amostras recebidas (T)", "-K_REC-", AMARELO, PRETO),     #total de amostras que chegaram ao laboratório durante toda a simulação
    ("Amostras concluídas (T)", "-K_CONC-", VERDE, PRETO),   #total de amostras que foram analisadas com sucesso (não rejeitadas)
    ("Rejeitadas (T)", "-K_REJ-", VERMELHO, PRETO),                #total de amostras que foram rejeitadas por excederem o tempo máximo de espera
    ("Ocupação média (%)", "-K_OCUP-", AZUL, PRETO),        #percentagem média de tempo em que os analisadores estiveram ocupados durante toda a simulação
    ("Espera média (Wq)", "-K_WQ-", LARANJA, PRETO),       #tempo médio que as amostras passaram na fila de espera antes de serem analisadas
    ("Espera máxima", "-K_WQMAX-", VERMELHO, PRETO),         #tempo máximo que uma amostra passou na fila de espera antes de ser analisada
    ("Sem esperar (%)", "-K_SEM-", VERDE, PRETO),             #percentagem de amostras que não tiveram de esperar na fila antes de serem analisadas
    ("Tempo de resposta (W)", "-K_W-", AZUL, PRETO),    #tempo médio que as amostras demoraram desde a chegada ao laboratório até à conclusão da análise (espera + análise)
    ("Fila média (Lq)", "-K_LQ-", CIANO, PRETO),         #número médio de amostras na fila de espera durante toda a simulação
    ("Fila máxima", "-K_LQMAX-", ROXO, PRETO),           #número máximo de amostras que estiveram na fila de espera em algum momento durante a simulação
    ("Wq urgentes", "-K_URG-", VERMELHO, PRETO),               #tempo médio que as amostras urgentes passaram na fila de espera antes de serem analisadas
    ("Wq rotina", "-K_ROT-", VERDE, PRETO),              #tempo médio que as amostras de rotina passaram na fila de espera antes de serem analisadas (só se a prioridade estiver ligada)
]
VALOR_VAZIO = "—"


# --------------------------------------Leitura e escrita do formulário--------------------------------------

# True se o texto for um número positivo (inteiro ou com ponto decimal)
def e_numero(texto):
    return texto.replace(".", "", 1).isdigit()


# Lê o formulário. Devolve (configuração, mensagem de erro); o erro é "" se estiver tudo bem.
def le_formulario(valores):
    config = {}
    erro = ""
    for chave, nome, rotulo in CAMPOS_NUMEROS:
        texto = str(valores[chave]).strip().replace(",", ".")
        if e_numero(texto):
            config[nome] = float(texto)
        elif erro == "":
            erro = f"«{rotulo}» tem de ser um número (exemplo: 12.5)."

    config["service_distribution"] = valores["-DISTRIB-"]
    config["drain_queue"] = valores["-DRAIN-"]
    config["prioridades"] = valores["-PRIORIDADES-"]

    # Campos opcionais: vazio significa "não usar"
    config["seed"] = None
    texto_semente = str(valores["-SEED-"]).strip()
    if texto_semente.isdigit():
        config["seed"] = int(texto_semente)
    elif texto_semente != "" and erro == "":
        erro = "A semente tem de ser um número inteiro (ou ficar vazia)."

    config["tempo_max_espera"] = None
    texto_limite = str(valores["-TMAX-"]).strip().replace(",", ".")
    if e_numero(texto_limite):
        config["tempo_max_espera"] = float(texto_limite)
    elif texto_limite != "" and erro == "":
        erro = "O tempo máximo de espera tem de ser um número (ou ficar vazio)."

    if erro == "":
        erro = valida_config(junta_config(config))
    if erro == "":
        config["num_maquinas"] = int(config["num_maquinas"])
    return config, erro


# Escreve uma configuração nos campos do formulário.
def preenche_formulario(janela, config):
    config = junta_config(config)
    for chave, nome, rotulo in CAMPOS_NUMEROS:
        janela[chave].update(config[nome])
    janela["-DISTRIB-"].update(config["service_distribution"])
    janela["-DRAIN-"].update(config["drain_queue"])
    janela["-PRIORIDADES-"].update(config["prioridades"])
    if config["seed"] is None:
        janela["-SEED-"].update("")
    else:
        janela["-SEED-"].update(config["seed"])
    if config["tempo_max_espera"] is None:
        janela["-TMAX-"].update("")
    else:
        janela["-TMAX-"].update(config["tempo_max_espera"])


# Mostra uma mensagem: vermelho se for erro, verde se correu bem, amarelo se for aviso.
def mostra_status(janela, mensagem, tipo):
    if tipo == "erro":
        cor = VERMELHO
    elif tipo == "ok":
        cor = VERDE
    else:
        cor = AMARELO
    janela["-STATUS-"].update(mensagem, text_color=cor)


# --------------------------------------Dashboard e gráficos--------------------------------------

# Formata um tempo, ou "n/d" se a funcionalidade estiver desligada.
def texto_opcional(valor, usar):
    if usar:
        texto = f"{valor:.2f} min"
    else:
        texto = "n/d"
    return texto


# Texto de cada cartão do dashboard, a partir dos resultados.
def formata_kpis(res):
    prioridades = res["config"]["prioridades"]
    return {
        "-K_REC-": str(res["amostras_recebidas"]),
        "-K_CONC-": str(res["amostras_concluidas"]),
        "-K_REJ-": f"{res['amostras_rejeitadas']} ({res['pct_rejeitadas']:.1f} %)",
        "-K_OCUP-": f"{res['ocupacao_media']:.1f} %",
        "-K_WQ-": f"{res['espera_media']:.2f} min",
        "-K_WQMAX-": f"{res['espera_max']:.2f} min",
        "-K_SEM-": f"{res['pct_sem_espera']:.1f} %",
        "-K_W-": f"{res['resposta_media']:.2f} min",
        "-K_LQ-": f"{res['fila_media']:.2f}",
        "-K_LQMAX-": str(res["fila_max"]),
        "-K_URG-": texto_opcional(res["espera_media_urgentes"], prioridades),
        "-K_ROT-": texto_opcional(res["espera_media_rotina"], prioridades),
    }


# Preenche os cartões do dashboard.
def atualiza_kpis(janela, res):
    textos = formata_kpis(res)
    for chave in textos:
        janela[chave].update(textos[chave])


# Põe todos os cartões do dashboard a «—».
def limpa_kpis(janela):
    for titulo, chave, cor, cor_texto in KPIS:
        janela[chave].update(VALOR_VAZIO)


# Desenha uma figura do matplotlib dentro de um Canvas da janela.
def desenha_figura(canvas, figura, anterior):
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

    if anterior is not None:
        anterior.get_tk_widget().forget()
    desenho = FigureCanvasTkAgg(figura, canvas.TKCanvas)
    desenho.draw()
    desenho.get_tk_widget().pack(side="top", fill="both", expand=1)
    return desenho


# Desenha os três gráficos de uma simulação nos respetivos separadores.
def mostra_graficos(janela, res, figuras):
    figuras["-G_FILA-"] = desenha_figura(janela["-G_FILA-"], grafico_fila(res), figuras.get("-G_FILA-"))
    figuras["-G_OCUP-"] = desenha_figura(janela["-G_OCUP-"], grafico_ocupacao(res), figuras.get("-G_OCUP-"))
    figuras["-G_ESP-"] = desenha_figura(janela["-G_ESP-"], grafico_histograma(res), figuras.get("-G_ESP-"))


# Remove todos os gráficos desenhados.
def apaga_graficos(figuras):
    for chave in figuras:
        figuras[chave].get_tk_widget().forget()
    figuras.clear()

# --------------------------------------Construção da janela--------------------------------------


# Botão colorido.
def botao(texto, chave, cor, cor_texto=PRETO, largura=16):
    return sg.Button(texto, key=chave, size=(largura, 1), button_color=(cor_texto, cor),
                     font=("Helvetica", 11, "bold"))


# Linha do formulário: rótulo e caixa de texto.
def campo(rotulo, chave, valor):
    return [sg.Text(rotulo, size=(26, 1)), sg.Input(valor, key=chave, size=(10, 1), justification="right")]


# Cartão colorido do dashboard.
def cartao(titulo, chave, cor, cor_texto):
    return sg.Column([
        [sg.Text(titulo, background_color=cor, text_color=cor_texto, font=("Helvetica", 10, "bold"),
                 size=(18, 1), justification="center")],
        [sg.Text(VALOR_VAZIO, key=chave, background_color=cor, text_color=cor_texto,
                 font=("Helvetica", 20, "bold"), size=(11, 1), justification="center")],
    ], background_color=cor, element_justification="center", pad=(6, 6))


# Linhas de cartões (4 por linha).
def cria_dashboard():
    linhas = []
    linha = []
    for titulo, chave, cor, cor_texto in KPIS:
        linha.append(cartao(titulo, chave, cor, cor_texto))
        if len(linha) == 4:
            linhas.append(linha)
            linha = []
    return linhas


# Separador com um espaço para um gráfico.
def cria_separador(titulo, chave_canvas):
    return sg.Tab(titulo, [[sg.Canvas(key=chave_canvas, size=TAMANHO_CANVAS)]])

#Janela completa: formulário e botões à esquerda, separadores à direita.
def cria_layout() -> list:
    padrao = CONFIG_PADRAO
    parametros = [
        campo("Taxa de chegada (amostras/h)", "-LAMBDA-", padrao["lambda_rate"]),
        campo("Número de máquinas", "-MAQUINAS-", padrao["num_maquinas"]),
        [sg.Text("Distribuição do serviço", size=(26, 1)),
         sg.Combo(["exponential", "uniform", "normal"], default_value=padrao["service_distribution"],
                  key="-DISTRIB-", readonly=True, size=(10, 1))],
        campo("Tempo médio de análise (min)", "-MEDIA-", padrao["mean_service_time"]),
        campo("Desvio-padrão (min)", "-DESVIO-", padrao["service_std_dev"]),
        campo("Tempo de simulação (min)", "-TEMPO-", padrao["simulation_time"]),
        campo("Semente (opcional)", "-SEED-", ""),
        [sg.Checkbox("Processar a fila depois do fecho", default=padrao["drain_queue"], key="-DRAIN-")],
    ]
    extras = [
        [sg.Checkbox("Urgentes passam à frente na fila", default=padrao["prioridades"],
                     key="-PRIORIDADES-")],
        campo("% de amostras urgentes", "-PCT_URG-", padrao["pct_urgentes"]),
        campo("Espera máxima (min, vazio = sem)", "-TMAX-", ""),
    ]
    botoes = [
        [botao("Simular", "-SIMULAR-", VERDE), botao("Limpar", "-LIMPAR-", AMARELO)],
        [botao("Carregar perfil", "-CARREGAR-", AMARELO), botao("Gravar perfil", "-GRAVAR-", VERDE)],
        [botao("Exportar CSV", "-EXP_CSV-", CIANO), botao("Exportar JSON", "-EXP_JSON-", CIANO)],
        [botao("Exportar gráficos", "-EXP_GRAF-", CIANO), botao("Estudo gargalos", "-GARGALOS-", ROXO, BRANCO)],
        [botao("Sair", "-SAIR-", VERMELHO, BRANCO, 34)],
    ]
    esquerda = [
        [sg.Text("LABORATÓRIO DE ANÁLISES CLÍNICAS", font=("Helvetica", 14, "bold"), text_color=BRANCO)],
        [sg.Frame("Parâmetros", parametros, title_color=BRANCO, font=("Helvetica", 11, "bold"))],
        [sg.Frame("Extras", extras, title_color=BRANCO, font=("Helvetica", 11, "bold"))],
        [sg.Frame("Controlo", botoes, title_color=BRANCO, font=("Helvetica", 11, "bold"))],
        [sg.Text("", key="-STATUS-", size=(56, 2), font=("Helvetica", 10, "bold"))],
    ]
    separadores = sg.TabGroup([[
        sg.Tab("Dashboard", cria_dashboard()),
        cria_separador("Fila", "-G_FILA-"),
        cria_separador("Ocupação", "-G_OCUP-"),
        cria_separador("Esperas", "-G_ESP-"),
        cria_separador("Gargalos", "-G_GARG-"),
    ]], key="-SEPARADORES-", title_color=BRANCO, tab_background_color="#37474F",
        selected_title_color=PRETO, selected_background_color=AMARELO,
        font=("Helvetica", 11, "bold"))
    return [[sg.Column(esquerda, vertical_alignment="top"), sg.VSeparator(),
             sg.Column([[separadores]], vertical_alignment="top")]]


# --------------------------------------Ações dos botões---------------------------------------


# Valida o formulário, corre a simulação e mostra os resultados (devolve-os, ou None).
def acao_simular(janela, valores, figuras):
    config, erro = le_formulario(valores)
    resultado = None
    if erro != "":
        mostra_status(janela, erro, "erro")
    else:
        resultado = simula_laboratorio(config)
        atualiza_kpis(janela, resultado)
        mostra_graficos(janela, resultado, figuras)
        mostra_status(janela, "Simulação concluída.", "ok")
    return resultado


# Corre o estudo de gargalos (taxas de 10 a 60) e desenha o gráfico (devolve o estudo, ou None).
def acao_gargalos(janela, valores, figuras):
    config, erro = le_formulario(valores)
    estudo = None
    if erro != "":
        mostra_status(janela, erro, "erro")
    else:
        mostra_status(janela, "A calcular o estudo de gargalos (alguns segundos)...", "aviso")
        janela.refresh()
        taxas = list(range(10, 61, 5))
        medias = estudo_gargalos(config, taxas, 10)
        figura = grafico_gargalos(config, taxas, medias)
        figuras["-G_GARG-"] = desenha_figura(janela["-G_GARG-"], figura, figuras.get("-G_GARG-"))
        estudo = (config, taxas, medias)
        mostra_status(janela, "Estudo concluído (ver o separador Gargalos).", "ok")
    return estudo


# Grava os parâmetros atuais num ficheiro JSON.
def acao_gravar_perfil(janela, valores):
    config, erro = le_formulario(valores)
    if erro != "":
        mostra_status(janela, erro, "erro")
    else:
        caminho = sg.popup_get_file("Gravar perfil", save_as=True, no_window=True,
                                    default_extension=".json", file_types=(("JSON", "*.json"),))
        if caminho:
            grava_perfil(caminho, config)
            mostra_status(janela, f"Perfil gravado em {caminho}", "ok")

# Lê um perfil JSON e preenche o formulário.
def acao_carregar_perfil(janela):
    caminho = sg.popup_get_file("Carregar perfil", no_window=True, file_types=(("JSON", "*.json"),))
    if caminho:
        config = carrega_perfil(caminho)
        erro = ""
        if config == {}:
            erro = "O ficheiro não é um perfil válido."
        else:
            erro = valida_config(junta_config(config))
        if erro == "":
            preenche_formulario(janela, config)
            mostra_status(janela, "Perfil carregado.", "ok")
        else:
            mostra_status(janela, erro, "erro")


# Exporta o CSV, o relatório JSON ou os gráficos da última simulação.
def acao_exportar(janela, evento, resultado, estudo):
    if resultado is None:
        mostra_status(janela, "Faça primeiro uma simulação.", "erro")
    elif evento == "-EXP_CSV-":
        caminho = sg.popup_get_file("Exportar amostras", save_as=True, no_window=True,
                                    default_extension=".csv", file_types=(("CSV", "*.csv"),))
        if caminho:
            total = exporta_csv(resultado, caminho)
            mostra_status(janela, f"{total} amostras gravadas em {caminho}", "ok")
    elif evento == "-EXP_JSON-":
        caminho = sg.popup_get_file("Exportar relatório", save_as=True, no_window=True,
                                    default_extension=".json", file_types=(("JSON", "*.json"),))
        if caminho:
            exporta_relatorio(resultado, caminho)
            mostra_status(janela, f"Relatório gravado em {caminho}", "ok")
    else:
        pasta = sg.popup_get_folder("Pasta onde gravar os gráficos", no_window=True)
        if pasta:
            caminhos = guarda_graficos(resultado, pasta, estudo)
            mostra_status(janela, f"{len(caminhos)} gráficos gravados em {pasta}", "ok")


# Repõe os valores por omissão, limpa o dashboard e apaga os gráficos.
def acao_limpar(janela, figuras):
    preenche_formulario(janela, CONFIG_PADRAO)
    limpa_kpis(janela)
    apaga_graficos(figuras)
    mostra_status(janela, "", "ok")


# --------------------------------------Programa principal--------------------------------------

#Abre a janela e fica à espera dos cliques do utilizador.
def main() -> None:
    sg.theme("DarkBlue3")
    sg.set_options(font=("Helvetica", 10))
    janela = sg.Window("Simulador de um Laboratório de Análises Clínicas", cria_layout(), finalize=True)

    resultado = None        # resultados da última simulação
    estudo = None           # (config, taxas, medias) do último estudo de gargalos
    figuras = {}            # gráficos desenhados na janela

    terminou = False
    while not terminou:
        evento, valores = janela.read()
        if evento == sg.WINDOW_CLOSED:
            terminou = True
        elif evento == "-SAIR-":
            if sg.popup_yes_no("Queres mesmo sair?", title="Sair") == "Yes":
                terminou = True
        elif evento == "-SIMULAR-":
            novo = acao_simular(janela, valores, figuras)
            if novo is not None:
                resultado = novo
        elif evento == "-GARGALOS-":
            novo_estudo = acao_gargalos(janela, valores, figuras)
            if novo_estudo is not None:
                estudo = novo_estudo
        elif evento == "-GRAVAR-":
            acao_gravar_perfil(janela, valores)
        elif evento == "-CARREGAR-":
            acao_carregar_perfil(janela)
        elif evento in ("-EXP_CSV-", "-EXP_JSON-", "-EXP_GRAF-"):
            acao_exportar(janela, evento, resultado, estudo)
        elif evento == "-LIMPAR-":
            acao_limpar(janela, figuras)
            resultado = None
            estudo = None

    janela.close()

if __name__ == "__main__":
    main()
