# Jogo da Vida de Conway: sequencial e paralelo (pthreads)

Simulação do Jogo da Vida em uma grade `L x C` com bordas **não cíclicas** (células fora da grade contam como mortas). Há três programas:

- `geradorEntrada.c`: gera um arquivo de entrada aleatório.
- `sequencial.c`: versão sequencial.
- `paralelo.c`: versão paralela com pthreads e barreira entre gerações.

## Compilação

```bash
gcc -O2 geradorEntrada.c -o gerador.exe
gcc -O2 sequencial.c -o sequencial.exe
gcc -O2 paralelo.c -o paralelo.exe -pthread
```

## Execução

### Gerador

O gerador de entrada é um programa feito para gerar instâncias aleatórias do problema: ele sorteia, sem repetição, `densidade * linhas * colunas` posições da grade como células vivas iniciais e imprime tudo no formato de entrada dos simuladores. A mesma semente sempre produz a mesma instância.

Argumentos: `geracoes`, `linhas`, `colunas`, `densidade` (0 a 1) e `semente`.

```bash
./gerador.exe 100 1000 1000 0.3 42 > entrada.txt
```

### Sequencial

Argumentos: arquivo de entrada e, opcionalmente, `no` para **não** imprimir o resultado final.

```bash
./sequencial.exe entrada.txt
./sequencial.exe entrada.txt no
```

### Paralelo

Argumentos: arquivo de entrada, número de threads e, opcionalmente, `no` para **não** imprimir o resultado final.

```bash
./paralelo.exe entrada.txt 4
./paralelo.exe entrada.txt 4 no
```

O número de threads deve ser positivo e não pode exceder `linhas * colunas`.

## Formato da entrada

```
<geracoes>
<linhas>
<colunas>
<n>            (quantidade de células vivas)
x y            (n linhas com as coordenadas das células vivas)
```

Coordenadas começam em 0: `0 <= x < linhas` e `0 <= y < colunas`.

## Saída

O resultado final vai para a `stdout`, no mesmo formato da entrada, com as células vivas em ordem de linha e coluna:

```
<geracoes>
<linhas>
<colunas>
<vivos finais>
x y
...
```

Os tempos vão para a `stderr`:

```
Tempo de simulacao: 1.234567 segundos
Tempo de execução: 1.345678 segundos
```

- **Tempo de simulacao**: apenas o laço das gerações (no paralelo, da criação até o `join` das threads).
- **Tempo de execução**: programa inteiro, incluindo leitura da entrada e impressão do resultado.

Para medir só o desempenho da simulação, use `no` e redirecione a saída se quiser guardar o resultado:

```bash
./paralelo.exe entrada.txt 4 > saida.txt
```
