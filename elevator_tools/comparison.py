"""Figures across several runs of the same building, one run per seed (assumption D7)."""

from dataclasses import dataclass

from elevator.simulation import SimulationResult


@dataclass(frozen=True)
class AcrossRuns:
    """One scheduler over several runs."""

    scheduler: str
    runs: int
    average_wait: float  # the average of the runs' average waits
    average_total: float  # the average of the runs' average total times
    worst_wait: float  # each run's longest wait, averaged over the runs
    worst_total: float  # each run's longest total time, averaged over the runs
    shortest_wait: int  # the shortest wait in any run
    shortest_total: int  # the shortest total time in any run
    median_wait: float  # the runs' median waits, averaged
    left_behind: float  # times someone was left behind per run, averaged
    best_possible_average: float  # averaged over the runs; the same for every scheduler
    best_in: int  # runs where this scheduler had the lowest average total (ties count for each)

    @property
    def average_in_elevator(self) -> float:
        return self.average_total - self.average_wait

    @property
    def vs_best(self) -> float:
        return self.average_total / self.best_possible_average


def across_runs(runs: list[list[tuple[str, SimulationResult]]]) -> list[AcrossRuns]:
    """`runs` holds, for each seed, every scheduler's result on that seed's requests."""
    count = len(runs)
    best_possible = sum(run[0][1].summary.best_possible_average for run in runs) / count
    figures = []
    for i, (name, _) in enumerate(runs[0]):
        summaries = [run[i][1].summary for run in runs]
        best_in = sum(
            summary.total_average == min(result.summary.total_average for _, result in run)
            for summary, run in zip(summaries, runs)
        )
        figures.append(AcrossRuns(
            scheduler=name,
            runs=count,
            average_wait=sum(s.wait_average for s in summaries) / count,
            average_total=sum(s.total_average for s in summaries) / count,
            worst_wait=sum(s.wait_max for s in summaries) / count,
            worst_total=sum(s.total_max for s in summaries) / count,
            shortest_wait=min(s.wait_min for s in summaries),
            shortest_total=min(s.total_min for s in summaries),
            median_wait=sum(s.wait_median for s in summaries) / count,
            left_behind=sum(s.left_behind for s in summaries) / count,
            best_possible_average=best_possible,
            best_in=best_in,
        ))
    return figures
