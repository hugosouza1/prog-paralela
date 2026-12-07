#!/usr/bin/env python3
"""
Lê resultados/brutos.csv (gerado por roda_experimentos.sh) e produz:
    resumo.csv            média, desvio padrão, speedup e eficiência por (N, P, T)
    heatmap_N<valor>.png  mesmo dado em mapa de calor
    tempo_vs_N.png        tempo vs N, uma linha por (P, T)
    speedup_vs_N.png      speedup vs N, uma linha por (P, T)
    ... e versões pareadas (2 instâncias lado a lado) de speedup, eficiência
        e computação x comunicação vs. configuração (P x T)

Uso:
    python3 gera_graficos.py                  # usa resultados/brutos.csv
    python3 gera_graficos.py outro/brutos.csv
"""
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import NullLocator

csv_in = sys.argv[1] if len(sys.argv) > 1 else "resultados/brutos.csv"
saida = os.path.dirname(csv_in) or "."

df = pd.read_csv(csv_in)
seq = df[df["versao"] == "seq"]
df = df[df["versao"] == "par"]

# ---------- estatísticas ----------
r = (df.groupby(["N", "P", "T"])
       .agg(tempo_media=("total", "mean"), tempo_dp=("total", "std"),
            comm_media=("comm", "mean"), comm_dp=("comm", "std"),
            espera_media=("espera", "mean"), espera_dp=("espera", "std"),
            reps=("total", "count"))
       .reset_index())
r["espera_%_do_tempo"] = 100 * r["espera_media"] / r["tempo_media"]
r["tempo_cv_%"] = 100 * r["tempo_dp"] / r["tempo_media"]
r["comm_%_do_tempo"] = 100 * r["comm_media"] / r["tempo_media"]

base = seq.groupby("N")["total"].mean()  # referência: versão sequencial
r["speedup"] = r.apply(lambda x: base.get(x.N, np.nan) / x.tempo_media, axis=1)
r["eficiencia"] = r["speedup"] / (r["P"] * r["T"])
r["eficiencia_%"] = 100 * r["eficiencia"]
r.to_csv(os.path.join(saida, "resumo.csv"), index=False)

seq_r = seq.groupby("N")["total"].agg(["mean", "std", "count"]).reset_index()
seq_r.columns = ["N", "tempo_media", "tempo_dp", "reps"]
seq_r.to_csv(os.path.join(saida, "resumo_sequencial.csv"), index=False)
print(seq_r.to_string(index=False))
print(r.to_string(index=False))

# ---------- heatmap por N ----------
CMAP_PR = LinearSegmentedColormap.from_list("preto_vermelho", ["#000000", "#8b0000", "#ff4d4d"])


def cor_texto(rgba):
    """Branco em fundo escuro e preto em fundo claro, para o número ficar legível."""
    lum = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
    return "black" if lum > 0.45 else "white"


for n, d in r.groupby("N"):
    ps, ts = sorted(d.P.unique()), sorted(d["T"].unique())
    Z = np.full((len(ts), len(ps)), np.nan)
    for _, row in d.iterrows():
        Z[ts.index(row["T"]), ps.index(row["P"])] = row["tempo_media"]

    fig, ax = plt.subplots(figsize=(6, 5))
    im = ax.imshow(Z, origin="lower", cmap=CMAP_PR, aspect="auto")
    ax.set_xticks(range(len(ps)))
    ax.set_xticklabels(ps)
    ax.set_yticks(range(len(ts)))
    ax.set_yticklabels(ts)
    ax.set_xlabel("Processos MPI")
    ax.set_ylabel("Threads OpenMP")
    ax.set_title(f"Tempo médio (s), N={n}")
    for i in range(len(ts)):
        for j in range(len(ps)):
            if not np.isnan(Z[i, j]):
                cor_txt = cor_texto(im.cmap(im.norm(Z[i, j])))
                ax.text(j, i, f"{Z[i, j]:.3f}", ha="center", va="center", color=cor_txt,
                        fontsize=9, fontweight="bold")
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(os.path.join(saida, f"heatmap_N{n}.png"), dpi=150)
    plt.close(fig)

