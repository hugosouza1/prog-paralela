#define _XOPEN_SOURCE 600
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <time.h>
#include <string.h>

#define G 6.67430e-11
#define EPS2 1e-9


typedef struct{
    double massa;
    
    double posicao_x;
    double posicao_y;

    double velocidade_x;
    double velocidade_y;

    double aceleracao_x;
    double aceleracao_y;
} Particula;


int leitura(const char *nome_arquivo, int *N, int *N_STEPS, double *dt,  Particula **corpos){
    FILE *arquivo = fopen(nome_arquivo, "r");
    if (arquivo == NULL){
        fprintf(stderr, "Erro ao abrir o arquivo: %s\n", nome_arquivo);
        return 0;
    }

    if (fscanf(arquivo, "%d %d %lf", N, N_STEPS, dt) != 3){
        fprintf(stderr, "Erro na leitura do cabecalho.\n");
        fclose(arquivo);
        return 0;
    }

    if (*N <= 0 || *N_STEPS < 0 || *dt <= 0.0){
        fprintf(stderr, "Parametros invalidos na entrada.\n");
        fclose(arquivo);
        return 0;
    }


    *corpos = (Particula *)malloc((*N) * sizeof(Particula));

    if (!*corpos){
        perror("Erro ao alocar vetores de corpos");
        fclose(arquivo);
        return 0;
    }

    for (int i = 0; i < *N; ++i){
        Particula *p = &(*corpos)[i];
        if (fscanf(arquivo, "%lf %lf %lf %lf %lf", &p->massa, &p->posicao_x, &p->posicao_y, &p->velocidade_x, &p->velocidade_y) != 5){
            fprintf(stderr, "Erro ao ler dados do corpo %d.\n", i + 1);
            fclose(arquivo);
            return 0;
        }
    }

    fclose(arquivo);
    return 1;
}

// Calcula a aceleracao resultante (ax, ay) sobre cada corpo i devido a todos j != i
void calculaAceleracoes(int N, Particula *corpos){
    for (int i = 0; i < N; ++i){
        double ax_i = 0.0;
        double ay_i = 0.0;
        double xi = corpos[i].posicao_x;
        double yi = corpos[i].posicao_y;

        for (int j = 0; j < N; ++j){
            if (i == j) continue;
            // tabares
            // vetor_unitario = {(dx / D) , (dy / D)}
            // ax = (G * m) / (D * D) * (dx / D)
            double dx = corpos[j].posicao_x - xi;
            double dy = corpos[j].posicao_y - yi;
            double dist2 = dx * dx + dy * dy + EPS2;
            double invDist = 1.0 / sqrt(dist2);
            double fator = G * corpos[j].massa * invDist * invDist * invDist;

            ax_i += fator * dx;
            ay_i += fator * dy;
        }

        corpos[i].aceleracao_x = ax_i;
        corpos[i].aceleracao_y = ay_i;
    }
}

// Atualiza velocidades e posicoes (Integracao de Euler Simpletico)
void atualizaCorpos(int N, double dt, Particula *corpos){
    for (int i = 0; i < N; ++i){
        // v = v0 + a . t
        corpos[i].velocidade_x += corpos[i].aceleracao_x * dt;
        corpos[i].velocidade_y += corpos[i].aceleracao_y * dt;
        corpos[i].posicao_x    += corpos[i].velocidade_x * dt;
        corpos[i].posicao_y    += corpos[i].velocidade_y * dt;
    }
}

void simula(int N, int N_STEPS, double dt, Particula *corpos){
    for (int step = 0; step < N_STEPS; ++step){
        calculaAceleracoes(N, corpos);
        atualizaCorpos(N, dt, corpos);
    }
}

void imprimeResultado(int N, int N_STEPS, double dt, const Particula *corpos){
    printf("%d\n%d\n%.10e\n", N, N_STEPS, dt);
    for (int i = 0; i < N; ++i){
        printf("%.10e %.10e %.10e %.10e %.10e\n",
               corpos[i].massa, corpos[i].posicao_x, corpos[i].posicao_y,
               corpos[i].velocidade_x, corpos[i].velocidade_y);
    }
}

int main(int argc, char *argv[]){
    struct timespec inicio_total, fim_total;
    // struct timespec inicio_simulacao, fim_simulacao;

    clock_gettime(CLOCK_MONOTONIC, &inicio_total);

    if (argc < 2){
        fprintf(stderr, "Uso: %s <arquivo_entrada> [no (desabilita saida)]\n", argv[0]);
        return EXIT_FAILURE;
    }

    int imprimir = !(argc > 2 && strcmp(argv[2], "no") == 0);

    int N, N_STEPS;
    double dt;
    Particula *corpos = NULL;

    if (!leitura(argv[1], &N, &N_STEPS, &dt, &corpos)){
        free(corpos);
        return EXIT_FAILURE;
    }

    // clock_gettime(CLOCK_MONOTONIC, &inicio_simulacao);

    simula(N, N_STEPS, dt, corpos);

    // clock_gettime(CLOCK_MONOTONIC, &fim_simulacao);

    if (imprimir){
        imprimeResultado(N, N_STEPS, dt, corpos);
    }

    free(corpos);

    clock_gettime(CLOCK_MONOTONIC, &fim_total);

    // double tempo_simulacao = (fim_simulacao.tv_sec - inicio_simulacao.tv_sec) +
    //                          (fim_simulacao.tv_nsec - inicio_simulacao.tv_nsec) / 1e9;
    double tempo_total = (fim_total.tv_sec - inicio_total.tv_sec) +
                         (fim_total.tv_nsec - inicio_total.tv_nsec) / 1e9;

    fprintf(stderr, "Tempo de execução: %.6f segundos\n", tempo_total);
    // fprintf(stderr, "Tempo de simulacao: %.6f segundos\n", tempo_simulacao);

    return EXIT_SUCCESS;
}