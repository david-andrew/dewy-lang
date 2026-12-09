# Cold read r60: concurrency library names

Brief given to each reader:

> You are helping test whether names in a programming language's concurrency library are self-explanatory. Answer from the names alone. Don't open any files except this brief and the names file, don't search the web or any repository, and don't consult anything else.
> 
> Context: Dewy is a compiled language aiming for Python-like ease and C-like speed, with tasks that run concurrently and share data. `x = f(a)` calls a function; `x.m` and `x.m(a)` call a member; a value like `Busy` or `Canceled` is a failure a call can return instead of its result.
> 
> Each entry is a line of code. Say what it creates or does, and what kind of concurrency problem it is for.
> 
> For each entry in the names file named in your task, write one line to the output file named in your task:
> `entry | what it does, one sentence | confidence 1-5`
> 
> Guess even when unsure. Don't revise earlier guesses after seeing later entries. Write only your output file; change nothing else. Your final message: the output path.

## Reader 1

```
cache = read_write_lock(table) | Creates a reader-writer lock guarding table, allowing many readers or one writer; for shared data with mixed access. | 4
cache = rw_lock(table) | Creates a reader-writer lock over table, shared for reads and exclusive for writes. | 4
cache = shared_lock(table) | Creates a shared (read) lock on table so several tasks can read at once; concurrent read access. | 4
edit = cache.write | Gets exclusive write access to cache, so no other task reads or writes meanwhile; exclusive mutation. | 3
edit = cache.write_lock | Acquires exclusive write access to cache, blocking other readers and writers; exclusive mutation. | 3
n = slots.available | Reports how many slots in the pool are currently free; a capacity monitor for a limited resource. | 4
p:Lease | A type for a time-limited hold on a resource, granted by a pool or limiter; resource holding with expiry. | 2
p:Permit | A type for a permit granted by a limiter or semaphore, held while doing bounded work. | 3
p.release() | Gives back the permit or lock early so other tasks can take it; releasing a held resource. | 4
p = slots.acquire(3) | Blocks until 3 slots are free and takes them together; weighted acquisition of several units. | 3
p = slots.acquire | Blocks until a slot is free, then takes a permit; waiting for capacity. | 4
p = slots.try_acquire | Tries to take a slot from the pool without waiting, giving a permit or a Busy-style failure; a non-blocking capacity check. | 4
result is ExceedsCapacity | Tests whether a call failed because it asked for more than the limit allows; over-limit request. | 4
result is OverCapacity | Tests whether a call failed because a limit was exceeded; load shedding when a limited resource is full. | 3
slots = capacity_limiter(4) | Creates a limiter that allows at most 4 concurrent holders; bounding concurrency on a resource. | 4
slots = limiter(4) | Creates a limiter allowing 4 concurrent uses of a resource; bounding concurrency. | 4
slots = permit_pool(4) | Creates a pool of 4 permits that bounds how many tasks use a resource at once. | 3
slots = semaphore(4) | Creates a counting semaphore with 4 permits to limit concurrent access. | 4
view = cache.read | Gets shared read access to cache so several tasks can read at once; concurrent reads. | 4
view = cache.read_lock | Acquires a shared read lock on cache and returns access for reading; concurrent read access. | 3
view = cache.try_read | Attempts a read lock without waiting, failing with Busy if a writer holds it; avoids blocking on readers. | 4
```

## Reader 2

```
cache = read_write_lock(table) | Creates a lock around table allowing many concurrent readers or one exclusive writer, for read-heavy shared data. | 5
cache = rw_lock(table) | Creates a reader-writer lock protecting table: many readers or a single writer. | 5
cache = shared_lock(table) | Creates a lock on table where shared access is the main mode, likely a reader-writer lock allowing many readers. | 3
edit = cache.write | Gets exclusive write access to the cache, waiting if needed, returning an editable view. | 4
edit = cache.write_lock | Acquires an exclusive write lock on the cache, waiting if needed, and returns a write guard. | 4
n = slots.available | Returns how many permits or slots are currently free in the pool. | 5
p:Lease | A type annotation for a lease, a held claim on a resource, possibly time-limited, that must be released or expires. | 3
p:Permit | A type annotation for a permit value, a token proving you hold one unit of a limited resource. | 4
p.release() | Gives back a held permit or slot so another task can acquire it. | 5
p = slots.acquire(3) | Acquires 3 permits at once from the pool, waiting until that many are available. | 4
p = slots.acquire | Acquires one permit from the pool, waiting until one is free. | 5
p = slots.try_acquire | Tries to take a permit without blocking, returning the permit or a failure like Busy if none is free. | 5
result is ExceedsCapacity | Tests whether the result is a failure meaning the request asked for more than the total capacity, so it can never succeed. | 4
result is OverCapacity | Tests whether the result is a failure meaning capacity is currently full or exceeded, such as too many in use right now. | 3
slots = capacity_limiter(4) | Creates a limiter allowing at most 4 concurrent users of a resource, i.e. a semaphore for bounding concurrency. | 5
slots = limiter(4) | Creates a limiter that allows at most 4 concurrent tasks, a semaphore-like throttle. | 4
slots = permit_pool(4) | Creates a pool of 4 permits that tasks acquire to limit how many run at once, i.e. a semaphore. | 5
slots = semaphore(4) | Creates a counting semaphore with 4 permits to bound concurrent access. | 5
view = cache.read | Gets shared read access to the cache, waiting if a writer holds it, returning a read view. | 4
view = cache.read_lock | Acquires a read lock on the cache, waiting if needed, and returns a read view/guard. | 4
view = cache.try_read | Tries to get read access to the cache without waiting, returning a view or a failure such as Busy if a writer holds it. | 4
```