# ---------- variando N ----------
Ns = sorted(r["N"].unique())
cores_p = {p: plt.cm.tab10(i) for i, p in enumerate(sorted(r["P"].unique()))}
marc_t = dict(zip(sorted(r["T"].unique()), "osD^vP*X"))


def estilo(p, t):
    return dict(color=cores_p[p], marker=marc_t[t], label=f"P={p}, T={t}")


def eixo_n(ax):
    """Eixo X em escala log, com ticks exatamente nos valores de N testados."""
    ax.set_xscale("log")
    ax.set_xticks(Ns)
    ax.set_xticklabels([f"{n:,}".replace(",", ".") for n in Ns], rotation=45)
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel("Número de partículas (N)")
    ax.grid(True, alpha=0.3)


def grade(n_plots, larg=5, alt=4, cols=3):
    cols = min(cols, n_plots)
    lin = -(-n_plots // cols)
    fig, axs = plt.subplots(lin, cols, figsize=(larg * cols, alt * lin), squeeze=False)
    for ax in axs.ravel()[n_plots:]:
        ax.axis("off")
    return fig, axs.ravel()[:n_plots]


def plot_pares_vs_threads(
    dados,
    ns_ordenados,
    prefixo_arquivo,
    modo="linhas_threads",
    coluna_y=None,
    ylabel="",
    linha_ideal=None,
    pares_por_imagem=2,
):
    """
    Gera imagens contendo `pares_por_imagem` instâncias de N lado a lado.
    - modo="linhas_threads": métrica (`coluna_y`) vs. threads OpenMP, uma curva por P.
    - modo="barra_empilhada": computação vs. comunicação por configuração P x T.
    """
    largura_painel = 6.2 if modo == "barra_empilhada" else 5.5
    for idx in range(0, len(ns_ordenados), pares_por_imagem):
        par_n = ns_ordenados[idx : idx + pares_por_imagem]
        fig, axs = plt.subplots(1, len(par_n), figsize=(largura_painel * len(par_n), 4.2), squeeze=False)
        axs_linha = axs[0]

        for ax, n in zip(axs_linha, par_n):
            d = dados[dados["N"] == n]
            if modo == "barra_empilhada":
                d_ord = d.sort_values(["P", "T"])
                rot = [f"{p}x{t}" for p, t in zip(d_ord["P"], d_ord["T"])]
                comp = d_ord["tempo_media"] - d_ord["comm_media"] - d_ord["espera_media"]
                ax.bar(rot, comp, label="cálculo")
                ax.bar(rot, d_ord["espera_media"], bottom=comp,
                       label="espera (desbalanceamento)", color="tab:orange")
                ax.bar(rot, d_ord["comm_media"], bottom=comp + d_ord["espera_media"],
                       label="comunicação (Bcast + Allgatherv)", color="tab:red")
                
                ax.set_xlabel("P x T")
                ax.set_ylabel("Tempo (s)")
                ax.tick_params(axis="x", rotation=60)
            else:
                for p, dp in d.groupby("P"):
                    dp = dp.sort_values("T")
                    ax.plot(p * dp["T"], dp[coluna_y], marker="o",
                            color=cores_p[p], label=f"P={p}")
                if linha_ideal == "workers":
                    w = np.array(sorted((d["P"] * d["T"]).unique()))
                    ax.plot(w, w, "k--", lw=1, label="ideal")
                ax.set_xscale("log", base=2)
                ax.set_xticks(sorted((d["P"] * d["T"]).unique()))
                ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
                ax.set_xlabel("Workers (P × T)")
                # for p, dp in d.groupby("P"):
                #     dp = dp.sort_values("T")
                #     ax.plot(
                #         dp["T"],
                #         dp[coluna_y],
                #         marker="o",
                #         color=cores_p[p],
                #         label=f"P={p}",
                #     )
                # if linha_ideal is not None:
                #     ax.axhline(linha_ideal, color="k", ls="--", lw=1, label="ideal")
                # ax.set_xlabel("Threads OpenMP")
                # ax.set_ylabel(ylabel)
                # ax.set_xticks(sorted(d["T"].unique()))
                # ax.grid(True, alpha=0.3)

            ax.set_title(f"N={n}")
            ax.legend(fontsize=8)

        rotulo_n = "_".join(f"N{n}" for n in par_n)
        fig.tight_layout()
        fig.savefig(os.path.join(saida, f"{prefixo_arquivo}_{rotulo_n}.png"), dpi=150)
        plt.close(fig)


# tempo vs N (log-log), com sequencial e referência O(N^2)
fig, ax = plt.subplots(figsize=(9, 6))
for (p, t), d in r.groupby(["P", "T"]):
    d = d.sort_values("N")
    ax.errorbar(d["N"], d["tempo_media"], yerr=d["tempo_dp"], capsize=2, ms=5, lw=1.2, **estilo(p, t))
sq = seq_r.sort_values("N")
ax.errorbar(sq["N"], sq["tempo_media"], yerr=sq["tempo_dp"], color="k", lw=2.5, marker="*", ms=10,
            label="Sequencial")
ref = sq["tempo_media"].iloc[0] * (sq["N"] / sq["N"].iloc[0]) ** 2
ax.plot(sq["N"], ref, "--", color="gray", label="referência O(N²)")
ax.set_yscale("log")
ax.set_ylabel("Tempo total (s)")
eixo_n(ax)
ax.legend(fontsize=8, ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(saida, "tempo_vs_N.png"), dpi=150)
plt.close(fig)

# speedup vs N
fig, ax = plt.subplots(figsize=(9, 6))
for (p, t), d in r.groupby(["P", "T"]):
    d = d.sort_values("N")
    ax.plot(d["N"], d["speedup"], lw=1.2, ms=5, **estilo(p, t))
ax.axhline(1, color="k", lw=1, ls=":")
ax.set_ylabel("Speedup (sequencial / paralelo)")
eixo_n(ax)
ax.legend(fontsize=8, ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(saida, "speedup_vs_N.png"), dpi=150)
plt.close(fig)

# speedup vs threads, um painel por N
fig, axs = grade(len(Ns))

for ax, n in zip(axs, Ns):
    d = r[r["N"] == n]

    for p, dp in d.groupby("P"):
        dp = dp.sort_values("T")
        ax.plot(
            dp["T"],
            dp["speedup"],
            marker="o",
            color=cores_p[p],
            label=f"P={p}"
        )

    ax.set_title(f"N={n}")
    ax.set_xlabel("Threads OpenMP")
    ax.set_ylabel("Speedup")
    ax.set_xticks(sorted(d["T"].unique()))
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(saida, "speedup_vs_threads.png"), dpi=150)
plt.close(fig)

