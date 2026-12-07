
#!/usr/bin/env python3

import csv
import re
import statistics
from pathlib import Path
from collections import defaultdict

PASTA = Path("resultados_binding")
ARQUIVO_CSV = PASTA / "brutos_binding.csv"
PASTA_LOGS = PASTA / "logs"

CONFIGS = [(4, 1), (2, 2), (1, 4)]


def media(valores):
    return statistics.mean(valores)


def desvio(valores):
    return statistics.stdev(valores) if len(valores) > 1 else 0.0


def fmt(m, d):
    return f"{m:.4f} +/- {d:.4f}"


def ler_csv():
    grupos = defaultdict(list)

    with open(ARQUIVO_CSV, newline="") as arquivo:
        leitor = csv.DictReader(arquivo)

        for linha in leitor:
            chave = (
                int(linha["N"]),
                int(linha["P"]),
                int(linha["T"]),
                linha["binding"]
            )

            linha["total"] = float(linha["total"])
            linha["comm"] = float(linha["comm"])
            linha["rep"] = int(linha["rep"])

            grupos[chave].append(linha)

    return grupos


def ler_log(caminho):
    texto = caminho.read_text(errors="replace")

    # Extrai os ranks e os conjuntos de CPUs informados
    # pelo Open MPI em --report-bindings.
    #
    # Exemplo comum:
    # MCW rank 0 bound to package[0][core:0]
    # MCW rank 1 bound to package[0][core:1]

    bindings = {}

    padrao = re.compile(
        r"MCW\s+rank\s+(\d+)\s+bound\s+to\s+(.+)",
        re.IGNORECASE
    )

    for linha in texto.splitlines():
        encontrado = padrao.search(linha)

        if encontrado:
            rank = int(encontrado.group(1))
            mapa = encontrado.group(2).strip()
            bindings[rank] = mapa

    # Verifica mensagens de erro e avisos.
    erros = [
        linha.strip()
        for linha in texto.splitlines()
        if re.search(r"\berror\b|\bfatal\b", linha, re.I)
    ]

    avisos = [
        linha.strip()
        for linha in texto.splitlines()
        if re.search(r"\bwarning\b", linha, re.I)
    ]

    return {
        "bindings": bindings,
        "erros": erros,
        "avisos": avisos,
        "arquivo": str(caminho)
    }


def extrair_nucleos(mapa):
    # Extrai identificadores de core de formatos comuns
    # do Open MPI, como core:0 ou core:0-3.
    encontrados = re.findall(
        r"core:(\d+)(?:-(\d+))?",
        mapa
    )

    nucleos = set()

    for inicio, fim in encontrados:
        a = int(inicio)
        b = int(fim) if fim else a
        nucleos.update(range(a, b + 1))

    return nucleos


def analisar_logs(dados):
    resultado = defaultdict(list)

    for (n, p, t, binding), execucoes in dados.items():

        for execucao in execucoes:

            caminho = execucao.get("log", "").strip()

            if not caminho:
                caminho = (
                    f"{binding}_N{n}_P{p}_T{t}_rep"
                    f"{execucao['rep']}.log"
                )
                caminho = str(PASTA_LOGS / Path(caminho).name)

            arquivo = Path(caminho)

            if not arquivo.exists():
                resultado[(n, p, t, binding)].append({
                    "rep": execucao["rep"],
                    "status": "LOG AUSENTE",
                    "bindings": {},
                    "compartilhados": [],
                    "erros": [],
                    "avisos": []
                })
                continue

            log = ler_log(arquivo)
            bindings = log["bindings"]

            # Verifica compartilhamento de cores físicos.
            ocupacao = defaultdict(list)

            for rank, mapa in bindings.items():
                for core in extrair_nucleos(mapa):
                    ocupacao[core].append(rank)

            compartilhados = [
                (core, ranks)
                for core, ranks in ocupacao.items()
                if len(ranks) > 1
            ]

            # Compara o binding solicitado com o observado.
            if len(bindings) != p:
                status = (
                    f"INCOMPLETO ({len(bindings)}/{p} ranks)"
                )
            elif binding == "none":
                status = "SEM BINDING SOLICITADO"
            elif compartilhados:
                status = "CORES COMPARTILHADOS"
            else:
                status = "SEM COMPARTILHAMENTO OBSERVADO"

            resultado[(n, p, t, binding)].append({
                "rep": execucao["rep"],
                "status": status,
                "bindings": bindings,
                "compartilhados": compartilhados,
                "erros": log["erros"],
                "avisos": log["avisos"]
            })

    return resultado


