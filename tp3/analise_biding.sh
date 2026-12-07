
#!/usr/bin/env bash
# Analise secundaria do efeito de binding no MPI + OpenMP.
#
# Compara:
#   P=4, T=1
#   P=2, T=2
#   P=1, T=4
#
# Para cada configuracao:
#   - Sem binding: --bind-to none
#   - Com binding: --bind-to core
#
# Registra o mapeamento com --report-bindings.
#
# Uso:
#   chmod +x analisa_binding.sh
#   ./analisa_binding.sh
#
# Variaveis opcionais:
#   NS="8000 12000"
#   REPS=5
#   STEPS=20
#   DT=0.01
#   BASE=resultados_final
#   SAIDA=resultados_binding
#   COMPILAR=1

set -euo pipefail

NS="${NS:-8000 12000}"
REPS="${REPS:-5}"
STEPS="${STEPS:-20}"
DT="${DT:-0.01}"

BASE="${BASE:-resultados_final}"
SAIDA="${SAIDA:-resultados_binding}"

COMPILAR="${COMPILAR:-1}"
PAR_SRC="${PAR_SRC:-paralelo.c}"

BIN_PAR="$BASE/bin/paralelo"

# Configuracoes com exatamente quatro workers.
CONFIGS=("4 1" "2 2" "1 4")
BINDINGS=("none" "core")

mkdir -p "$BASE/bin" "$SAIDA/logs"

# Verifica a quantidade de nucleos fisicos.
NUCLEOS_FISICOS="$(
    lscpu -p=CORE,SOCKET |
    awk -F, '!/^#/ {print $1 "," $2}' |
    sort -u |
    wc -l
)"

echo "Nucleos fisicos: $NUCLEOS_FISICOS"

if [ "$NUCLEOS_FISICOS" -lt 4 ]; then
    echo "Erro: sao necessarios pelo menos 4 nucleos fisicos."
    exit 1
fi

# Compilacao opcional.
if [ "$COMPILAR" = "1" ]; then
    echo "Compilando..."
    mpicc -O2 -fopenmp -o "$BIN_PAR" "$PAR_SRC" -lm
fi

if [ ! -x "$BIN_PAR" ]; then
    echo "Erro: binario nao encontrado: $BIN_PAR"
    exit 1
fi

CSV="$SAIDA/brutos_binding.csv"

echo "binding,N,P,T,rep,total,comm,espera,log" > "$CSV"

# Gera a mesma entrada utilizada nos experimentos originais.
gera_entrada() {
    local N="$1"
    local ARQ="$2"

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
    }' > "$ARQ"
}

executa() {
    local N="$1"
    local P="$2"
    local T="$3"
    local BIND="$4"
    local REP="$5"

    local ENTRADA="$BASE/entrada_${N}.txt"
    local LOG="$SAIDA/logs/${BIND}_N${N}_P${P}_T${T}_rep${REP}.log"

    echo "Executando N=$N P=$P T=$T binding=$BIND rep=$REP"

    # O mapeamento PE=T e mantido nas duas condicoes.
    # A unica diferenca e o binding dos processos MPI.
    OMP_NUM_THREADS="$T" \
    OMP_DYNAMIC=FALSE \
    OMP_PROC_BIND=close \
    OMP_PLACES=cores \
    OMP_DISPLAY_AFFINITY=TRUE \
    mpirun \
        --map-by "slot:PE=$T" \
        --bind-to "$BIND" \
        --report-bindings \
        -np "$P" \
        "$BIN_PAR" "$ENTRADA" "$T" no \
        > "$LOG" 2>&1

    local LINHA
    LINHA="$(grep '^N=' "$LOG" | tail -n 1 || true)"

    if [ -z "$LINHA" ]; then
        echo "Erro na execucao. Consulte: $LOG"
        return 1
    fi

    local TOTAL COMM ESPERA
    TOTAL="$(sed -E 's/.*total=([0-9.]+).*/\1/'  <<< "$LINHA")"
    COMM="$(sed -E 's/.*comm=([0-9.]+).*/\1/'    <<< "$LINHA")"
    ESPERA="$(sed -E 's/.*espera=([0-9.]+).*/\1/' <<< "$LINHA")"

    if [[ ! "$TOTAL" =~ ^[0-9]+([.][0-9]+)?$ ]] ||
       [[ ! "$COMM" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
        echo "Erro ao interpretar tempos: $LINHA"
        return 1
    fi

    echo "$BIND,$N,$P,$T,$REP,$TOTAL,$COMM,$ESPERA,$LOG" >> "$CSV"
    echo "  total=$TOTAL comm=$COMM espera=$ESPERA"
}

# Experimentos.
for N in $NS; do

    ENTRADA="$BASE/entrada_${N}.txt"

    if [ ! -f "$ENTRADA" ]; then
        echo "Gerando entrada N=$N..."
        gera_entrada "$N" "$ENTRADA"
    fi

    for CONFIG in "${CONFIGS[@]}"; do

        read -r P T <<< "$CONFIG"

        for BIND in "${BINDINGS[@]}"; do

            for REP in $(seq 1 "$REPS"); do
                executa "$N" "$P" "$T" "$BIND" "$REP"
            done

        done
    done
done

echo
echo "Experimentos finalizados."
echo "CSV: $CSV"
echo "Logs: $SAIDA/logs/"
