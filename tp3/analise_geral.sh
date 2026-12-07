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

# NS="${NS:-1000 2000 5000 10000 15000 20000}"
# NS="${NS:-4000 8000 12000 16000 20000 24000}"
# NS="${NS:-2000 5000 8000 12000 16000 20000}"
NS="${NS:-12000 5000 2000 16000 8000 20000}"
PROCS="${PROCS:-1 2 4}"
THREADS="${THREADS:-1 2 4 8}"
STEPS="${STEPS:-20}"
DT="${DT:-0.01}"
REPS="${REPS:-5}"
REPS_SEQ="${REPS_SEQ:-$REPS}"
WARMUP="${WARMUP:-0}"
OVERSUB="${OVERSUB:-1}"
COMPILAR="${COMPILAR:-1}"
PAR_SRC="${PAR_SRC:-paralelo.c}"
SEQ_SRC="${SEQ_SRC:-sequencial.c}"
SAIDA="${SAIDA:-resultados_glorioso}"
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
# cabeçalho do CSV
echo "versao,N,P,T,rep,total,comm,espera" > "$CSV"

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

executa_seq() {  # $1=entrada -> imprime "total,comm,espera"
    local linha
    linha="$("$BIN_SEQ" "$1" no 2>&1 >/dev/null | grep '^Tempo total')"
    echo "$(sed -E 's/.*Tempo total: ([0-9.]+).*/\1/' <<< "$linha"),0,0"
}


executa_par() {  # $1=entrada $2=P $3=T -> imprime "total,comm,espera"
    local linha
    linha="$(OMP_NUM_THREADS="$3" OMP_PROC_BIND=close OMP_PLACES=cores \
        mpirun --bind-to none -np "$2" "$BIN_PAR" "$1" "$3" no 2>&1 >/dev/null | grep '^N=')"
    echo "$(sed -E 's/.*total=([0-9.]+).*/\1/' <<< "$linha"),$(sed -E 's/.*comm=([0-9.]+).*/\1/' <<< "$linha"),$(sed -E 's/.*espera=([0-9.]+).*/\1/' <<< "$linha")"
}


config_valida() {  # $1=P $2=T
    [ $(($1 * $2)) -le "$NUCLEOS" ] || [ "$OVERSUB" = "1" ]
}

uma_seq() {  # $1=N $2=rep
    local R
    R="$(executa_seq "$SAIDA/entrada_${1}.txt")"
    echo "seq,$1,1,1,$2,$R" >> "$CSV"
    echo "seq N=$1 rep=$2 -> $R"
}

uma_par() {  # $1=N $2=P $3=T $4=rep
    local R
    R="$(executa_par "$SAIDA/entrada_${1}.txt" "$2" "$3")"
    echo "par,$1,$2,$3,$4,$R" >> "$CSV"
    echo "par N=$1 P=$2 T=$3 rep=$4 -> $R"
}

aquece() {  # $1=N  (uma execução descartada de cada configuração)
    local ENTRADA="$SAIDA/entrada_${1}.txt" P T
    executa_seq "$ENTRADA" > /dev/null
    for P in $PROCS; do
        for T in $THREADS; do
            if config_valida "$P" "$T"; then
                executa_par "$ENTRADA" "$P" "$T" > /dev/null
            else
                echo "pulando P=$P T=$T (P*T=$((P * T)) > $NUCLEOS nucleos)"
            fi
        done
    done
}

MAX_REPS=$(( REPS > REPS_SEQ ? REPS : REPS_SEQ ))

for N in $NS; do
    gera_entrada "$N" "$SAIDA/entrada_${N}.txt"
    [ "$WARMUP" = "1" ] && aquece "$N"

    for REP in $(seq 1 "$MAX_REPS"); do
        [ "$REP" -le "$REPS_SEQ" ] && uma_seq "$N" "$REP"
        for P in $PROCS; do
            for T in $THREADS; do
                if [ "$REP" -le "$REPS" ] && config_valida "$P" "$T"; then
                    uma_par "$N" "$P" "$T" "$REP"
                fi
            done
        done
    done
done

echo "Pronto: $CSV"