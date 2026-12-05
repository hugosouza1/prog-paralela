mpicc -fopenmp -O2 paralelo.c -o paralelo -lm
OMP_NUM_THREADS=4 mpirun -np 2 --bind-to none ./paralelo entrada.txt no