# speedup vs threads em pares lado a lado (ex.: N2000_N3000, N5000_N8000, N10000_N12000)
plot_pares_vs_threads(
    dados=r,
    ns_ordenados=Ns,
    prefixo_arquivo="speedup_vs_threads",
    modo="linhas_threads",
    coluna_y="speedup",
    ylabel="Speedup",
    pares_por_imagem=2,
)

# computação x comunicação por configuração, um painel por N
fig, axs = grade(len(Ns), larg=6)
for ax, n in zip(axs, Ns):
    d = r[r["N"] == n].sort_values(["P", "T"])
    rot = [f"{p}x{t}" for p, t in zip(d["P"], d["T"])]
    comp = d["tempo_media"] - d["comm_media"]
    ax.bar(rot, comp, label="demais etapas")
    ax.bar(rot, d["comm_media"], bottom=comp, label="comunicação (Bcast + Allgatherv)", color="tab:red")
    ax.set_title(f"N={n}")
    ax.set_xlabel("P x T")
    ax.set_ylabel("Tempo (s)")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(saida, "comp_vs_comm.png"), dpi=150)
plt.close(fig)

# computação x comunicação em pares lado a lado (ex.: N2000_N3000, N5000_N8000, N10000_N12000)
plot_pares_vs_threads(
    dados=r,
    ns_ordenados=Ns,
    prefixo_arquivo="comp_vs_comm",
    modo="barra_empilhada",
    pares_por_imagem=2,
)

