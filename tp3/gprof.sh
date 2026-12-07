
#!/usr/bin/env bash
set -euo pipefail

# Experimento sequencial com profiling via gprof.
# Utiliza exatamente as mesmas entradas do experimento paralelo.
#
# Uso:
#   ./roda_gprof.sh
#
# Parâmetros opcionais:
#   NS="1000 2000 5000"
#   STEPS=20
#   DT=0.01
#   REPS=5
#   SEQ_SRC=sequencial.c
#   SAIDA=resultados_gprof

NS="${NS:-1000 2000 5000 10000 15000 20000}"
STEPS="${STEPS:-20}"
DT="${DT:-0.01}"
REPS="${REPS:-5}"

SEQ_SRC="${SEQ_SRC:-sequencial.c}"
SAIDA="${SAIDA:-resultados_gprof}"

# Resolve caminhos absolutos
if [[ "$SEQ_SRC" != /* ]]; then
    SEQ_SRC="$(pwd)/$SEQ_SRC"
fi

mkdir -p "$SAIDA"
SAIDA="$(cd "$SAIDA" && pwd)"

BIN="$SAIDA/bin/sequencial"
ENTRADAS="$SAIDA/entradas"
PERFIS="$SAIDA/perfis"

mkdir -p "$SAIDA/bin" "$ENTRADAS" "$PERFIS"

# Compilação com suporte ao gprof
echo "Compilando versão sequencial com gprof..."

gcc -O2 -pg -fno-inline -o "$BIN" "$SEQ_SRC" -lm

# Gera entradas idênticas às do experimento paralelo
gera_entrada() {
    local N="$1"
    local ARQUIVO="$ENTRADAS/entrada_${N}.txt"

    awk -v n="$N" -v steps="$STEPS" -v dt="$DT" 'BEGIN {
        srand(42);
        printf "%d %d %s\n", n, steps, dt;

        for (i = 0; i < n; i++)
            printf "%.6e %.6e %.6e %.6e %.6e\n",
                1e9 + rand() * (1e12 - 1e9),
                (rand() * 2 - 1) * 1e3,
                (rand() * 2 - 1) * 1e3,
                (rand() * 2 - 1),
                (rand() * 2 - 1);
    }' > "$ARQUIVO"
}

# Executa uma configuração
roda_experimento() {
    local N="$1"
    local REP="$2"

    local DIR="$PERFIS/N${N}_rep${REP}"
    local ENTRADA="$ENTRADAS/entrada_${N}.txt"

    mkdir -p "$DIR"

    echo "Executando N=$N repetição=$REP..."

    (
        cd "$DIR"

        rm -f gmon.out

        "$BIN" "$ENTRADA" no > /dev/null 2>&1

        if [[ ! -f gmon.out ]]; then
            echo "Erro: gmon.out não foi gerado para N=$N rep=$REP"
            exit 1
        fi

        gprof -b "$BIN" gmon.out > relatorio.txt
    )

    echo "Perfil salvo: $DIR/relatorio.txt"
}

# Executa todos os tamanhos e repetições
for N in $NS; do

    echo ""
    echo "======================================"
    echo "N=$N"
    echo "======================================"

    gera_entrada "$N"

    for REP in $(seq 1 "$REPS"); do
        roda_experimento "$N" "$REP"
    done

done

# Extrai os dados dos relatórios
echo ""
echo "Extraindo resultados do gprof..."

python3 - "$PERFIS" "$SAIDA" <<'PY'
import csv
import re
import sys
from pathlib import Path
from collections import defaultdict

perfis = Path(sys.argv[1])
saida = Path(sys.argv[2])

padrao = re.compile(
    r'^\s*([\d.]+)\s+'
    r'([\d.]+)\s+'
    r'([\d.]+)\s+'
    r'(\d+|-)\s+'
    r'([\d.]+|-)\s+'
    r'([\d.]+|-)\s+'
    r'(.+?)\s*$'
)

resultados = []

for relatorio in sorted(perfis.glob("N*_rep*/relatorio.txt")):

    match = re.search(r'N(\d+)_rep(\d+)', str(relatorio.parent))

    if not match:
        continue

    N = int(match.group(1))
    rep = int(match.group(2))

    with open(relatorio, encoding="utf-8", errors="replace") as arquivo:

        for linha in arquivo:

            m = padrao.match(linha)

            if not m:
                continue

            percentual, acumulado, proprio, chamadas, \
                ms_proprio, ms_total, funcao = m.groups()

            resultados.append({
                "N": N,
                "rep": rep,
                "funcao": funcao.strip(),
                "percentual": float(percentual),
                "tempo_acumulado": float(acumulado),
                "tempo_proprio": float(proprio),
                "chamadas": int(chamadas) if chamadas != "-" else 0,
                "ms_por_chamada": float(ms_proprio)
                    if ms_proprio != "-" else 0,
                "ms_total_por_chamada": float(ms_total)
                    if ms_total != "-" else 0
            })

# CSV com resultados individuais
campos = [
    "N", "rep", "funcao", "percentual",
    "tempo_acumulado", "tempo_proprio",
    "chamadas", "ms_por_chamada",
    "ms_total_por_chamada"
]

with open(saida / "brutos.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=campos)
    writer.writeheader()
    writer.writerows(resultados)

# CSV com médias por tamanho e função
grupos = defaultdict(list)

for r in resultados:
    grupos[(r["N"], r["funcao"])].append(r)

campos_resumo = [
    "N", "funcao", "tempo_proprio_medio",
    "tempo_acumulado_medio", "percentual_medio",
    "chamadas_media"
]

with open(saida / "resumo.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=campos_resumo)
    writer.writeheader()

    for (N, funcao), valores in sorted(grupos.items()):

        quantidade = len(valores)

        writer.writerow({
            "N": N,
            "funcao": funcao,
            "tempo_proprio_medio":
                sum(v["tempo_proprio"] for v in valores) / quantidade,
            "tempo_acumulado_medio":
                sum(v["tempo_acumulado"] for v in valores) / quantidade,
            "percentual_medio":
                sum(v["percentual"] for v in valores) / quantidade,
            "chamadas_media":
                sum(v["chamadas"] for v in valores) / quantidade
        })

print(f"Resultados individuais: {saida / 'brutos.csv'}")
print(f"Resumo: {saida / 'resumo.csv'}")
PY

echo ""
echo "======================================"
echo "Experimentos concluídos!"
echo "Resultados em: $SAIDA"
echo "======================================"
    