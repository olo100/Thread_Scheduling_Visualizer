# Simple wrapper module to maintain import compatibility
from scheduler import fcfs, sjf_nonpreemptive, round_robin, srtf_preemptive, priority_preemptive, priority_nonpreemptive

__all__ = ["fcfs", "sjf_nonpreemptive", "round_robin", "srtf_preemptive", "priority_preemptive", "priority_nonpreemptive"]
