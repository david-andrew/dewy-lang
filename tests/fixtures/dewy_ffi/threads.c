/* Threads made by C that call into the program at the same time. */
#include <pthread.h>
#include <stdint.h>

static int32_t (*step)(int32_t);
static int32_t failed[8];

static void *run(void *arg) {
    intptr_t who = (intptr_t)arg;
    for (int i = 0; i < 400; i++)
        if (step((int32_t)(who * 1000 + i)) != 0) failed[who]++;
    return 0;
}

int32_t on_threads(int32_t (*f)(int32_t), int32_t n) {
    pthread_t threads[8];
    int32_t total = 0;
    step = f;
    for (intptr_t i = 0; i < n; i++) pthread_create(&threads[i], 0, run, (void *)i);
    for (int i = 0; i < n; i++) {
        pthread_join(threads[i], 0);
        total += failed[i];
    }
    return total;
}
