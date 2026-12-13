"""Figures across several runs of the same building, one run per seed (assumption D7)."""

from dataclasses import dataclass

from elevator.simulation import SimulationResult


@dataclass(frozen=True)
class AcrossRuns:
    """One scheduler over several runs."""

    scheduler: str
    runs: int
    average_total: float  # the average of the runs' average total times
    lowest_run: float
    highest_run: float
    average_p95_total: float
    best_possible_average: float  # averaged over the runs; the same for every scheduler
    best_in: int  # runs where this scheduler had the lowest average total (ties count for each)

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
        averages = [s.total_average for s in summaries]
        best_in = sum(
            summary.total_average == min(result.summary.total_average for _, result in run)
            for summary, run in zip(summaries, runs)
        )
        figures.append(AcrossRuns(
            scheduler=name,
            runs=count,
            average_total=sum(averages) / count,
            lowest_run=min(averages),
            highest_run=max(averages),
            average_p95_total=sum(s.total_p95 for s in summaries) / count,
            best_possible_average=best_possible,
            best_in=best_in,
        ))
    return figures
