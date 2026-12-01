#include <stdio.h>
#include <stdlib.h>

// Uso: ./gerador <N_corpos> <N_steps> <dt> <semente>
int main(int argc, char *argv[]) {
    if (argc != 5) {
        fprintf(stderr, "Uso: %s <N_corpos> <N_steps> <dt> <semente>\n", argv[0]);
        return EXIT_FAILURE;
    }

    int N = atoi(argv[1]);
    int N_STEPS = atoi(argv[2]);
    double dt = atof(argv[3]);
    unsigned int semente = (unsigned int)atoi(argv[4]);

    if (N <= 0 || N_STEPS < 0 || dt <= 0.0) {
        fprintf(stderr, "Parametros invalidos.\n");
        return EXIT_FAILURE;
    }

    srand(semente);

    printf("%d\n%d\n%.10e\n", N, N_STEPS, dt);

    for (int i = 0; i < N; ++i) {
        // Massas variadas entre 1e20 e 1e24 kg, posições em [-1e11, 1e11] m e velocidades iniciais suaves
        double massa = 1.0e20 + ((double)rand() / RAND_MAX) * (1.0e24 - 1.0e20);
        double pos_x = (((double)rand() / RAND_MAX) * 2.0 - 1.0) * 1.0e11;
        double pos_y = (((double)rand() / RAND_MAX) * 2.0 - 1.0) * 1.0e11;
        double vel_x = (((double)rand() / RAND_MAX) * 2.0 - 1.0) * 1.0e3;
        double vel_y = (((double)rand() / RAND_MAX) * 2.0 - 1.0) * 1.0e3;

        printf("%.10e %.10e %.10e %.10e %.10e\n", massa, pos_x, pos_y, vel_x, vel_y);
    }

    return EXIT_SUCCESS;
}