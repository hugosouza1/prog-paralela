# Simulação de N-corpos: sequencial e paralelo (MPI + OpenMP)

Simulação gravitacional de N partículas em duas dimensões, utilizando a lei da gravitação universal de Newton e integração numérica pelo método de Euler semi-implícito.

Há dois programas:

- `sequencial.c`: versão sequencial da simulação.
- `paralelo.c`: versão paralela híbrida, utilizando MPI para distribuir as partículas entre processos e OpenMP para paralelizar os cálculos dentro de cada processo.

## Compilação

```bash
gcc -O2 sequencial.c -o sequencial.exe -lm
mpicc -O2 -fopenmp paralelo.c -o paralelo.exe -lm
```

## Execução

### Sequencial

Argumentos: arquivo de entrada e, opcionalmente, `no` para **não** gerar o arquivo de resultado.

```bash
./sequencial.exe entrada_media.txt
./sequencial.exe entrada_media.txt no
```

### Paralelo (MPI + OpenMP)

Argumentos: arquivo de entrada, número de threads OpenMP por processo e, opcionalmente, `no` para **não** gerar o arquivo de resultado.

A quantidade de processos MPI é definida pelo argumento `-np` do `mpirun`.

```bash
mpirun -np 4 ./paralelo.exe entrada_media.txt 4
mpirun -np 4 ./paralelo.exe entrada_media.txt 4 no
```

No exemplo, são utilizados 4 processos MPI, cada um com 4 threads OpenMP, totalizando 16 threads.

Outros exemplos:

```bash
# 2 processos MPI e 2 threads por processo
mpirun -np 2 ./paralelo.exe entrada_media.txt 2 no

# 4 processos MPI e 1 thread por processo
mpirun -np 4 ./paralelo.exe entrada_media.txt 1 no

# 2 processos MPI e 4 threads por processo
mpirun -np 2 ./paralelo.exe entrada_media.txt 4 no
```

O número de processos MPI e de threads OpenMP deve ser positivo.

## Formato da entrada

O arquivo de entrada contém três parâmetros no cabeçalho:

```text
<N> <N_STEPS> <dt>
```

Onde:

- `N`: quantidade de partículas.
- `N_STEPS`: quantidade de passos da simulação.
- `dt`: intervalo de tempo entre os passos.

Em seguida, são informadas as condições iniciais de cada partícula:

```text
<massa> <posicao_x> <posicao_y> <velocidade_x> <velocidade_y>
```

Exemplo:

```text
3 100 0.01
1.0e10 0.0 0.0 0.0 0.0
2.0e10 10.0 0.0 0.0 1.0
1.5e10 0.0 10.0 1.0 0.0
```

## Saída

O resultado final é gravado no arquivo `corpos.txt`, contendo os parâmetros da simulação e o estado final de todas as partículas:

```text
<N>
<N_STEPS>
<dt>
<massa> <posicao_x> <posicao_y> <velocidade_x> <velocidade_y>
...
```

Na versão paralela, somente o processo de rank 0 realiza a gravação do resultado.

Os tempos de execução são apresentados na `stderr`.

Na versão sequencial:

```text
Tempo total: 1.234567 s
```

Na versão paralela:

```text
N=20000 ranks=4 threads=4 total=15.234567 comm=0.456789 espera=0.123456
```

As métricas da versão paralela são:

- **total**: tempo total de execução, considerando o maior tempo entre os processos MPI.
- **comm**: tempo acumulado em operações de comunicação MPI, incluindo as distribuições iniciais e as comunicações entre os processos durante a simulação.
- **espera**: tempo acumulado aguardando a sincronização entre os processos MPI.

## Execução para experimentos de desempenho

Para medir o desempenho sem incluir a gravação do resultado em disco, utilize o argumento `no`.

Exemplo sequencial:

```bash
./sequencial.exe entrada_media.txt no
```

Exemplo paralelo:

```bash
mpirun -np 4 ./paralelo.exe entrada_media.txt 4 no
```

Para executar diferentes configurações de processos e threads:

```bash
mpirun -np 1 ./paralelo.exe entrada_media.txt 1 no
mpirun -np 1 ./paralelo.exe entrada_media.txt 2 no
mpirun -np 1 ./paralelo.exe entrada_media.txt 4 no

mpirun -np 2 ./paralelo.exe entrada_media.txt 1 no
mpirun -np 2 ./paralelo.exe entrada_media.txt 2 no
mpirun -np 2 ./paralelo.exe entrada_media.txt 4 no

mpirun -np 4 ./paralelo.exe entrada_media.txt 1 no
mpirun -np 4 ./paralelo.exe entrada_media.txt 2 no
mpirun -np 4 ./paralelo.exe entrada_media.txt 4 no
```