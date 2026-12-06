import os
import csv
import math
from collections import defaultdict
import matplotlib.pyplot as plt

os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs("graficos", exist_ok=True)

dados = defaultdict(list)

with open("resultados.csv", newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        n_val = int(row["N"])
        steps = int(row["steps"])
        tipo = row["tipo"]
        ranks = int(row["ranks"])
        threads = int(row["threads"])
        cfg = "Seq" if tipo == "sequencial" else f"{ranks}x{threads}"
        t_tot = float(row["tempo_total"])
        t_sim = float(row["tempo_sim"])
        t_com = float(row["tempo_comm"])
        t_cmp = max(0.0, t_sim - t_com)
        dados[(n_val, steps, tipo, cfg, ranks, threads)].append((t_tot, t_sim, t_com, t_cmp))

def media_std(vals):
    m = sum(vals) / len(vals)
    if len(vals) < 2:
        return m, 0.0
    var = sum((x - m) ** 2 for x in vals) / (len(vals) - 1)
    return m, math.sqrt(var)

ordem_configs = ["Seq", "1x1", "1x2", "1x4", "1x8", "2x1", "4x1", "8x1", "2x2", "2x4", "4x2"]
seq_ref = {}
resumo = []

for key, vals in dados.items():
    n_val, steps, tipo, cfg, ranks, threads = key
    tot_m, tot_s = media_std([v[0] for v in vals])
    sim_m, sim_s = media_std([v[1] for v in vals])
    com_m, _     = media_std([v[2] for v in vals])
    cmp_m, _     = media_std([v[3] for v in vals])
    if tipo == "sequencial":
        seq_ref[n_val] = (tot_m, sim_m)
    resumo.append({
        "N": n_val, "steps": steps, "tipo": tipo, "config": cfg,
        "ranks": ranks, "threads": threads, "workers": ranks * threads,
        "total_mean": tot_m, "total_std": tot_s,
        "sim_mean": sim_m, "sim_std": sim_s,
        "comm_mean": com_m, "comp_mean": cmp_m
    })

for r in resumo:
    seq_tot, seq_sim = seq_ref[r["N"]]
    r["speedup_sim"] = seq_sim / r["sim_mean"]
    r["speedup_total"] = seq_tot / r["total_mean"]
    r["eficiencia_sim"] = r["speedup_sim"] / r["workers"]
    r["pct_comm"] = (r["comm_mean"] / r["sim_mean"] * 100.0) if r["sim_mean"] > 0 else 0.0

resumo.sort(key=lambda x: (x["N"], ordem_configs.index(x["config"])))

with open("graficos/resumo.csv", "w", newline="") as f:
    campos = ["N", "steps", "tipo", "config", "ranks", "threads", "workers",
              "total_mean", "total_std", "sim_mean", "sim_std", "comm_mean", "comp_mean",
              "speedup_sim", "speedup_total", "eficiencia_sim", "pct_comm"]
    writer = csv.DictWriter(f, fieldnames=campos)
    writer.writeheader()
    writer.writerows(resumo)

instancias = sorted(seq_ref.keys())
plt.style.use("seaborn-v0_8-whitegrid")

# 1. Tempo de Simulacao
fig, axes = plt.subplots(1, len(instancias), figsize=(5.5 * len(instancias), 4.5))
if len(instancias) == 1:
    axes = [axes]

for ax, n_val in zip(axes, instancias):
    sub = [r for r in resumo if r["N"] == n_val]
    cfgs = [r["config"] for r in sub]
    sims = [r["sim_mean"] for r in sub]
    stds = [r["sim_std"] for r in sub]
    cores = ["#4a5568" if c == "Seq" else "#2b6cb0" for c in cfgs]
    ax.bar(cfgs, sims, yerr=stds, capsize=3, color=cores)
    ax.set_title(f"N = {n_val} corpos")
    ax.set_xlabel("Configuração (Ranks MPI × Threads OMP)")
    ax.set_ylabel("Tempo de Simulação (s)")
    ax.tick_params(axis="x", rotation=45)

plt.tight_layout()
plt.savefig("graficos/grafico1_tempo_simulacao.png", dpi=200)
plt.close()

# 2. Speedup
fig, ax = plt.subplots(figsize=(9, 5))
for n_val in instancias:
    sub = [r for r in resumo if r["N"] == n_val and r["config"] != "Seq"]
    ax.plot([r["config"] for r in sub], [r["speedup_sim"] for r in sub], marker="o", linewidth=2, label=f"N = {n_val}")

ax.axhline(1.0, color="gray", linestyle="--", linewidth=1, label="Baseline Sequencial (1.0x)")
ax.set_title("Speedup da Simulação por Configuração Híbrida (MPI × OpenMP)")
ax.set_xlabel("Configuração (Ranks MPI × Threads OMP)")
ax.set_ylabel("Speedup (T_seq / T_híbrido)")
ax.legend()
plt.tight_layout()
plt.savefig("graficos/grafico2_speedup.png", dpi=200)
plt.close()

# 3. Eficiencia
fig, ax = plt.subplots(figsize=(9, 5))
for n_val in instancias:
    sub = [r for r in resumo if r["N"] == n_val and r["config"] != "Seq"]
    ax.plot([r["config"] for r in sub], [r["eficiencia_sim"] * 100.0 for r in sub], marker="s", linewidth=2, label=f"N = {n_val}")

ax.axhline(100.0, color="gray", linestyle="--", linewidth=1, label="Eficiência Ideal (100%)")
ax.set_title("Eficiência Paralela (%) por Configuração Híbrida")
ax.set_xlabel("Configuração (Ranks MPI × Threads OMP)")
ax.set_ylabel("Eficiência (%)")
ax.legend()
plt.tight_layout()
plt.savefig("graficos/grafico3_eficiencia.png", dpi=200)
plt.close()

# 4. Computacao vs Comunicacao MPI
fig, axes = plt.subplots(1, len(instancias), figsize=(5.5 * len(instancias), 4.5))
if len(instancias) == 1:
    axes = [axes]

for ax, n_val in zip(axes, instancias):
    sub = [r for r in resumo if r["N"] == n_val and r["config"] != "Seq"]
    cfgs = [r["config"] for r in sub]
    comps = [r["comp_mean"] for r in sub]
    comms = [r["comm_mean"] for r in sub]
    ax.bar(cfgs, comps, label="Computação (O(N²))", color="#3182ce")
    ax.bar(cfgs, comms, bottom=comps, label="Comunicação MPI_Allgatherv", color="#e53e3e")
    ax.set_title(f"Computação vs. Comunicação (N = {n_val})")
    ax.set_xlabel("Configuração (Ranks MPI × Threads OMP)")
    ax.set_ylabel("Tempo (s)")
    ax.tick_params(axis="x", rotation=45)
    ax.legend()

plt.tight_layout()
plt.savefig("graficos/grafico4_comp_vs_comm.png", dpi=200)
plt.close()

print("Resumo e graficos gerados com sucesso em tp3/graficos/!")