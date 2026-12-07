#define _XOPEN_SOURCE 600
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <mpi.h>
#include <omp.h>

#define G 6.67430e-11
#define EPS2 1e-9

typedef struct {
    double massa;
    double posicao_x;
    double posicao_y;
    double velocidade_x;
    double velocidade_y;
    double aceleracao_x;
    double aceleracao_y;
} Particula;

typedef struct {
    int inicio;
    int fim;
    int segmento;
} Particao;

int leitura(const char *nome_arquivo, int *N, int *N_STEPS, double *dt, Particula **corpos) {
    FILE *arquivo = fopen(nome_arquivo, "r");
    if (arquivo == NULL) {
        fprintf(stderr, "Erro ao abrir o arquivo: %s\n", nome_arquivo);
        return 0;
    }

    if (fscanf(arquivo, "%d %d %lf", N, N_STEPS, dt) != 3) {
        fprintf(stderr, "Erro na leitura do cabecalho.\n");
        fclose(arquivo);
        return 0;
    }

    if (*N <= 0 || *N_STEPS < 0 || *dt <= 0.0) {
        fprintf(stderr, "Parametros invalidos na entrada.\n");
        fclose(arquivo);
        return 0;
    }

    *corpos = (Particula *)malloc((size_t)(*N) * sizeof(Particula));
    if (!*corpos) {
        perror("Erro ao alocar vetores de corpos");
        fclose(arquivo);
        return 0;
    }

    for (int i = 0; i < *N; ++i) {
        Particula *p = &(*corpos)[i];
        if (fscanf(arquivo, "%lf %lf %lf %lf %lf", &p->massa, &p->posicao_x, &p->posicao_y,
                   &p->velocidade_x, &p->velocidade_y) != 5) {
            fprintf(stderr, "Erro ao ler dados do corpo %d.\n", i + 1);
            fclose(arquivo);
            return 0;
        }
    }

    fclose(arquivo);
    return 1;
}

void calculaAceleracoes(int N, Particula *corpos, const Particao *trecho) {
    #pragma omp for schedule(static)
    for (int i = trecho->inicio; i < trecho->fim; ++i){
        double ax_i = 0.0;
        double ay_i = 0.0;
        double xi = corpos[i].posicao_x;
        double yi = corpos[i].posicao_y;

        for (int j = 0; j < N; ++j){
            if (i == j) continue;

            double dx = corpos[j].posicao_x - xi;
            double dy = corpos[j].posicao_y - yi;
            double D = sqrt(dx * dx + dy * dy + EPS2);

            double aceleracao = G * corpos[j].massa / (D * D);

            ax_i += aceleracao * (dx / D);
            ay_i += aceleracao * (dy / D);
        }

        corpos[i].aceleracao_x = ax_i;
        corpos[i].aceleracao_y = ay_i;
    }
}

void atualizaCorpos(double dt, Particula *corpos, const Particao *trecho) {
    #pragma omp for schedule(static)
    for (int i = trecho->inicio; i < trecho->fim; ++i) {
        corpos[i].velocidade_x += corpos[i].aceleracao_x * dt;
        corpos[i].velocidade_y += corpos[i].aceleracao_y * dt;
        corpos[i].posicao_x    += corpos[i].velocidade_x * dt;
        corpos[i].posicao_y    += corpos[i].velocidade_y * dt;
    }
}

/* tempo_comm   : tempo dentro do MPI_Allgatherv (transferencia real)
 * tempo_espera : tempo no MPI_Barrier antes do Allgatherv (desbalanceamento) */
void simula(int N, int N_STEPS, double dt, Particula *corpos, const Particao *trecho,
            int *counts, int *displs, MPI_Datatype tp,
            double *tempo_comm, double *tempo_espera) {
    double comm_acc = *tempo_comm;
    double espera_acc = *tempo_espera;

    #pragma omp parallel
    {
        for (int step = 0; step < N_STEPS; ++step) {
            calculaAceleracoes(N, corpos, trecho);
            atualizaCorpos(dt, corpos, trecho);

            #pragma omp master
            {
                double tb = MPI_Wtime();
                MPI_Barrier(MPI_COMM_WORLD);   /* absorve a espera pelo rank mais lento */
                double tc0 = MPI_Wtime();
                MPI_Allgatherv(MPI_IN_PLACE, 0, MPI_DATATYPE_NULL, corpos, counts, displs, tp, MPI_COMM_WORLD);
                double tc1 = MPI_Wtime();
                espera_acc += tc0 - tb;
                comm_acc   += tc1 - tc0;
            }
            #pragma omp barrier
        }
    }

    *tempo_comm = comm_acc;
    *tempo_espera = espera_acc;
}

