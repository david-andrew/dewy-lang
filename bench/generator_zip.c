#include "harness.h"

static int64_t weighted(const int64_t *xs, const int64_t *ys, int64_t count) {
    int64_t result = 0, j = 0;
    for (int64_t i = 0; i < count; i++) {
        if (xs[i] % 3 == 0) result += xs[i] * (ys[j++] + 1);
    }
    return result;
}

int main(int argc, char **argv) {
    int64_t count = size_argument(argc, argv, 3000000);
    int64_t *xs = malloc(count * sizeof(*xs));
    int64_t *ys = malloc(count * sizeof(*ys));
    if (count && (!xs || !ys)) return 1;
    for (int64_t i = 0; i < count; i++) xs[i] = (i * 7919) % 1000;
    for (int64_t i = 0; i < count; i++) ys[i] = (i * 13) % 1000;
    int64_t started = clock_now();
    int64_t result = weighted(xs, ys, count);
    report(result, clock_now() - started);
    free(ys);
    free(xs);
    return 0;
}