def gerar_relatorio(dados, logs):
    linhas = []

    def out(texto=""):
        print(texto)
        linhas.append(texto)

    out("=" * 85)
    out("ANALISE COMBINADA DE DESEMPENHO E BINDING")
    out("=" * 85)

    resumo = []

    instancias = sorted(set(k[0] for k in dados))

    for n in instancias:

        out(f"\n{'=' * 85}")
        out(f"INSTANCIA N={n}")
        out("=" * 85)

        for p, t in CONFIGS:

            sem = dados.get((n, p, t, "none"), [])
            com = dados.get((n, p, t, "core"), [])

            if not sem or not com:
                out(f"\nP={p}, T={t}: dados incompletos.")
                continue

            tempos_sem = [x["total"] for x in sem]
            tempos_com = [x["total"] for x in com]

            comm_sem = [x["comm"] for x in sem]
            comm_com = [x["comm"] for x in com]

            m_sem = media(tempos_sem)
            m_com = media(tempos_com)

            melhoria = (m_sem - m_com) / m_sem * 100

            out(f"\nConfiguracao P={p}, T={t}")
            out(f"  Sem binding: {fmt(m_sem, desvio(tempos_sem))} s")
            out(f"  Com binding: {fmt(m_com, desvio(tempos_com))} s")
            out(f"  Melhoria com binding: {melhoria:+.2f}%")

            out(
                f"  Comunicacao sem binding: {media(comm_sem):.4f} s"
            )
            out(
                f"  Comunicacao com binding: {media(comm_com):.4f} s"
            )

            # Analise dos logs.
            for tipo in ["none", "core"]:

                registros = logs.get((n, p, t, tipo), [])

                compartilhamentos = sum(
                    len(x["compartilhados"])
                    for x in registros
                )

                incompletos = sum(
                    "INCOMPLETO" in x["status"]
                    or x["status"] == "LOG AUSENTE"
                    for x in registros
                )

                erros = sum(
                    len(x["erros"])
                    for x in registros
                )

                out(
                    f"  Logs {tipo}: {len(registros)} execucoes, "
                    f"{compartilhamentos} ocorrencias de cores "
                    f"compartilhados, {incompletos} incompletos, "
                    f"{erros} erros"
                )

                for registro in registros:
                    out(
                        f"    rep={registro['rep']}: "
                        f"{registro['status']}"
                    )

                    for rank, mapa in sorted(
                        registro["bindings"].items()
                    ):
                        out(f"      rank {rank}: {mapa}")

                    for core, ranks in registro["compartilhados"]:
                        out(
                            f"      ATENCAO: core {core} "
                            f"compartilhado pelos ranks {ranks}"
                        )

                    for erro in registro["erros"]:
                        out(f"      ERRO: {erro}")

            resumo.append({
                "N": n,
                "P": p,
                "T": t,
                "media_sem": m_sem,
                "media_com": m_com,
                "melhoria_percentual": melhoria,
                "comm_sem": media(comm_sem),
                "comm_com": media(comm_com),
            })

    out("\n" + "=" * 85)
    out("RESUMO GERAL")
    out("=" * 85)

    for p, t in CONFIGS:
        itens = [
            x for x in resumo
            if x["P"] == p and x["T"] == t
        ]

        if itens:
            melhoria = media([
                x["melhoria_percentual"] for x in itens
            ])

            out(
                f"P={p}, T={t}: melhoria media com binding "
                f"= {melhoria:+.2f}%"
            )

    out("\n" + "=" * 85)
    out("CONCLUSAO")
    out("=" * 85)

    itens = [
        x for x in resumo
        if x["P"] == 4 and x["T"] == 1
    ]

    if itens:
        melhorias = [
            x["melhoria_percentual"] for x in itens
        ]

        positivas = sum(x > 2 for x in melhorias)
        melhoria_media = media(melhorias)

        if melhoria_media > 2 and positivas == len(melhorias):
            out(
                "P=4,T=1 melhorou em todas as instancias "
                "com binding."
            )
            out(
                "Resultado compativel com a hipotese de "
                "posicionamento inadequado dos processos."
            )

        elif melhoria_media > 2:
            out(
                "P=4,T=1 apresentou melhoria media, "
                "mas o efeito nao foi consistente."
            )

        elif melhoria_media < -2:
            out(
                "P=4,T=1 piorou com binding. "
                "Os resultados nao sustentam a hipotese inicial."
            )

        else:
            out(
                "P=4,T=1 apresentou pouca alteracao. "
                "O binding provavelmente nao explica sozinho "
                "a diferenca de desempenho."
            )

    out(
        "\nATENCAO: o compartilhamento e inferido a partir "
        "dos identificadores de core exibidos pelo MPI."
    )
    out(
        "A ausencia de compartilhamento nao comprova, por si so, "
        "que as threads OpenMP estao corretamente posicionadas."
    )

    PASTA.mkdir(parents=True, exist_ok=True)

    with open(PASTA / "relatorio_binding.txt", "w") as arquivo:
        arquivo.write("\n".join(linhas) + "\n")

    with open(
        PASTA / "resumo_binding.csv",
        "w",
        newline=""
    ) as arquivo:
        campos = list(resumo[0].keys()) if resumo else []
        escritor = csv.DictWriter(arquivo, fieldnames=campos)
        if campos:
            escritor.writeheader()
            escritor.writerows(resumo)

    out("\nArquivos gerados:")
    out("  relatorio_binding.txt")
    out("  resumo_binding.csv")


def main():
    if not ARQUIVO_CSV.exists():
        raise FileNotFoundError(
            f"CSV nao encontrado: {ARQUIVO_CSV}"
        )

    if not PASTA_LOGS.exists():
        raise FileNotFoundError(
            f"Pasta de logs nao encontrada: {PASTA_LOGS}"
        )

    dados = ler_csv()
    logs = analisar_logs(dados)
    gerar_relatorio(dados, logs)


if __name__ == "__main__":
    main()
