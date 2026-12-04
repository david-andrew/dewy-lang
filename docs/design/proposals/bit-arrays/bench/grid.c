#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
static int bitget(const uint64_t *w, long i) { return (w[i >> 6] >> (i & 63)) & 1; }
int main(int argc, char **argv) {
    long n = atol(argv[2]), count = 0; long seed = 12345;
    if (argv[1][0] == 'b') {
        unsigned char *g = calloc(n*n, 1);
        for (long i = 0; i < n*n; i++) { seed = (seed*1103515245 + 12345) % 2147483648; if (seed % 100 < 30) g[i] = 1; }
        for (long r = 0; r < n; r++) for (long c = 0; c < n; c++) if (g[r*n+c])
            for (long k = 1; r + k < n && c + k < n; k++) if (g[r*n+c+k] && g[(r+k)*n+c] && g[(r+k)*n+c+k]) count++;
    } else {
        uint64_t *g = calloc((n*n+63)/64, 8);
        for (long i = 0; i < n*n; i++) { seed = (seed*1103515245 + 12345) % 2147483648; if (seed % 100 < 30) g[i>>6] |= 1ULL << (i & 63); }
        for (long r = 0; r < n; r++) for (long c = 0; c < n; c++) if (bitget(g, r*n+c))
            for (long k = 1; r + k < n && c + k < n; k++) if (bitget(g, r*n+c+k) && bitget(g, (r+k)*n+c) && bitget(g, (r+k)*n+c+k)) count++;
    }
    printf("%ld\n", count); return 0;
}
