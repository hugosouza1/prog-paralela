#define _XOPEN_SOURCE 600
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>
#include <string.h>

#define G 6.67430e-11
#define EPS2 1e-9

int leitura(const char *nome_arquivo, int *N, int *N_STEPS, double *dt,
            double **m, double **x, double **y, double **vx, double **vy) {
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

    *m  = (double *)malloc((*N) * sizeof(double));
    *x  = (double *)malloc((*N) * sizeof(double));
    *y  = (double *)malloc((*N) * sizeof(double));
    *vx = (double *)malloc((*N) * sizeof(double));
    *vy = (double *)malloc((*N) * sizeof(double));

    if (!(*m) || !(*x) || !(*y) || !(*vx) || !(*vy)) {
        perror("Erro ao alocar vetores de corpos");
        fclose(arquivo);
        return 0;
    }

    for (int i = 0; i < *N; ++i) {
        if (fscanf(arquivo, "%lf %lf %lf %lf %lf",
                   &(*m)[i], &(*x)[i], &(*y)[i], &(*vx)[i], &(*vy)[i]) != 5) {
            fprintf(stderr, "Erro ao ler dados do corpo %d.\n", i + 1);
            fclose(arquivo);
            return 0;
        }
    }

    fclose(arquivo);
    return 1;
}

// Calcula a aceleracao resultante (ax, ay) sobre cada corpo i devido a todos j != i
void calculaAceleracoes(int N, const double *m, const double *x, const double *y,
                        double *ax, double *ay) {
    for (int i = 0; i < N; ++i) {
        double ax_i = 0.0;
        double ay_i = 0.0;
        double xi = x[i];
        double yi = y[i];

        for (int j = 0; j < N; ++j) {
            if (i == j) continue;

            double dx = x[j] - xi;
            double dy = y[j] - yi;
            double dist2 = dx * dx + dy * dy + EPS2;
            double invDist = 1.0 / sqrt(dist2);
            double invDist3 = invDist * invDist * invDist;
            double fator = G * m[j] * invDist3;

            ax_i += fator * dx;
            ay_i += fator * dy;
        }

        ax[i] = ax_i;
        ay[i] = ay_i;
    }
}

// Atualiza velocidades e posicoes (Integracao de Euler Simpletico)
void atualizaCorpos(int N, double dt, const double *ax, const double *ay,
                    double *x, double *y, double *vx, double *vy) {
    for (int i = 0; i < N; ++i) {
        vx[i] += ax[i] * dt;
        vy[i] += ay[i] * dt;
        x[i]  += vx[i] * dt;
        y[i]  += vy[i] * dt;
    }
}

void simula(int N, int N_STEPS, double dt, const double *m,
            double *x, double *y, double *vx, double *vy,
            double *ax, double *ay) {
    for (int step = 0; step < N_STEPS; ++step) {
        calculaAceleracoes(N, m, x, y, ax, ay);
        atualizaCorpos(N, dt, ax, ay, x, y, vx, vy);
    }
}

void imprimeResultado(int N, int N_STEPS, double dt,
                      const double *m, const double *x, const double *y,
                      const double *vx, const double *vy) {
    printf("%d\n%d\n%.10e\n", N, N_STEPS, dt);
    for (int i = 0; i < N; ++i) {
        printf("%.10e %.10e %.10e %.10e %.10e\n", m[i], x[i], y[i], vx[i], vy[i]);
    }
}

int main(int argc, char *argv[]) {
    struct timespec inicio_total, fim_total;
    struct timespec inicio_simulacao, fim_simulacao;

    clock_gettime(CLOCK_MONOTONIC, &inicio_total);

    if (argc < 2) {
        fprintf(stderr, "Uso: %s <arquivo_entrada> [no (desabilita saida)]\n", argv[0]);
        return EXIT_FAILURE;
    }

    int imprimir = !(argc > 2 && strcmp(argv[2], "no") == 0);

    int N, N_STEPS;
    double dt;
    double *m = NULL, *x = NULL, *y = NULL, *vx = NULL, *vy = NULL;

    if (!leitura(argv[1], &N, &N_STEPS, &dt, &m, &x, &y, &vx, &vy)) {
        free(m); free(x); free(y); free(vx); free(vy);
        return EXIT_FAILURE;
    }

    double *ax = (double *)malloc(N * sizeof(double));
    double *ay = (double *)malloc(N * sizeof(double));
    if (!ax || !ay) {
        perror("Erro ao alocar vetores de aceleracao");
        free(m); free(x); free(y); free(vx); free(vy); free(ax); free(ay);
        return EXIT_FAILURE;
    }

    clock_gettime(CLOCK_MONOTONIC, &inicio_simulacao);

    simula(N, N_STEPS, dt, m, x, y, vx, vy, ax, ay);

    clock_gettime(CLOCK_MONOTONIC, &fim_simulacao);

    if (imprimir) {
        imprimeResultado(N, N_STEPS, dt, m, x, y, vx, vy);
    }

    free(m); free(x); free(y); free(vx); free(vy); free(ax); free(ay);

    clock_gettime(CLOCK_MONOTONIC, &fim_total);

    double tempo_simulacao = (fim_simulacao.tv_sec - inicio_simulacao.tv_sec) +
                             (fim_simulacao.tv_nsec - inicio_simulacao.tv_nsec) / 1e9;
    double tempo_total = (fim_total.tv_sec - inicio_total.tv_sec) +
                         (fim_total.tv_nsec - inicio_total.tv_nsec) / 1e9;

    fprintf(stderr, "Tempo de execução: %.6f segundos\n", tempo_total);
    fprintf(stderr, "Tempo de simulacao: %.6f segundos\n", tempo_simulacao);

    return EXIT_SUCCESS;
}