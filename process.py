class Process:
    def __init__(self, pid, arrival, burst, priority=0):
        self.pid = pid
        self.arrival = arrival
        self.burst = burst
        self.remaining = burst
        self.priority = priority
        self.start_times = []
        self.finish_time = None

    def to_dict(self):
        return {"pid": self.pid, "arrival": self.arrival, "burst": self.burst, "priority": self.priority}

    @staticmethod
    def from_dict(d):
        return Process(d["pid"], int(d["arrival"]), int(d["burst"]), int(d.get("priority", 0)))
