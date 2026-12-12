# D47. Clocks for a scope: awake time and test clocks: the whole design in programs

Moved from [open_decisions.md](../../open_decisions.md) to keep it short; the questions are there.

```dewy
# A kiosk: a paid session lasts 2 hours of real time (the customer paid for it), and ends
# early after 3 minutes without input while the machine is awake.
idle_loop = (input:Channel<Key>):>'idle' | 'closed' => {
    $time.monotonic = 'awake'
    loop true {
        match input.receive(timeout=3minute) {
            <Timeout> => return 'idle'
            <Closed> => return 'closed'
            k:Key => printl"typed {k.text}"
        }
    }
}
session = (input:Channel<Key>):>'idle' | 'paid_time_over' | 'closed' => {
    let paid_until = now + 2hour                      # continuous
    match within(paid_until @idle_loop(input)) {      # the deadline keeps its own clock
        <Timeout> => 'paid_time_over'
        r => r
    }
}

$test
idle_ends_early_but_a_closed_lid_does_not = () => {
    $time.clock = time.test_clock()
    let keys = channel<Key>(4)
    parallel (
        let ended = session(keys)
        {
            time.advance(2minute)
            time.simulate_suspend(1hour)              # awake time stands still
            keys.send(Key["a"]) or_throw              # still in session: 2 awake minutes so far
            time.advance(3minute)                     # 3 awake minutes without input
        }
    )
    $expect ended =? 'idle'
}
```

```dewy
# A metrics agent flushes every second and stops after 3 s. At t = 3 s the last event, the
# flush tick and the stop are due together: try eight orders in no real time.
agent = (events:Channel<int> out:Channel<int> run_for:Duration) => {
    let sum = 0
    let flush = ticker(1s)
    let stop = now + run_for
    loop true {
        match select(@events.receive @flush.next timeout=stop) {
            n:int => sum += n
            <flush.Tick> => { out.send(sum) or_throw; sum = 0 }
            <Timeout> => break
            <Closed> => break
        }
    }
    out.send(sum) or_throw
    out.close()
}
produce = (events:Channel<int>) => loop i in [1..6] { sleep(500ms) or_throw; events.send(i) or_throw }

$test(cases=(0 1 2 3 4 5 6 7))
totals_do_not_depend_on_wake_order = (seed:int) => {
    $time.clock = time.test_clock(wake_order='shuffled' seed=seed)
    let events = channel<int>(8)
    let out = channel<int>(8)
    parallel { produce(events); agent(events out 3s) }
    let total = 0
    loop n in out total += n
    $expect total =? 21, "seed {seed}"         # fails for the seeds that wake the stop first
}
```
