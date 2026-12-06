#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

MODO="${1:-completo}"

echo "Compilando binarios..."
gcc -O2 gerador.c -o gerador
gcc -O2 sequencial.c -o sequencial -lm
mpicc -fopenmp -O2 paralelo.c -o paralelo -lm

mkdir -p instancias

if [[ "$MODO" == "--rapido" ]]; then
    echo ">>> MODO TESTE RELAMPAGO (1 repeticao, N=1000, 50 passos) <<<"
    INSTANCIAS=("1000 50 0.01 42")
    REPETICOES=1
else
    INSTANCIAS=(
        "1000 500 0.01 42"
        "5000 100 0.01 42"
        "10000 50 0.01 42"
    )
    REPETICOES=5
fi

for inst in "${INSTANCIAS[@]}"; do
    read -r N STEPS DT SEED <<< "$inst"
    ARQ="instancias/entrada_${N}_${STEPS}.txt"
    if [[ ! -f "$ARQ" ]]; then
        echo "Gerando $ARQ (N=$N, steps=$STEPS)..."
        ./gerador "$N" "$STEPS" "$DT" "$SEED" > "$ARQ"
    fi
done

CONFIGS=(
    "1 1"
    "1 2"
    "1 4"
    "1 8"
    "2 1"
    "4 1"
    "8 1"
    "2 2"
    "2 4"
    "4 2"
)

CSV="resultados.csv"
echo "instancia,N,steps,tipo,ranks,threads,repeticao,tempo_total,tempo_sim,tempo_comm" > "$CSV"

for rep in $(seq 1 "$REPETICOES"); do
    echo "=== Repeticao $rep / $REPETICOES ==="

    for inst in "${INSTANCIAS[@]}"; do
        read -r N STEPS DT SEED <<< "$inst"
        ARQ="instancias/entrada_${N}_${STEPS}.txt"

        # 1. Sequencial
        OUT_SEQ=$(./sequencial "$ARQ" no 2>&1 >/dev/null)
        T_TOT=$(echo "$OUT_SEQ" | awk '{print $3}')
        T_SIM=$(echo "$OUT_SEQ" | awk '{print $8}')
        echo "N_${N},${N},${STEPS},sequencial,1,1,${rep},${T_TOT},${T_SIM},0.000000" >> "$CSV"
        echo "  [N=$N] seq -> total=${T_TOT}s sim=${T_SIM}s"

        # 2. Hibrido (MPI + OpenMP)
        for cfg in "${CONFIGS[@]}"; do
            read -r RANKS THREADS <<< "$cfg"

            if [[ "$rep" -eq 1 && "$RANKS" -eq 2 && "$THREADS" -eq 2 ]]; then
                ./sequencial "$ARQ" > /tmp/tp3_seq.out 2>/dev/null
                mpirun --oversubscribe -np "$RANKS" --bind-to none ./paralelo "$ARQ" "$THREADS" > /tmp/tp3_par.out 2>/dev/null
                if ! diff -q /tmp/tp3_seq.out /tmp/tp3_par.out >/dev/null; then
                    echo "ERRO: Saida diverge entre sequencial e paralelo para N=$N!"
                    exit 1
                fi
                rm -f /tmp/tp3_seq.out /tmp/tp3_par.out
                echo "  [Validacao OK] Saidas identicas para N=$N (2x2)"
            fi

            OUT_PAR=$(mpirun --oversubscribe -np "$RANKS" --bind-to none ./paralelo "$ARQ" "$THREADS" no 2>&1 >/dev/null)
            P_TOT=$(echo "$OUT_PAR" | sed -n 's/.*total=\([0-9.]*\).*/\1/p')
            P_SIM=$(echo "$OUT_PAR" | sed -n 's/.*sim=\([0-9.]*\).*/\1/p')
            P_COM=$(echo "$OUT_PAR" | sed -n 's/.*comm=\([0-9.]*\).*/\1/p')

            echo "N_${N},${N},${STEPS},hibrido,${RANKS},${THREADS},${rep},${P_TOT},${P_SIM},${P_COM}" >> "$CSV"
            echo "  [N=$N] ${RANKS}x${THREADS} -> total=${P_TOT}s sim=${P_SIM}s comm=${P_COM}s"
        done
    done
done

echo "Concluido! Resultados salvos em tp3/$CSV"