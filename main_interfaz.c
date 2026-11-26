#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <omp.h>
#include "transformaciones.h"

#define MAX_IMAGENES 10
#define MAX_NOMBRE 160
#define FUNCIONES 8

/* El orden de estos bits coincide con el usado en interfaz.py. */
static const char *sufijos[FUNCIONES] = {
    "inv_hor_color", "inv_hor_bn", "inv_ver_color", "inv_ver_bn",
    "blur_color", "blur_bn", "bordes_x", "bordes_y"
};

static int entero_valido(const char *cadena, int *valor) {
    char *fin;
    long numero;
    errno = 0;
    numero = strtol(cadena, &fin, 10);
    if (errno != 0 || *cadena == '\0' || *fin != '\0' || numero < 0 || numero > 1000000)
        return 0;
    *valor = (int)numero;
    return 1;
}

static void realizar(const char *archivo, const char nombres[FUNCIONES][MAX_NOMBRE],
                    int seleccion, int kernel, int paralelo) {
    if (!paralelo) {
        if (seleccion & (1 << 0)) inv_hor_color(archivo, nombres[0]);
        if (seleccion & (1 << 1)) inv_hor_bn(archivo, nombres[1]);
        if (seleccion & (1 << 2)) inv_ver_color(archivo, nombres[2]);
        if (seleccion & (1 << 3)) inv_ver_bn(archivo, nombres[3]);
        if (seleccion & (1 << 4)) blur_color(archivo, nombres[4], kernel);
        if (seleccion & (1 << 5)) blur_bn(archivo, nombres[5], kernel);
        if (seleccion & (1 << 6)) bordes_x(archivo, nombres[6]);
        if (seleccion & (1 << 7)) bordes_y(archivo, nombres[7]);
    } else {
        #pragma omp parallel sections
        {
            #pragma omp section
            { if (seleccion & (1 << 0)) inv_hor_color(archivo, nombres[0]); }
            #pragma omp section
            { if (seleccion & (1 << 1)) inv_hor_bn(archivo, nombres[1]); }
            #pragma omp section
            { if (seleccion & (1 << 2)) inv_ver_color(archivo, nombres[2]); }
            #pragma omp section
            { if (seleccion & (1 << 3)) inv_ver_bn(archivo, nombres[3]); }
            #pragma omp section
            { if (seleccion & (1 << 4)) blur_color(archivo, nombres[4], kernel); }
            #pragma omp section
            { if (seleccion & (1 << 5)) blur_bn(archivo, nombres[5], kernel); }
            #pragma omp section
            { if (seleccion & (1 << 6)) bordes_x(archivo, nombres[6]); }
            #pragma omp section
            { if (seleccion & (1 << 7)) bordes_y(archivo, nombres[7]); }
        }
    }
}

static double lote(char *const imagenes[], int cantidad, int seleccion,
                   int kernel, int paralelo, int *avance, int total) {
    double inicio = omp_get_wtime();
    const char *modo = paralelo ? "par" : "sec";

    for (int i = 0; i < cantidad; i++) {
        char nombres[FUNCIONES][MAX_NOMBRE];
        for (int j = 0; j < FUNCIONES; j++) {
            /* transformaciones.h guarda en ./img/<nombre>.bmp */
            snprintf(nombres[j], MAX_NOMBRE, "ui_%s_img%d_%s", modo, i + 1, sufijos[j]);
        }
        realizar(imagenes[i], nombres, seleccion, kernel, paralelo);
        (*avance)++;
        printf("PROGRESS|%d|%d|%s|%d\n", *avance, total, modo, i + 1);
        fflush(stdout);
    }
    return omp_get_wtime() - inicio;
}

int main(int argc, char *argv[]) {
    int hilos, kernel, mascara;
    int sec, par, avance = 0, total;
    double tsec = 0.0, tpar = 0.0;

    /* main_interfaz.exe <sec|par|bench> <hilos> <kernel> <mascara> <img1> [...] */
    if (argc < 6 || argc > 5 + MAX_IMAGENES) {
        fprintf(stderr, "Uso: main_interfaz.exe sec|par|bench hilos kernel mascara imagen1 ... imagen10\n");
        return 2;
    }
    sec = strcmp(argv[1], "sec") == 0 || strcmp(argv[1], "bench") == 0;
    par = strcmp(argv[1], "par") == 0 || strcmp(argv[1], "bench") == 0;
    if ((!sec && !par) || !entero_valido(argv[2], &hilos) ||
        !entero_valido(argv[3], &kernel) || !entero_valido(argv[4], &mascara) ||
        hilos < 1 || hilos > 256 || kernel < 3 || kernel > 501 ||
        kernel % 2 == 0 || mascara < 1 || mascara > 255) {
        fprintf(stderr, "ERROR: modo, hilos, kernel o transformaciones invalidos\n");
        return 2;
    }

    for (int i = 5; i < argc; i++) {
        FILE *f = fopen(argv[i], "rb");
        if (!f) {
            fprintf(stderr, "ERROR: No se puede abrir imagen: %s\n", argv[i]);
            return 2;
        }
        fclose(f);
    }

    omp_set_dynamic(0);
    omp_set_num_threads(hilos);
    total = (argc - 5) * (sec + par);
    printf("START|%d|%d|%d|%d\n", argc - 5, hilos, kernel, mascara);
    fflush(stdout);

    if (sec) {
        tsec = lote(argv + 5, argc - 5, mascara, kernel, 0, &avance, total);
        printf("METRIC|secuencial|%.6f\n", tsec);
        fflush(stdout);
    }
    if (par) {
        tpar = lote(argv + 5, argc - 5, mascara, kernel, 1, &avance, total);
        printf("METRIC|paralelo|%.6f\n", tpar);
        fflush(stdout);
    }
    if (sec && par && tpar > 0) {
        double speedup = tsec / tpar;
        printf("METRIC|speedup|%.6f\n", speedup);
        printf("METRIC|eficiencia|%.6f\n", 100.0 * speedup / hilos);
        printf("METRIC|ahorrado|%.6f\n", tsec - tpar);
    }
    printf("DONE\n");
    fflush(stdout);
    return 0;
}
