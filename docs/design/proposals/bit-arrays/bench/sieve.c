#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
int main(int argc, char **argv) {
    long n = atol(argv[2]); long found = 0;
    if (argv[1][0] == 'b') {
        unsigned char *f = malloc(n); memset(f, 1, n);
        for (long i = 2; i < n; i++) if (f[i]) { found++; for (long j = i*i; j < n; j += i) f[j] = 0; }
    } else {
        long nw = (n + 63) / 64; uint64_t *w = malloc(nw * 8); memset(w, 0xff, nw * 8);
        for (long i = 2; i < n; i++) if ((w[i >> 6] >> (i & 63)) & 1) { found++; for (long j = i*i; j < n; j += i) w[j >> 6] &= ~(1ULL << (j & 63)); }
    }
    printf("%ld\n", found); return 0;
}