## Reader 3

```
cache = read_write_lock(table) | Wraps `table` in a reader-writer lock: many simultaneous readers or one exclusive writer; for data races on shared, mostly-read data. | 5
cache = rw_lock(table) | Wraps `table` in a reader-writer lock so many tasks can read it at once but a writer gets exclusive access; for protecting shared data that is read often and written rarely. | 5
cache = shared_lock(table) | Wraps `table` in a lock that tasks share, probably a reader-writer lock (shared readers, exclusive writer), though it could be read as a plain mutex shared between tasks; for protecting shared data from races. | 3
edit = cache.write_lock | Acquires the lock in exclusive write mode, waiting until all readers and writers are out, and returns a guard through which the table can be modified; for safe mutation of shared data. | 4
edit = cache.write | Waits for exclusive access, then returns a mutable handle to the protected table; for safe concurrent mutation (though it could be misread as performing a write itself). | 4
n = slots.available | Reads how many slots/permits in the pool are currently free (not held by any task), without taking any; for limiting how many tasks do something at once. | 4
p:Lease | Declares `p` as a Lease, a token representing temporarily held capacity (one or more slots) that must be given back, possibly expiring on its own after a time; for bounding concurrent use of a limited resource. | 3
p:Permit | Declares `p` as a Permit, a token showing the holder has acquired a slot from a semaphore/limiter and may proceed until it is released; for limiting concurrency. | 4
p.release() | Gives the held slot(s) back to the pool early so waiting tasks can proceed; for returning capacity in a concurrency limiter. | 5
p = slots.acquire(3) | Takes 3 slots at once as a single holding, waiting until 3 are free together; for weighted limiting where one job uses several units of capacity. | 4
p = slots.acquire | Takes one slot/permit from the pool, waiting until one is free, and returns a handle for it; for limiting how many tasks run a section or use a resource at once. | 5
p = slots.try_acquire | Tries to take one slot without waiting, returning a failure such as Busy immediately if none are free; for non-blocking admission or load shedding. | 5
result is ExceedsCapacity | Checks whether the call failed because the request asked for more than the limiter's total capacity, so it could never be satisfied no matter how long it waited; for catching impossible requests instead of waiting forever. | 4
result is OverCapacity | Checks whether the call failed for a capacity reason: either the request is larger than the total capacity, or the limiter is currently full; for handling rejected acquisitions. | 3
slots = capacity_limiter(4) | Creates a limiter with total capacity 4, so at most 4 units of work/resource are in use at once; for bounding concurrency or resource use. | 4
slots = limiter(4) | Creates a limiter that allows at most 4 things at once, though it could also be read as a rate limiter (4 per time unit); for bounding concurrency or throttling. | 3
slots = permit_pool(4) | Creates a pool of 4 permits so at most 4 holders can proceed at once (a counting semaphore); for capping concurrency on a limited resource. | 4
slots = semaphore(4) | Creates a counting semaphore with 4 permits, so at most 4 tasks hold one at a time; for limiting concurrent access to a resource. | 5
view = cache.read_lock | Acquires the lock in shared read mode (waiting out any writer) and returns a guard/view for reading the table; for safe concurrent reads. | 4
view = cache.read | Waits until no writer holds the lock, then gives a shared read-only view of the protected table that other readers can hold at the same time; for safe concurrent reading. | 4
view = cache.try_read | Tries to get shared read access without waiting, returning a failure such as Busy right away if a writer holds the lock; for avoiding blocking or deadlock on a contended lock. | 5
```

