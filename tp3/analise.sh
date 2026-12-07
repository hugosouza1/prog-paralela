#!/usr/bin/env bash
# Compila e executa o N-corpos sequencial e o MPI+OpenMP, gerando resultados/brutos.csv.
# A versão sequencial (sequencial.c) é a referência do speedup. Ela é executada
# para cada N, e as linhas dela têm versao=seq.
#
# Uso (na pasta onde estão paralelo.c e sequencial.c):
#   ./roda_experimentos.sh
#   NS="1000 5000 20000" PROCS="1 2 4" THREADS="1 2 4" STEPS=20 REPS=5 ./roda_experimentos.sh
#
# Variáveis (todas opcionais):
#   NS, PROCS, THREADS  listas separadas por espaço
#   STEPS, DT           fixos em todas as execuções
#   REPS                repetições por configuração paralela (padrão 5)
#   REPS_SEQ            repetições do sequencial (padrão = REPS)
#   WARMUP=1            faz uma execução descartada antes de cada configuração
#   OVERSUB=1           permite P*T maior que o número de núcleos lógicos
#   COMPILAR=0          não recompila (usa os binários já em SAIDA/bin)
#   PAR_SRC, SEQ_SRC    caminhos dos fontes (padrão paralelo.c e sequencial.c)
#   SAIDA               diretório de saída (padrão resultados)

set -euo pipefail

NS="${NS:-1000 2000 5000 10000 15000 20000}"
PROCS="${PROCS:-1 2 4}"
THREADS="${THREADS:-1 2 4 8}"
STEPS="${STEPS:-20}"
DT="${DT:-0.01}"
REPS="${REPS:-10}"
REPS_SEQ="${REPS_SEQ:-$REPS}"
WARMUP="${WARMUP:-1}"
OVERSUB="${OVERSUB:-1}"
COMPILAR="${COMPILAR:-1}"
PAR_SRC="${PAR_SRC:-paralelo.c}"
SEQ_SRC="${SEQ_SRC:-sequencial.c}"
SAIDA="${SAIDA:-resultados}"
NUCLEOS="$(nproc)"

mkdir -p "$SAIDA/bin"
BIN_PAR="$SAIDA/bin/paralelo"
BIN_SEQ="$SAIDA/bin/sequencial"

if [ "$COMPILAR" = "1" ]; then
    echo "Compilando..."
    mpicc -O2 -fopenmp -o "$BIN_PAR" "$PAR_SRC" -lm
    gcc   -O2          -o "$BIN_SEQ" "$SEQ_SRC" -lm
fi

CSV="$SAIDA/brutos.csv"
echo "versao,N,P,T,rep,total,comm" > "$CSV"

gera_entrada() {  # $1=N  $2=arquivo
    awk -v n="$1" -v steps="$STEPS" -v dt="$DT" 'BEGIN {
        srand(42);
        printf "%d %d %s\n", n, steps, dt;
        for (i = 0; i < n; i++)
            printf "%.6e %.6e %.6e %.6e %.6e\n",
                1e9 + rand() * (1e12 - 1e9),
                (rand() * 2 - 1) * 1e3, (rand() * 2 - 1) * 1e3,
                (rand() * 2 - 1),       (rand() * 2 - 1);
    }' > "$2"
}

executa_seq() {  # $1=entrada -> imprime "total,comm"
    local linha
    linha="$("$BIN_SEQ" "$1" no 2>&1 >/dev/null | grep '^Tempo total')"
    echo "$(sed -E 's/.*Tempo total: ([0-9.]+).*/\1/' <<< "$linha"),0"
}

executa_par() {  # $1=entrada $2=P $3=T -> imprime "total,comm"
    local linha
    linha="$(OMP_NUM_THREADS="$3" OMP_PROC_BIND=close OMP_PLACES=cores \
        mpirun --bind-to none -np "$2" "$BIN_PAR" "$1" "$3" no 2>&1 >/dev/null | grep '^N=')"
    echo "$(sed -E 's/.*total=([0-9.]+).*/\1/' <<< "$linha"),$(sed -E 's/.*comm=([0-9.]+).*/\1/' <<< "$linha")"
}

roda_seq() {  # $1=N
    local N="$1" ENTRADA="$SAIDA/entrada_${1}.txt" REP R
    if [ "$WARMUP" = "1" ]; then
        executa_seq "$ENTRADA" > /dev/null
    fi
    for REP in $(seq 1 "$REPS_SEQ"); do
        R="$(executa_seq "$ENTRADA")"
        echo "seq,$N,1,1,$REP,$R" >> "$CSV"
        echo "seq N=$N rep=$REP -> $R"
    done
}

roda_par() {  # $1=N $2=P $3=T
    local N="$1" P="$2" T="$3" ENTRADA="$SAIDA/entrada_${1}.txt" REP R
    if [ $((P * T)) -gt "$NUCLEOS" ] && [ "$OVERSUB" != "1" ]; then
        echo "pulando P=$P T=$T (P*T=$((P * T)) > $NUCLEOS nucleos)"
        return 0
    fi
    if [ "$WARMUP" = "1" ]; then
        executa_par "$ENTRADA" "$P" "$T" > /dev/null
    fi
    for REP in $(seq 1 "$REPS"); do
        R="$(executa_par "$ENTRADA" "$P" "$T")"
        echo "par,$N,$P,$T,$REP,$R" >> "$CSV"
        echo "par N=$N P=$P T=$T rep=$REP -> $R"
    done
}

for N in $NS; do
    gera_entrada "$N" "$SAIDA/entrada_${N}.txt"
    roda_seq "$N"
    for P in $PROCS; do
        for T in $THREADS; do
            roda_par "$N" "$P" "$T"
        done
    done
done

echo "Pronto: $CSV"
