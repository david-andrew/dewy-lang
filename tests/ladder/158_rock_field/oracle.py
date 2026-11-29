"""Independent rock field simulation; run with --write to refresh expected.out."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).parent
W, H, LIFETIME = 48, 24, 14
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
MASK = (1 << 64) - 1


def command_line():
    return json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']


def delta(a, b, size):
    d = (b - a + size) % size
    return d - size if d * 2 > size else d


def apart(a, b):
    return max(abs(delta(a['x'], b['x'], W)), abs(delta(a['y'], b['y'], H)))


def sign(n):
    return (n > 0) - (n < 0)


class Game:
    def __init__(self, seed):
        self.dice = seed & MASK
        self.made = 0
        self.things = {}            # serial -> thing, while it is in the field
        self.score = 0
        self.fired = 0
        self.tally = dict(rocks=0, shots=0, missiles=0, broken=0, splits=0, retargets=0, hits=0)
        self.ship = self.put('ship', W // 2, H // 2, 0, 0, 10, 1)

    def roll(self, n):
        self.dice = (self.dice * 6364136223846793005 + 1442695040888963407) & MASK
        return (self.dice >> 33) % n

    def put(self, kind, x, y, vx, vy, hp, size):
        self.made += 1
        self.things[self.made] = dict(serial=self.made, kind=kind, x=x, y=y, vx=vx, vy=vy, hp=hp, size=size, age=0,
                                      target=None)
        return self.made

    def all_of(self, kind):
        return [s for s in sorted(self.things) if self.things[s]['kind'] == kind]

    def nearest_rock(self, at):
        best, best_d = None, 0
        for r in self.all_of('rock'):
            d = apart(at, self.things[r])
            if best is None or d < best_d:
                best, best_d = r, d
        return best

    def add_rock(self):
        x, y = self.roll(48), self.roll(24)
        vx, vy = self.roll(3) - 1, self.roll(3) - 1
        if vx == 0 and vy == 0:
            vx = 1
        size = 1 + self.roll(3)
        s = self.things[self.ship]
        if abs(delta(s['x'], x, W)) < 8 and abs(delta(s['y'], y, H)) < 6:
            y = 0
        self.put('rock', x, y, vx, vy, size, size)
        self.tally['rocks'] += 1

    def fire(self):
        s = dict(self.things[self.ship])
        dx, dy = DIRS[self.fired % 8]
        self.fired += 1
        if self.fired % 3 == 0:
            target = self.nearest_rock(s)
            m = self.put('missile', s['x'], s['y'], dx, dy, 2, 1)
            self.things[m]['target'] = target
            self.tally['missiles'] += 1
        else:
            self.put('shot', s['x'], s['y'], dx * 2, dy * 2, 1, 1)
            self.tally['shots'] += 1

    def steer(self):
        for m in self.all_of('missile'):
            t = dict(self.things[m])
            target = t['target']
            if target is None or target not in self.things:
                target = self.nearest_rock(t)
                if target is not None:
                    self.tally['retargets'] += 1
            self.things[m]['target'] = target
            if target is not None and target in self.things:
                r = self.things[target]
                self.things[m]['vx'] = sign(delta(t['x'], r['x'], W))
                self.things[m]['vy'] = sign(delta(t['y'], r['y'], H))

    def move_all(self):
        for t in self.things.values():
            if t['kind'] == 'ship':
                continue
            t['x'] = (t['x'] + t['vx'] + W) % W
            t['y'] = (t['y'] + t['vy'] + H) % H
            t['age'] += 1

    def expire(self):
        for kind in ['shot', 'missile']:
            for p in self.all_of(kind):
                if p not in self.things:
                    continue
                if self.things[p]['age'] > LIFETIME and p != self.ship:
                    del self.things[p]

    def hits(self):
        for kind in ['shot', 'missile']:
            for p in self.all_of(kind):
                if p not in self.things:
                    continue
                shot = dict(self.things[p])
                for r in self.all_of('rock'):
                    rock = dict(self.things[r])
                    if apart(shot, rock) > rock['size'] - 1:
                        continue
                    self.tally['hits'] += 1
                    hp = rock['hp'] - shot['hp']
                    self.things.pop(p, None)
                    if hp > 0:
                        if r in self.things:
                            self.things[r]['hp'] = hp
                    else:
                        self.score += 10 * rock['size']
                        self.tally['broken'] += 1
                        self.things.pop(r, None)
                        if rock['size'] > 1:
                            self.tally['splits'] += 1
                            n = rock['size'] - 1
                            self.put('rock', rock['x'], rock['y'], rock['vy'], -rock['vx'], n, n)
                            self.put('rock', rock['x'], rock['y'], -rock['vy'], rock['vx'], n, n)
                    break

    def crashes(self):
        for r in self.all_of('rock'):
            if r not in self.things:
                continue
            rock = self.things[r]
            if apart(rock, self.things[self.ship]) > rock['size'] - 1:
                continue
            self.things[self.ship]['hp'] -= rock['size']
            del self.things[r]

    def fingerprint(self):
        h = 14695981039346656037
        for kind in ['ship', 'rock', 'shot', 'missile']:
            for e in self.all_of(kind):
                t = self.things[e]
                text = f"{t['serial']} {t['kind']} {t['x']} {t['y']} {t['vx']} {t['vy']} {t['hp']} {t['size']} {t['age']};"
                for b in text.encode():
                    h = ((h ^ b) * 1099511628211) & MASK
        return h

    def digest(self):
        counts = ', '.join(f'{len(self.all_of(k))} {k}s' for k in ['rock', 'shot', 'missile'])
        return (f"{counts}; ship hp {self.things[self.ship]['hp']}, score {self.score}, "
                f"fingerprint {self.fingerprint():016x}")


def run(argv):
    opts = dict(frames=120, seed=1, every=6, fire=4, report=30)
    for arg in argv:
        key, value = arg.split('=')
        opts[key] = int(value)
    g = Game(opts['seed'])
    out = []
    ran = 0
    for frame in range(1, opts['frames'] + 1):
        if frame % opts['every'] == 1 or opts['every'] == 1:
            g.add_rock()
        if frame % opts['fire'] == 0:
            g.fire()
        g.steer()
        g.move_all()
        g.expire()
        g.hits()
        g.crashes()
        ran = frame
        if frame % opts['report'] == 0:
            out.append(f'frame {frame}: {g.digest()}')
        if g.things[g.ship]['hp'] <= 0:
            out.append(f'the ship is lost at frame {frame}')
            break
    t = g.tally
    out.append(f"{ran} frames: {t['rocks']} rocks came, {t['shots']} shots and {t['missiles']} missiles fired")
    out.append(f"{t['hits']} hits broke {t['broken']} rocks ({t['splits']} split), "
               f"missiles found {t['retargets']} new targets")
    out.append(f'final: {g.digest()}')
    return '\n'.join(out) + '\n'


def main():
    got = run(command_line())
    if '--write' in sys.argv:
        (HERE / 'expected.out').write_text(got)
    elif (HERE / 'expected.out').read_text() != got:
        sys.exit('expected.out differs from the oracle')


if __name__ == '__main__':
    main()
