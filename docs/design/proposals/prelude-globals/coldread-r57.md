# Cold read r57: prelude member and module names

Brief given to each reader:

> You are helping test whether names in a programming language's standard library are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.
> 
> Context: Dewy is a compiled language aiming for Python-like ease and C-like speed, with N-dimensional numeric arrays (a 2-D array `m` might be 3 rows by 4 columns). Zero-argument members are written without parentheses. On any array, `m.length` is already defined: for a 1-D array it is the number of elements, for an N-D array it is the shape, e.g. `[3 4]`.
> 
> The names file has two kinds of entries:
> - `m.NAME`: a zero-argument member on an array `m`. Say what value it gives, using the 3-by-4 array as the example (give the number it returns for that array).
> - `import NAME`: a standard-library module. Say what the module contains (what kind of functions or types).
> 
> For each entry in the names file named in your task, write one line to the output file named in your task:
> `entry | meaning, one sentence (for m.NAME include the value for a 3x4 array) | confidence 1-5`
> 
> Guess even when unsure. Don't revise earlier guesses after seeing later entries. Write only your output file; change nothing else. Your final message: the output path.

## Reader 1

```
import atomics | atomic variables and operations for lock-free updates of shared values | 5
import concurrency | concurrency primitives such as threads, tasks and synchronization | 4
import concurrent | concurrency primitives such as futures, executors and thread pools | 3
import json | reading and writing JSON data | 5
import la | linear algebra routines such as matrix multiply, solve and decompositions | 3
import linalg | linear algebra: matrix decompositions, solvers and norms | 5
import linear_algebra | linear algebra: matrix decompositions, solving linear systems and determinants | 5
import locks | mutexes and read-write locks for synchronizing access to shared data | 5
import matrix | matrix types and operations on two-dimensional arrays | 4
import process | operating system processes: starting programs, running commands and exit codes | 4
import queues | concurrent queues and channels for passing messages between tasks | 4
import random | functions for generating random numbers and sampling or shuffling values | 5
import sched | task scheduling: timers, delayed callbacks and scheduled work | 3
import stat | file status information such as file size and modification time | 2
import statistics | statistical functions such as mean, median and variance over data | 5
import stats | statistical functions such as mean, variance and standard deviation | 3
import sync | synchronization primitives such as mutexes, barriers and events | 4
import tasks | functions for starting, running and managing concurrent tasks | 4
import work | running units of work in a worker pool or scheduling jobs | 2
m.axes | the list of axis indices of the array, [0 1] for a 3x4 array | 3
m.axis_count | number of axes of the array, 2 for a 3x4 array | 4
m.dim_count | number of dimensions of the array, 2 for a 3x4 array | 5
m.dimensions | the shape of the array, [3 4] for a 3x4 array | 3
m.element_count | total number of elements in the array, 12 for a 3x4 array | 5
m.flat_length | length of the array flattened to one dimension, 12 for a 3x4 array | 4
m.ndim | number of dimensions of the array, 2 for a 3x4 array | 5
m.num_elements | total number of elements in the array, 12 for a 3x4 array | 5
m.numel | number of elements in the array, 12 for a 3x4 array | 4
m.rank | number of dimensions of the array, 2 for a 3x4 array | 4
m.size | total number of elements in the array, 12 for a 3x4 array | 3
m.total_length | total number of elements in the array, 12 for a 3x4 array | 3
```

## Reader 2

```
import atomics | Atomic integer and pointer types with atomic operations like load, store, compare-and-swap and fetch-add. | 5
import concurrency | Concurrency tools: threads, tasks, channels, locks and related primitives for running code in parallel. | 4
import concurrent | Concurrent execution utilities such as thread pools, futures and parallel map. | 4
import json | JSON parsing and serialization: encode and decode values to and from JSON text. | 5
import la | Linear algebra: matrix operations such as multiply, transpose, inverse, determinant and decompositions. | 3
import linalg | Linear algebra: matrix multiplication, solving systems, inverses, determinants, eigenvalues and decompositions. | 5
import linear_algebra | Linear algebra: matrix and vector operations, solvers, inverses, determinants and decompositions. | 5
import locks | Mutexes, read-write locks and other locking primitives for synchronizing threads. | 5
import matrix | Matrix types and operations such as construction, multiplication, transpose and inverse, probably linear algebra. | 4
import process | Operating-system processes: spawning child processes, running commands, pipes, exit codes and environment. | 4
import queues | Queue data structures such as FIFO queues, priority queues and deques, possibly thread-safe channels. | 4
import random | Random number generation: generators, seeding, and functions for random ints, floats, choices and shuffles. | 5
import sched | A scheduler: scheduling tasks or callbacks to run at given times or in a given order (like Python's sched). | 3
import stat | File status functions and types (like Unix stat: size, mode, timestamps), though it could be statistics. | 3
import statistics | Statistical functions such as mean, median, mode, variance and standard deviation, like Python's statistics module. | 5
import stats | Statistical functions on numeric data such as mean, median, variance, standard deviation and correlation. | 4
import sync | Synchronization primitives such as mutexes, condition variables, semaphores, barriers and wait groups. | 4
import tasks | Task abstractions for concurrent or async work: spawning, awaiting and scheduling tasks. | 3
import work | Unclear; probably a work-queue or thread-pool module for submitting units of work to run concurrently. | 2
m.axes | The list of axes or dimension indices of the array, e.g. [0 1] for a 3x4 array (or possibly the shape [3 4]). | 3
m.axis_count | The number of axes, which is 2 for a 3x4 array. | 5
m.dim_count | The number of dimensions of the array, which is 2 for a 3x4 array. | 5
m.dimensions | The shape of the array as a list of dimension sizes, [3 4] for a 3x4 array (or possibly the count 2). | 3
m.element_count | The total number of elements in the array, which is 12 for a 3x4 array. | 5
m.flat_length | The length of the array when flattened to 1-D, which is 12 for a 3x4 array. | 5
m.ndim | The number of dimensions of the array, which is 2 for a 3x4 array (as in NumPy). | 5
m.num_elements | The total number of elements in the array, which is 12 for a 3x4 array. | 5
m.numel | The total number of elements in the array, which is 12 for a 3x4 array (as in PyTorch/MATLAB). | 4
m.rank | The number of dimensions of the array, which is 2 for a 3x4 array (tensor rank), though it could mean matrix rank (also up to 3). | 3
m.size | The total number of elements, which is 12 for a 3x4 array (as in NumPy), though it could be the shape [3 4]. | 3
m.total_length | The total number of elements across all dimensions, which is 12 for a 3x4 array. | 4
```

