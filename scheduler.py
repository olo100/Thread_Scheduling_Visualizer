from copy import deepcopy

def fcfs(processes):
    procs = sorted(deepcopy(processes), key=lambda p: p.arrival)
    time = 0
    events = []  # (pid, start, duration)
    for p in procs:
        if time < p.arrival:
            time = p.arrival
        events.append((p.pid, time, p.burst))
        p.start_times.append(time)
        time += p.burst
        p.finish_time = time
    return events, procs

def sjf_nonpreemptive(processes):
    procs = deepcopy(processes)
    time = 0
    events = []
    ready = []
    remaining = {p.pid: p for p in procs}
    while remaining:
        # add arrivals
        for p in list(remaining.values()):
            if p.arrival <= time and p.pid not in [r.pid for r in ready]:
                ready.append(p)
        if not ready:
            time = min(p.arrival for p in remaining.values())
            continue
        # pick shortest burst
        ready.sort(key=lambda x: x.burst)
        p = ready.pop(0)
        events.append((p.pid, time, p.burst))
        time += p.burst
        p.finish_time = time
        del remaining[p.pid]
    return events, procs

def round_robin(processes, quantum):
    procs = deepcopy(processes)
    time = 0
    events = []
    queue = []
    arrivals = sorted(procs, key=lambda p: p.arrival)
    i = 0
    ready = []
    remaining = {p.pid: p for p in procs}
    while True:
        while i < len(arrivals) and arrivals[i].arrival <= time:
            ready.append(arrivals[i])
            i += 1
        if not ready:
            if i < len(arrivals):
                time = arrivals[i].arrival
                continue
            else:
                break
        p = ready.pop(0)
        run = min(quantum, p.remaining)
        events.append((p.pid, time, run))
        p.remaining -= run
        time += run
        # add new arrivals
        while i < len(arrivals) and arrivals[i].arrival <= time:
            ready.append(arrivals[i])
            i += 1
        if p.remaining > 0:
            ready.append(p)
        else:
            p.finish_time = time
        if all(x.remaining == 0 for x in procs) and i >= len(arrivals):
            break
    return events, procs

# Add priority scheduling, multilevel queue, SJF preemptive similarly.
def srtf_preemptive(processes):
    # Shortest Remaining Time First (preemptive SJF)
    procs = deepcopy(processes)
    arrivals = sorted(procs, key=lambda p: p.arrival)
    time = 0
    events = []
    i = 0
    ready = []
    current = None
    last_pid = None
    last_start = None
    while True:
        # Add arrivals
        while i < len(arrivals) and arrivals[i].arrival <= time:
            ready.append(arrivals[i])
            i += 1
        # remove finished
        ready = [p for p in ready if p.remaining > 0]
        if current and current.remaining == 0:
            current.finish_time = time
            current = None
        # pick shortest remaining
        cand = None
        if ready:
            ready.sort(key=lambda x: (x.remaining, x.arrival))
            cand = ready[0]
        if not cand and i >= len(arrivals):
            # nothing left
            if current:
                # finish current
                if last_pid == current.pid:
                    events.append((current.pid, last_start, time - last_start))
                current.finish_time = time
            break
        if not cand and not current:
            # jump to next arrival
            if i < len(arrivals):
                time = arrivals[i].arrival
            continue
        # if no current, start candidate
        if not current:
            current = cand
            last_pid = current.pid
            last_start = time
        elif cand and cand.pid != current.pid and cand.remaining < current.remaining:
            # preempt
            if last_pid == current.pid:
                events.append((current.pid, last_start, time - last_start))
            current = cand
            last_pid = current.pid
            last_start = time
        # run for one time unit
        current.remaining -= 1
        time += 1
        if current.remaining == 0:
            # finished
            events.append((current.pid, last_start, time - last_start))
            current.finish_time = time
            last_pid = None
            current = None
    return events, procs

def priority_preemptive(processes):
    # Preemptive priority: smaller priority value => higher priority
    procs = deepcopy(processes)
    arrivals = sorted(procs, key=lambda p: p.arrival)
    time = 0
    events = []
    i = 0
    ready = []
    current = None
    last_pid = None
    last_start = None
    while True:
        while i < len(arrivals) and arrivals[i].arrival <= time:
            ready.append(arrivals[i])
            i += 1
        ready = [p for p in ready if p.remaining > 0]
        if current and current.remaining == 0:
            current.finish_time = time
            current = None
        # select highest priority (lowest value)
        cand = None
        if ready:
            ready.sort(key=lambda x: (x.priority, x.arrival))
            cand = ready[0]
        if not cand and i >= len(arrivals):
            if current:
                if last_pid == current.pid:
                    events.append((current.pid, last_start, time - last_start))
                current.finish_time = time
            break
        if not cand and not current:
            if i < len(arrivals):
                time = arrivals[i].arrival
            continue
        if not current:
            current = cand
            last_pid = current.pid
            last_start = time
        elif cand and cand.pid != current.pid and cand.priority < current.priority:
            # preempt due to higher priority (lower number)
            if last_pid == current.pid:
                events.append((current.pid, last_start, time - last_start))
            current = cand
            last_pid = current.pid
            last_start = time
        # run one unit
        current.remaining -= 1
        time += 1
        if current.remaining == 0:
            events.append((current.pid, last_start, time - last_start))
            current.finish_time = time
            last_pid = None
            current = None
    return events, procs

def priority_nonpreemptive(processes):
    procs = deepcopy(processes)
    procs = sorted(procs, key=lambda p: p.arrival)
    time = 0
    events = []
    ready = []
    remaining = procs.copy()
    while remaining:
        for p in list(remaining):
            if p.arrival <= time and p not in ready:
                ready.append(p)
        if not ready:
            time = min(p.arrival for p in remaining)
            continue
        ready.sort(key=lambda x: (x.priority, x.arrival))
        p = ready.pop(0)
        events.append((p.pid, time, p.burst))
        time += p.burst
        p.finish_time = time
        remaining.remove(p)
    return events, procs