# eficiência vs N
fig, ax = plt.subplots(figsize=(9, 6))

for (p, t), d in r.groupby(["P", "T"]):
    d = d.sort_values("N")
    ax.plot(d["N"], d["eficiencia_%"],
            lw=1.2, ms=5, **estilo(p, t))

ax.axhline(100, color="k", lw=1, ls=":", label="eficiência ideal")
ax.set_ylabel("Eficiência (%)")
eixo_n(ax)
ax.legend(fontsize=8, ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(saida, "eficiencia_vs_N.png"), dpi=150)
plt.close(fig)

# eficiência vs threads, um painel por N
fig, axs = grade(len(Ns))

for ax, n in zip(axs, Ns):
    d = r[r["N"] == n]

    for p, dp in d.groupby("P"):
        dp = dp.sort_values("T")
        ax.plot(
            dp["T"],
            dp["eficiencia_%"],
            marker="o",
            color=cores_p[p],
            label=f"P={p}"
        )

    ax.axhline(100, color="k", ls="--", lw=1, label="ideal")
    ax.set_title(f"N={n}")
    ax.set_xlabel("Threads OpenMP")
    ax.set_ylabel("Eficiência (%)")
    ax.set_xticks(sorted(d["T"].unique()))
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

fig.tight_layout()
fig.savefig(os.path.join(saida, "eficiencia_vs_threads.png"), dpi=150)
plt.close(fig)

# eficiência vs threads em pares lado a lado (ex.: N2000_N3000, N5000_N8000, N10000_N12000)
plot_pares_vs_threads(
    dados=r,
    ns_ordenados=Ns,
    prefixo_arquivo="eficiencia_vs_threads",
    modo="linhas_threads",
    coluna_y="eficiencia_%",
    ylabel="Eficiência (%)",
    linha_ideal=100,
    pares_por_imagem=2,
)



# ---------- heatmap por N (em pares lado a lado) ----------
CMAP_PR = LinearSegmentedColormap.from_list("preto_vermelho", ["#000000", "#8b0000", "#ff4d4d"])


def cor_texto(rgba):
    """Branco em fundo escuro e preto em fundo claro, para o número ficar legível."""
    lum = 0.299 * rgba[0] + 0.587 * rgba[1] + 0.114 * rgba[2]
    return "black" if lum > 0.45 else "white"


pares_por_imagem = 2
for idx in range(0, len(Ns), pares_por_imagem):
    par_n = Ns[idx : idx + pares_por_imagem]
    fig, axs = plt.subplots(1, len(par_n), figsize=(6.2 * len(par_n), 4.8), squeeze=False)

    for ax, n in zip(axs[0], par_n):
        d = r[r["N"] == n]
        ps, ts = sorted(d["P"].unique()), sorted(d["T"].unique())
        Z = np.full((len(ts), len(ps)), np.nan)
        for _, row in d.iterrows():
            Z[ts.index(row["T"]), ps.index(row["P"])] = row["tempo_media"]

        im = ax.imshow(Z, origin="lower", cmap=CMAP_PR, aspect="auto")
        ax.set_xticks(range(len(ps)))
        ax.set_xticklabels(ps)
        ax.set_yticks(range(len(ts)))
        ax.set_yticklabels(ts)
        ax.set_xlabel("Processos MPI")
        ax.set_ylabel("Threads OpenMP")
        ax.set_title(f"Tempo médio (s), N={n}")

        for i in range(len(ts)):
            for j in range(len(ps)):
                if not np.isnan(Z[i, j]):
                    cor_txt = cor_texto(im.cmap(im.norm(Z[i, j])))
                    ax.text(
                        j,
                        i,
                        f"{Z[i, j]:.3f}",
                        ha="center",
                        va="center",
                        color=cor_txt,
                        fontsize=9,
                        fontweight="bold",
                    )

        fig.colorbar(im, ax=ax)

    rotulo_n = "_".join(f"N{n}" for n in par_n)
    fig.tight_layout()
    fig.savefig(os.path.join(saida, f"heatmap_{rotulo_n}.png"), dpi=150)
    plt.close(fig)

print(f"Gráficos salvos em {saida}/")