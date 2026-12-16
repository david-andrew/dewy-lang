#include "harness.h"

static int64_t total(const int64_t *xs, int64_t count) {
    int64_t result = 0;
    for (int64_t i = 0; i < count; i++) {
        int64_t x = xs[i];
        if (x % 3 == 0) result += x * x;
    }
    return result;
}

int main(int argc, char **argv) {
    int64_t count = size_argument(argc, argv, 3000000);
    int64_t *xs = malloc(count * sizeof(*xs));
    if (count && !xs) return 1;
    for (int64_t i = 0; i < count; i++) xs[i] = (i * 7919) % 1000;
    int64_t started = clock_now();
    int64_t result = total(xs, count);
    report(result, clock_now() - started);
    free(xs);
    return 0;
}