## Reader 3

```
import atomics | Atomic types and operations: atomic integers/booleans/pointers with load, store, compare-and-swap, fetch-add for lock-free code. | 5
import concurrency | Concurrency tools: threads/tasks, channels, locks and other synchronization, parallel execution helpers. | 4
import concurrent | Concurrency utilities: threads or tasks, thread pools/executors, futures, and concurrent collections. | 4
import json | Parsing and serializing JSON: decode text into values and encode values as JSON text. | 5
import la | Linear algebra routines (matrix multiply, solve, inverse, determinant, decompositions), abbreviated; the name is quite unclear. | 2
import linalg | Linear algebra functions: solve, inverse, determinant, eigenvalues, SVD and other decompositions, norms. | 5
import linear_algebra | Linear algebra functions: matrix products, solving linear systems, inverse, determinant, eigenvalues, decompositions, norms. | 5
import locks | Locking primitives for concurrency: mutex, read-write lock, spin lock, perhaps guards. | 5
import matrix | Matrix types and operations: multiplication, transpose, inverse, determinant, identity and other constructors. | 4
import process | Operating-system processes: spawning child processes, running commands, pipes for their input/output, exit codes, the current process's id, arguments and environment. | 4
import queues | Queue data structures: FIFO queues, deques, priority queues, possibly thread-safe queues or channels for passing work between tasks. | 4
import random | Random number generation: generators, seeding, uniform/normal draws, random integers, shuffling and choosing from collections. | 5
import sched | A scheduler: running functions at given times or after delays, or controlling task/thread scheduling and priorities. | 3
import statistics | Descriptive statistics functions: mean, median, mode, variance, standard deviation, correlation. | 5
import stat | Probably file status/metadata (file mode bits, permissions, sizes, timestamps as in POSIX stat), though it might be read as statistics. | 3
import stats | Statistical functions such as mean, median, variance, standard deviation, quantiles, and perhaps distributions. | 4
import sync | Synchronization primitives for concurrent code: mutexes, locks, condition variables, semaphores, wait groups, maybe atomics. | 4
import tasks | Concurrent tasks: spawning units of work that run asynchronously or in parallel, waiting on and cancelling them. | 4
import work | Unclear; probably scheduling units of background work, such as worker pools or job queues for parallel execution. | 2
m.axes | The array's axes, probably as a list of axis indices like [0 1] (or possibly the count of axes, 2) for a 3x4 array. | 2
m.axis_count | The number of axes (dimensions) of the array; 2 for a 3x4 array. | 5
m.dim_count | The number of dimensions of the array; 2 for a 3x4 array. | 5
m.dimensions | Probably the sizes of each dimension, i.e. the shape [3 4] for a 3x4 array, though it could be read as the number of dimensions (2). | 2
m.element_count | The total number of elements in the array; 12 for a 3x4 array. | 5
m.flat_length | The length the array would have if flattened to 1-D, i.e. the total number of elements; 12 for a 3x4 array. | 5
m.ndim | The number of dimensions of the array; 2 for a 3x4 array. | 5
m.num_elements | The total number of elements in the array; 12 for a 3x4 array. | 5
m.numel | The number of elements in the array (MATLAB spelling); 12 for a 3x4 array. | 4
m.rank | Most likely the number of dimensions of the array (2 for a 3x4 array), though it could be read as the linear-algebra matrix rank (at most 3). | 3
m.size | The total number of elements in the array; 12 for a 3x4 array (though it could be read as the shape [3 4] or a byte size). | 3
m.total_length | The total number of elements across all dimensions; 12 for a 3x4 array. | 4
```

