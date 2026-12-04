#!/bin/sh
# Reproduce the round-1 numbers (desktop, user-space instruction counts; simulated cache misses).
set -e
cd "$(dirname "$0")"
D=~/dev/dewy-lang/tools/dewy
CI=../count-instructions   # cc -O2 ~/dev/dewy-lang/tools/compiler/count_instructions.c -o ../count-instructions
for k in sieve_bytes sieve_words grid_bytes grid_words count_bytes count_words; do $D build $k.dewy -o $k --release; done
cc -O2 sieve.c -o sieve_c; cc -O2 grid.c -o grid_c
for n in 1000000 100000000; do for k in sieve_bytes sieve_words; do echo "$k $n"; $CI ./$k $n; done; for m in b w; do echo "C sieve $m $n"; $CI ./sieve_c $m $n; done; done
for n in 300 1000; do for k in grid_bytes grid_words; do echo "$k $n"; $CI ./$k $n; done; for m in b w; do echo "C grid $m $n"; $CI ./grid_c $m $n; done; done
for k in count_bytes count_words; do echo "$k"; $CI ./$k 1000000 1; $CI ./$k 1000000 101; done
cg() { valgrind --tool=cachegrind --cache-sim=yes --cachegrind-out-file=/dev/null "$@" 2>&1 | grep -E "I *refs|D1  misses|LLd misses"; }
for k in sieve_bytes sieve_words; do echo "$k 1e7"; cg ./$k 10000000; done
for m in b w; do echo "C sieve $m 1e8"; cg ./sieve_c $m 100000000; echo "C grid $m 1000"; cg ./grid_c $m 1000; done
