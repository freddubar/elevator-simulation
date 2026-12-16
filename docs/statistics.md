# The paired t-test, worked through

How far to trust [the comparison in 4.1](../README.md#41-the-three-schedulers-compared), worked through: is Lowest Added Time's lead bigger than chance?

**Is the difference bigger than chance? The paired t-test.** In each pattern, the 10 runs give 10 pairs: the same passengers under Lowest Added Time and under the other scheduler. The test looks at the 10 gaps between their average totals.

| Lowest Added Time against | Average gap per run | 95% confidence interval | t | p |
|---|---:|---:|---:|---:|
| Nearest Car, morning | 23.32 shorter | 20.89 to 25.75 | 21.71 | below 0.001 |
| Round Robin, morning | 27.79 shorter | 26.00 to 29.57 | 35.24 | below 0.001 |
| Nearest Car, evening | 11.75 shorter | **9.41 to 14.10** | 11.33 | below 0.001 |
| Round Robin, evening | 24.92 shorter | 22.57 to 27.26 | 24.04 | below 0.001 |
| Nearest Car, lunchtime | 18.40 shorter | 14.68 to 22.12 | 11.19 | below 0.001 |
| Round Robin, lunchtime | 27.38 shorter | 25.47 to 29.29 | 32.45 | below 0.001 |

**One row worked through: Lowest Added Time against Nearest Car, evening**, the row whose range starts lowest. Each of the 10 runs (seeds 1 to 10) is run under both schedulers, and the gap is Nearest Car's average total minus Lowest Added Time's, worked out before rounding (so a gap can differ by 0.01 from the two figures above it):

| Seed | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Lowest Added Time | 57.85 | 57.01 | 58.48 | 62.31 | 63.18 | 61.44 | 64.07 | 64.14 | 59.53 | 61.99 |
| Nearest Car | 74.69 | 70.54 | 71.11 | 73.63 | 70.19 | 73.96 | 79.38 | 71.19 | 72.02 | 70.82 |
| Gap | 16.84 | 13.53 | 12.64 | 11.32 | 7.02 | 12.52 | 15.31 | 7.05 | 12.49 | 8.83 |

1. **The average gap.** The 10 gaps add up to 117.537 (before each is rounded); divided by 10, that is **11.7537** time steps.
2. **How much the gaps vary.** They run from 7.02 to 16.84. Their standard deviation, the usual measure of how far gaps sit from their average, is **3.2806** time steps.
3. **The standard error** is how much the average of 10 gaps would move if 10 other runs were drawn. Averaging cancels part of the scatter, so it is the scatter divided by the square root of the number of runs: 3.2806 ÷ √10 = 3.2806 ÷ 3.1623 = **1.0374** time steps.
4. **t** is the average gap counted in standard errors: 11.7537 ÷ 1.0374 = **11.33**. The gap is 11 times the amount by which the luck of the draw typically moves it.
5. **The 95% confidence interval** is the average gap give or take 2.2622 standard errors: 11.7537 ± 2.2622 × 1.0374 = 11.7537 ± 2.3468, so **9.41 to 14.10** time steps.
   - **Why 2.2622.** Draw 10 other runs and the average gap comes out a little different. Do it many times, and count how far each average lands from the true average gap (the one endless runs would give), in standard errors, each set's worked out from its own 10 gaps: those distances pile up in a bell curve, the first picture below. 95 in 100 land within 2.2622 of the middle. So a range of 2.2622 standard errors either side of the average holds the true gap 95 times in 100: of 100 sets of 10 runs, about 95 give a range that holds it, and 5 miss. Our set gives 9.41 to 14.10. The 95 in 100 is about the method, not a chance that this one range holds the true gap.
   - **What 1.96 is.** The same number for the normal curve, the textbook bell curve: 95 in 100 land within 1.96 of its middle. It is the number to use when the true scatter of the gaps is known. Here it is not: the standard error is worked out from only 10 gaps and can come out too small, so the curve for 10 runs, Student's t curve (9 degrees of freedom: 10 − 1), is fatter at the ends, and its middle 95 in 100 reach out to 2.2622. The more runs, the better the guess at the scatter, and the closer the number comes to 1.96: with 50 runs it is 2.01.

   ![A bell curve of where the average of 10 gaps lands, counted in standard errors from the true average gap, each set's standard error worked out from its own 10 gaps. The solid curve is for 10 runs (Student's t curve, 9 degrees of freedom): its shaded middle, from −2.26 to +2.26, holds 95 in 100 of the averages, and 2.5 in 100 land beyond each end. The dashed curve, the normal curve, is for when the true scatter is known: a little taller in the middle and thinner at the ends, its middle 95 in 100 reach only from −1.96 to +1.96. In the evening row against Nearest Car, our set's standard error is 1.0374 time steps, so 2.26 of them are 2.35 time steps.](figures/bell-curve.svg)

6. **p** asks: if Lowest Added Time and Nearest Car were in fact equally good, so that the true gap is 0, how often would 10 runs give a t as far from 0 as 11.33, or farther, either way? If they were, t would land on the same bell curve, centred on 0 (the second picture). Out at 11.33 the curve is flat on the line: p = **0.0000013**, about 1 chance in 800,000.
   - **The usual line is p = 0.05.** At t = 2.26, p would be 0.05, 1 chance in 20: if the two were equally good, a t beyond 2.26 either way would still come up 5 times in 100. Below 0.05, a result is called statistically significant. 11.33 is far beyond it.
   - **What p is not.** It is not the chance that the two schedulers are equally good. It is how surprising these 10 runs would be if they were.
   - **Read it as a rough figure.** That far out, p leans on the gaps scattering like a bell curve, which 10 runs cannot confirm: read it as far below 0.001 (1 in 1,000), not as exactly 1 in 800,000.

   ![If Lowest Added Time and Nearest Car were equally good, the true gap would be 0, and the t of 10 runs would land on the same bell curve, centred on 0. Its two ends beyond −2.26 and +2.26 are shaded: 5 in 100 land there, 2.5 at each end, which is p = 0.05. The t of our 10 runs, 11.33, is marked far to the right, where the curve is flat on the line: a t this far from 0, either way, comes up 0.0000013 of the time, about 1 in 800,000. That is p.](figures/bell-curve-p.svg)

- **Every row, read the same way.** The range, t and p are one test read three ways, and all six rows read the same:
  - **Even the lowest end of every range is above 9 time steps**: 0, "equally good", is far outside every range.
  - t is 11 to 35, far beyond 2.26, the line for p = 0.05.
  - Every p is below 0.001. Six comparisons are made at once, which gives luck six chances to make one look good; the usual allowance for that multiplies each p by 6, and every p is still below 0.001. The ranges are not widened for it.
- **What it does not show.** It says the gap is not the luck of which random runs were drawn, in this building with this traffic generator. It says nothing about a real building's traffic, or other buildings (those are in [4.2](../README.md#42-in-other-buildings)). It also assumes the 10 gaps scatter roughly like a bell curve, which 10 runs cannot confirm. Counting wins (the coin) needs no such assumption, and says the same.
- **Are 10 runs enough?** For this conclusion, yes. On 50 runs per pattern (`python3 -m elevator compare --seeds 50`), the t-test says the same, with ranges less than half as wide (Nearest Car, morning: 21.86 to 23.82, against 20.89 to 25.75 with 10) and t above 26 in every row. With 50 runs the bell-curve assumption also matters much less: an average of 50 gaps scatters close to a bell curve unless a few gaps lie far out from the rest. The 50 runs include the 10 above, so this adds runs; it is not a separate check.

*How it was run:* `python3 -m elevator compare --seeds 10` prints one paired t-test line under each table, for each of the other two schedulers.