void imprimeResultado(int N, int N_STEPS, double dt, const Particula *corpos) {
    printf("ENTREI\n");
    FILE *arquivo = fopen("corpos.txt", "w");
    if(arquivo == NULL) {
        return;
    }

    fprintf(arquivo, "%d\n%d\n%.10e\n", N, N_STEPS, dt);
    for (int i = 0; i < N; ++i) {
        fprintf(arquivo, "%.10e %.10e %.10e %.10e %.10e\n",
                corpos[i].massa, corpos[i].posicao_x, corpos[i].posicao_y,
                corpos[i].velocidade_x, corpos[i].velocidade_y);
    }
}

int main(int argc, char *argv[]) {
    int provided;
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
    MPI_Barrier(MPI_COMM_WORLD);
    double t0_total = MPI_Wtime();

    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    if (provided < MPI_THREAD_FUNNELED) {
        if (rank == 0) fprintf(stderr, "MPI sem suporte a threads (FUNNELED).\n");
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    if (argc < 3) {
        if (rank == 0) fprintf(stderr, "Uso: %s <arquivo_entrada> <threads> [no]\n", argv[0]);
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    int openmpMaxThreads = atoi(argv[2]);
    int imprimir = !(argc > 3 && strcmp(argv[3], "no") == 0);

    if (openmpMaxThreads <= 0) {
        if (rank == 0) fprintf(stderr, "Quantidade de threads invalida.\n");
        MPI_Abort(MPI_COMM_WORLD, 1);
    }

    omp_set_dynamic(0);
    omp_set_num_threads(openmpMaxThreads);

    int N = 0, N_STEPS = 0;
    double dt = 0.0;
    Particula *corpos = NULL;

    if (rank == 0) {
        if (!leitura(argv[1], &N, &N_STEPS, &dt, &corpos)) {
            free(corpos);
            MPI_Abort(MPI_COMM_WORLD, 1);
        }
    }

    double local_comm = 0.0;
    double local_espera = 0.0;
    double tb0 = MPI_Wtime();
    MPI_Bcast(&N, 1, MPI_INT, 0, MPI_COMM_WORLD);
    MPI_Bcast(&N_STEPS, 1, MPI_INT, 0, MPI_COMM_WORLD);
    MPI_Bcast(&dt, 1, MPI_DOUBLE, 0, MPI_COMM_WORLD);
    local_comm += MPI_Wtime() - tb0;

    if (rank != 0) {
        corpos = (Particula *)malloc((size_t)N * sizeof(Particula));
        if (!corpos) {
            perror("Erro ao alocar vetores de corpos nos ranks secundarios");
            MPI_Abort(MPI_COMM_WORLD, 1);
        }
    }

    MPI_Datatype tp;
    MPI_Type_contiguous((int)sizeof(Particula), MPI_BYTE, &tp);
    MPI_Type_commit(&tp);

    double tb_corpos0 = MPI_Wtime();
    MPI_Bcast(corpos, N, tp, 0, MPI_COMM_WORLD);
    local_comm += MPI_Wtime() - tb_corpos0;

    int base = N / size;
    int resto = N % size;

    int *counts = (int *)malloc((size_t)size * sizeof(int));
    int *displs = (int *)malloc((size_t)size * sizeof(int));
    for (int r = 0; r < size; ++r) {
        counts[r] = base + (r < resto ? 1 : 0);
        displs[r] = r * base + (r < resto ? r : resto);
    }

    Particao trecho;
    trecho.inicio   = displs[rank];
    trecho.segmento = counts[rank];
    trecho.fim      = trecho.inicio + trecho.segmento;

    MPI_Barrier(MPI_COMM_WORLD);

    simula(N, N_STEPS, dt, corpos, &trecho, counts, displs, tp, &local_comm, &local_espera);

    if (rank == 0 && imprimir) {
        imprimeResultado(N, N_STEPS, dt, corpos);
    }

    MPI_Type_free(&tp);
    free(counts);
    free(displs);
    free(corpos);

    double local_total = MPI_Wtime() - t0_total;
    double max_total = 0.0;
    double max_comm = 0.0;
    double max_espera = 0.0;
    MPI_Reduce(&local_total,  &max_total,  1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    MPI_Reduce(&local_comm,   &max_comm,   1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
    MPI_Reduce(&local_espera, &max_espera, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);

    if (rank == 0) {
        fprintf(stderr, "N=%d ranks=%d threads=%d total=%.6f comm=%.6f espera=%.6f\n",
                N, size, openmpMaxThreads, max_total, max_comm, max_espera);
    }

    MPI_Finalize();
    return EXIT_SUCCESS;
}