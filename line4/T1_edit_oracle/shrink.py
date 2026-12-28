"""Make a failing command list shorter. A failure test is fails(commands) -> bool."""

from __future__ import annotations


def shrink_commands(commands, fails):
    current = list(commands)
    if not fails(current):
        return current
    changed = True
    while changed:
        changed = False
        # drop one command at a time
        i = 0
        while i < len(current):
            trial = current[:i] + current[i + 1:]
            if trial and fails(trial):
                current = trial
                changed = True
            else:
                i += 1
        # drop a prefix
        for n in range(1, len(current)):
            trial = current[n:]
            if fails(trial):
                current = trial
                changed = True
                break
        # drop a suffix
        for n in range(len(current) - 1, 0, -1):
            trial = current[:n]
            if fails(trial):
                current = trial
                changed = True
                break
    return current
