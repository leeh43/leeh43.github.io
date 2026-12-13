---
title: Tide tables from scratch
date: 2026-03-02
updated: 2026-03-20
description: A tide table is a short sum of cosines. Fitting one to a month of readings from a single gauge predicts high water to within a few minutes.
tags: [tides, harmonics, python]
featured: true
cover: assets/posts/tide-tables-from-scratch/cover.svg
cover_alt: Three overlapping wave lines of different lengths on a pale background
links:
  - {label: Paper, url: "https://papers.saltmarsh.example/tide-tables"}
  - {label: Code, url: "https://code.saltmarsh.example/ines/tide-tables"}
  - {label: Project, url: "https://ines-marlow.example/tide-gauge/"}
  - {label: Discussion, url: "https://network.saltmarsh.example/posts/ines_tide-tables-activity-7412589630147258963-Qx7b"}
math: true
bibtex: |
  @article{marlow2026tide,
    title   = {{Tide Tables from a Single Gauge}},
    author  = {Marlow, Ines R. and Okafor, Tunde},
    journal = {Journal of Coastal Instruments},
    year    = {2026},
    doi     = {10.5555/s40123-026-04501-8}
  }
sources:
  - tools/fixtures (fictional)
---

The harbour office prints a tide table every December. It looks like a product of deep
astronomy, and in a sense it is, but the table itself is a short sum of cosines. This post
fits one to a month of readings from a single gauge. It is a fixture: it exists to exercise
every feature a post can use.

## The model

The water height $h(t)$ at time $t$ is a mean level plus a handful of *constituents*, each
a cosine with a known speed $\omega_k$:

$$
h(t) = h_0 + \sum_{k=1}^{K} A_k \cos(\omega_k t + \phi_k)
$$

The speeds come from the motion of the moon and the sun, so only the amplitudes $A_k$ and the
phases $\phi_k$ are unknown. A sensor that costs $5 and a logger that costs $10 are enough to
find them, and `$x$` inside code stays code. An escaped \$ is a dollar sign.

Because $\cos(a + b) = \cos a \cos b - \sin a \sin b$, the model is linear in
$A_k \cos \phi_k$ and $A_k \sin \phi_k$, which is all the fit below relies on.[^linear]

## Fitting

The fit is ordinary least squares, as in [the bucket calibration](blog/calibrating-with-a-bucket/).

```python
import numpy as np


def fit(times, heights, speeds):
    """Least-squares amplitude and phase for each constituent."""
    columns = [np.ones_like(times)]
    for speed in speeds:
        columns += [np.cos(speed * times), np.sin(speed * times)]
    solution, *_ = np.linalg.lstsq(np.stack(columns, axis=1), heights, rcond=None)
    mean, pairs = solution[0], solution[1:].reshape(-1, 2)
    return mean, np.hypot(*pairs.T), np.arctan2(-pairs[:, 1], pairs[:, 0])
```

A block without a language is left as plain text, braces and all:

```
{{ constituents }}  {% not a template %}
```

### What the fit needs

- A month of readings, so that the two main lunar constituents separate.
- Timestamps in one time zone. *Local time with daylight saving is a trap.*
- No gaps longer than a day.

### What it returns

1. The mean level $h_0$.
2. One amplitude per constituent.
3. One phase per constituent.

## Results

Four constituents carry almost all of the signal at Port Aven.

| Constituent | Period (hours) | Amplitude (m) | Share of variance |
|:--|--:|--:|--:|
| M2 | 12.42 | 1.31 | 81% |
| S2 | 12.00 | 0.44 | 9% |
| K1 | 23.93 | 0.21 | 2% |
| O1 | 25.82 | 0.15 | 1% |

![The tide gauge at low water, with the staff exposed down to the two metre mark](assets/posts/tide-tables-from-scratch/gauge.png "The gauge at low water. The staff is read by eye *and* by a pressure sensor, [as described here](blog/reading-a-wet-staff/).")

> A tide table is a promise about the moon, not about the weather.

Wind and pressure move the water too, which is why the residual matters more than the fit.

<details>
<summary>A note in raw HTML</summary>
<p>Raw HTML passes through. This small copy of the photograph gets its height from the build:</p>
<img src="assets/posts/tide-tables-from-scratch/gauge.png" alt="The same gauge, smaller" width="240">
</details>

## What it does not do

It does not predict surges, and it does not survive a gauge that moves. Both are in the
record at Port Aven, and both are the subject of a later post. The gauge's
[project page](https://ines-marlow.example/tide-gauge/) and its
[live readings](https://ines-marlow.example/tide-gauge/live.html) are a separate site at this
site's own address, so the build leaves those links alone.

[^linear]: This is the same trick as fitting a line: the unknowns enter linearly, so one
    matrix solve is enough. Heights are relative to chart datum throughout.
