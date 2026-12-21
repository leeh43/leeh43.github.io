---
title: Can small models tell us which data is worth scaling?
date: 2026-12-21
description: I built Scaling Ladder Agent on a Mac. The largest model improved on all 44 projects, yet a forecast of zero improvement beat my scaling law.
tags: [scaling-laws, pretraining, data-mixtures]
cover: assets/posts/scaling-ladder-agent/cover.png
cover_alt: "Scaling Ladder Agent. A ring of blue and green blocks shows the two sources of training data."
featured: false
links:
  - {label: GitHub, url: https://github.com/leeh43/scaling-ladder-agent}
  - {label: Replay, url: assets/posts/scaling-ladder-agent/replay.html}
  - {label: Video, url: assets/posts/scaling-ladder-agent/scaling-ladder-straight.mp4}
draft: false
sources:
  - NanoAgent-PreTrain, SCALING_LADDER_BLOG.md
  - NanoAgent-PreTrain, S4_FIXED20_81043.md and M2_REPETITION_REPLICATION.md
  - Scaling Ladder Agent, docs/EVIDENCE.md and docs/FLASH_PLAN.md
---

<figure data-scaling-ladder class="film">
<video id="orbit" width="1920" height="1080" playsinline muted loop controls preload="metadata" poster="assets/posts/scaling-ladder-agent/cover.png" src="assets/posts/scaling-ladder-agent/scaling-ladder-straight.mp4" aria-label="A 28-second journey from one mix of training data to a forecast for a larger model"></video>
<figcaption><b>Orbit · 28 s</b> From one training mix to a forecast for a larger model. Each path follows one of 44 projects. <a href="assets/posts/scaling-ladder-agent/scaling-ladder-straight.mp4" download>Download MP4 ↓</a></figcaption>
</figure>

Our largest model took a day to train. Before starting it, I had a choice between two predictions. One said loss would fall by about a third. The other said the extra compute would buy us nothing. The second prediction came closer.

That matters when choosing training data. Suppose we want an AI that can pick up a new tool quickly and still use the tools it already knows. With one more week of training, should we show it more instruction manuals or more examples of people using tools?

We can afford to try both recipes on small models. The expensive question is whether the winner will still be ahead at a larger size. I built **Scaling Ladder Agent** to make that bet testable. It checks what data each model will actually see and records a prediction before the biggest result comes in.

I started with a simpler test. **Could I predict the next model’s score even if I kept the recipe the same?** First, I had to work out why the training curves were steering me toward the wrong data.

## 1. The training curve picked the wrong data

In pretraining, an AI learns by predicting the next piece of text, called a token. A training example might be a conversation in which a coding agent opens a file, reads an error message and tries a fix. We can measure how surprised the model is by what happens next. We call that number *loss*. Lower is better.

We took a model with about ten million adjustable parameters and gave it the same budget two ways.

- **Four passes.** Show it 344 passages. Shuffle them and go through the collection three more times.
- **One pass.** Start with those same 344 passages. Spend the remaining budget on 1,032 fresh ones.

Both models made exactly **10,670,968 training predictions** in 688 updates. Within each pair they started from the same random weights. We matched the source and active token count in each paired window. Then we ran the comparison from two more random starts.

In the final quarter of training, the model seeing familiar passages had lower loss every time. If we had stopped reading there, we would have picked repetition.

<figure data-scaling-ladder hidden id="pair" class="interactive">
<div class="line"><h3>Which model would you keep?</h3>
<div class="modes" role="group" aria-label="Where the score was measured"><button aria-pressed="true" data-index="0">Late training</button><button aria-pressed="false" data-index="1">Unseen text</button></div></div>
<div id="pair-grid"></div>
<p id="pair-copy" aria-live="polite"></p>
<figcaption><b>Fig. 1</b> Loss in nats per token. Lower is better. Each row compares models starting with identical weights. The training view averages the last 172 updates. The other view uses the same development text for both models.</figcaption>
</figure>

| Mean loss across three starts | Four passes | One pass |
| --- | ---: | ---: |
| Last quarter of training | 3.6664 | 3.9061 |
| Unseen development text | 3.9469 | 3.9022 |

On text from 44 other software projects, **the fresh examples won all three times**. The average advantage was 0.0446 nats per token. A descriptive 95% interval across the three paired starts ran from 0.0145 to 0.0747. Three starts leave considerable uncertainty.

The explanation needs some care. The model seeing fresh material encountered 726 training repositories. Its counterpart saw 265. The later training passages also differed. This experiment tells us what happened when we spent the same budget on a wider selection. It cannot isolate the cost of repetition from the benefit of coverage.

That changed how we built the ladder. We now count how often each source will be used *before* choosing the model sizes.

## 2. How a data mix can break a ladder

A **data mix** is the share of training tokens that comes from each source. A **scaling ladder** is a series of models trained at increasing sizes under a common recipe. To compare two mixes, we want both to run on the same steps with the same budget at each step.

Take the manuals and worked examples from the opening. Suppose we have 100 million distinct tokens of worked examples and plenty of manuals. If examples account for 10% of training, we can train on a billion tokens before we run out. Raise their share to 20% and that limit falls to 500 million.

<figure data-scaling-ladder hidden class="interactive" id="supply">
<div class="line"><h3>When do we run out of fresh examples?</h3><span class="tag">Illustration</span></div>
<div class="line"><label for="mix-share">Share from worked examples</label><output id="percent" for="mix-share">20%</output></div>
<input type="range" min="10" max="50" step="5" value="20" id="mix-share">
<div class="tape" aria-hidden="true"><div id="guides"></div><div id="fresh"></div><div id="again"></div></div>
<div class="keys"><span>Manuals</span><span>Fresh examples</span><span>Repeated examples</span></div>
<p id="mix-copy" aria-live="polite"></p>
<figcaption><b>Fig. 2</b> Each model has room for a billion tokens. Move the slider to see how the share you choose changes the number you have to reuse. This example assumes enough manuals for every mix.</figcaption>
</figure>

If we insist on a billion tokens in both runs, one mix now repeats examples while the other sees them once. If the winner changes, what did we learn about the mix?

We ran into a quieter version of the problem on real data. We gave a small model the start of a training stream, then gave a larger model a longer stretch of the same stream. The share of one source rose from **38.96% to 43.42%**. We had changed the recipe just by moving the stopping point.

Even matching the number of tokens left another problem. Short passages leave empty space in a training batch. Processing that space still costs compute. Across 128 trial orderings, our first allocation method never produced a complete matched ladder. Pairing windows by active length and filling complete batches passed 128 out of 128 fresh orderings. That was a scheduling test. Neither hypothetical mix has a performance score.

## 3. The forecast we got wrong

For the four-size study we used one mix of [NVIDIA Open-SWE-Traces Flash](https://huggingface.co/datasets/nvidia/Open-SWE-Traces/tree/ff9795fd83e47a856aacbbe8c3775ba5ec3100c8). About 42% of training targets came from Scale-SWE and 58% from SWE-rebench-v2. Both sources contain coding-agent interactions. This is a separate experiment from the short repetition study.

Each model started from random weights. We gave larger models more data, aiming for 20 prediction targets per parameter. That was a way to keep the comparison consistent. We have yet to establish the best ratio for this setting.

| Model | Parameters | Training targets | Development loss |
| --- | ---: | ---: | ---: |
| S1 | 4.73M | 94.5M | 3.000 |
| S2 | 10.04M | 200.9M | 1.541 |
| S3 | 18.90M | 378.0M | 1.219 |
| S4 | 32.48M | 649.7M | 1.052 |

The first two scores fell steeply. Extending a straight line through them on a plot of loss against log training compute gave a prediction of **0.396** for S3. A skeptic who expected no improvement would have guessed **1.541** again.

S3 scored **1.219**. Every one of the 44 development projects improved. Yet the skeptic came closer. We expected a 74% drop in loss from S2. We got 21%.

That is the difference between knowing which way a curve points and knowing how much a bigger run will buy.

## 4. We wrote down the next prediction first

After seeing the miss, we changed the forecast. We fitted a power curve to the first three measurements and saved its prediction before training S4. We also kept the skeptic’s guess.

**The power law predicted 0.823. The skeptic predicted 1.219.** I scored each forecast by its absolute distance from the result, in nats per token. You can inspect the [frozen inputs](assets/posts/scaling-ladder-agent/frozen.json) and [S4 measurement](assets/posts/scaling-ladder-agent/held.json).

The film plots both loss and compute on logarithmic axes. That makes a power law look straight. Switching to a linear loss axis bends the line while leaving both predictions unchanged.

<figure data-scaling-ladder hidden class="interactive" id="forecast">
<div class="line"><h3>Can the forecast beat the skeptic?</h3><button id="reveal" hidden aria-pressed="false">Reveal S4</button></div>
<div class="line"><span>Axis scales</span>
<div class="modes" role="group" aria-label="Plot scales">
<button type="button" data-axis="log" aria-pressed="true">Log–log</button>
<button type="button" data-axis="linear" aria-pressed="false">Linear loss</button>
</div></div>
<div id="plot"></div>
<div class="keys"><span>Measured</span><span>Power-law fit</span><span>Repeat S3</span></div>
<p id="score-copy" aria-live="polite"></p>
<figcaption><b>Fig. 3</b> The blue line is the power law fitted to S1–S3 before training S4. Its log–log slope of −0.3188 implies about 19.8% lower fitted loss per doubling of compute. The green square repeats S3’s score at S4. The dots are measurements.</figcaption>
<details><summary>How we fixed the forecast</summary>
<p>We fit a straight line to log loss against log training FLOPs, weighting each of the first three runs equally. The fitted exponent was −0.31884. We committed the inputs before training the last model, then checked the hash. The test uses absolute error. The SHA-256 below covers the original forecast record serialized as compact JSON with sorted keys.</p>
<code>3eea42738a0089d109cfec5c40e5e4ab9e802833b2fce37a21a214feeca6eb66</code>
</details>
</figure>

**S4 scored 1.052. The skeptic won again.** The power law missed by 0.229 nats per token. Repeating the previous score missed by 0.167.

Relative to the measured S3 score, the fit predicted a **32.5%** reduction in loss. We got **13.7%**. S4 improved on all 44 projects. It used 2.84 times as much training compute as S3 and took about 24½ hours on my Mac.

## 5. What the flattening tells us

The blue line is straight by construction. Look at the dots. The first step down is steep. Each later step is shallower. Some of that is easy to explain. The first jump in compute was almost fivefold, and the last was less than threefold.

To compare those unequal steps, I calculated the **loss reduction per doubling of training compute** implied by each pair of neighboring models. Each percentage summarizes the slope between two measurements. We did not train extra models at the exact doublings.

| Step | Compute | Loss drop | Per doubling |
| --- | ---: | ---: | ---: |
| S1→S2 | 4.98× | 48.6% | 25.0% |
| S2→S3 | 3.53× | 20.9% | 12.1% |
| S3→S4 | 2.84× | 13.7% | 9.3% |

**Even on equal terms, the gains shrank.** On 36 of the 44 projects, the last step bought less improvement per doubling than the middle step. The other eight improved faster. An average alone would hide that split.

The warning was visible before S4. The return per doubling had already fallen from 25.0% to 12.1%. Fitting one slope across all three sizes carried some of the steep initial gain into the forecast. S4 alone consumed 68% of the four models’ training compute. That is when a small forecasting mistake gets expensive.

After seeing S4, I tried extending just the S2–S3 slope. That gives **1.004**, much closer to the measured **1.052**. This is a hindsight check. The original forecast still lost. What I would have liked the agent to tell me before that run was that two plausible choices of slope gave such different answers.

Four sizes leave the cause open. The smallest model may have struggled with even the easy patterns. The training recipe may suit some sizes better than others. The data may offer diminishing returns. With one complete seed, one mix and a development panel reused from earlier studies, I cannot separate those explanations or conclude that scaling has hit a ceiling.

## 6. Why build an agent for this?

[RegMix](https://arxiv.org/abs/2407.01492) has already shown how to use small models to predict promising mixtures. [DataDecide](https://proceedings.mlr.press/v267/magnusson25a.html) gives us a useful reason to be skeptical. None of the eight scaling-law methods it evaluated beat the best trade-off between cost and decision quality from using a single model size.

Consider two mixes. If both forecasts are too optimistic by the same amount, their errors cancel when we compare them. If the early winner flattens faster than its rival, the ranking can reverse. **A useful agent has to test whether the advantage survives scale.** A good-looking line for either mix cannot answer that question.

Today the agent checks the comparison before training. Give it your data inventory and compute ceiling. It checks for overlapping development families and duplicate windows, counts eligible tokens, and rejects plans that drift too far from your intended mix or exceed the budget. You can see exactly which check rejected a larger size.

For our two coding sources, try changing the share of Scale-SWE from 40% to 60% and filling the rest with SWE-rebench-v2. The [plan for those two mixes](https://github.com/leeh43/scaling-ladder-agent/blob/main/docs/FLASH_PLAN.md) calls for eight training runs. It holds the data budget fixed within each pair. The two mixes share 80% of their prediction targets, so most of the data stays exactly the same.

Suppose we decide that a gap of 0.01 nats per token is the smallest one worth acting on. The agent withholds a recommendation unless the three smaller pairs and the forecast all favor the same mix by more than that margin. The largest pair then tests the recommendation.

That plan is a dry run. The four measured models above all used **one mix**. We still have to find out whether the agent can pick a better one.

## 7. Try the agent on your data

You can [replay the four measurements](assets/posts/scaling-ladder-agent/replay.html) in your browser. Reveal S4 and switch to **44 repositories** to see how the slopes differ across projects. The [calculation notes](https://github.com/leeh43/scaling-ladder-agent/blob/main/docs/EVIDENCE.md) explain how to reproduce the per-doubling gains.

[Download the agent and measurements](assets/posts/scaling-ladder-agent/scaling-ladder-agent.zip) or [browse the code on GitHub](https://github.com/leeh43/scaling-ladder-agent). Extract the ZIP and open the folder containing `SKILL.md`. These commands run offline on a CPU with Python 3.11 or newer and its standard library.

```sh
python3 -B -m scaling_ladder demo --reveal
python3 -B -S audit.py
python3 -B -m scaling_ladder pair example --out walkthrough
python3 -B -m scaling_ladder pair next walkthrough/plan
```

The audit prints the three per-doubling gains and checks the project counts. Then open `walkthrough/plan/PLAN.md`. The example has enough tokens in total, but one source falls 68,560 predictions short. See which four smaller sizes fit without repeating data or changing either mix.

For your own comparison, follow the [two-mix guide](https://github.com/leeh43/scaling-ladder-agent/blob/main/PAIRING.md). The agent hands your trainer the model configurations, ordered windows and stopping points. It checks the records your trainer returns. It relies on the identities and counts you report, so near-duplicate text and incorrect training records can still slip through.

## 8. How I want the agent to improve

On the next independent ladder, I would have the agent record three predictions before opening the largest pair. One would use the full curve, one would extend only the most recent slope, and one would carry the previous gap forward. If they disagree about which mix to use, I want to see that disagreement before committing the budget.

Across fresh comparisons, I would track how often each rule picks the winner, how far it misses the gap, and what it costs to get an answer. I would also count how often the agent declines to choose. The simplest competitor gets the same budget to spend on one well-chosen model size per mix.

Return to the new tool. I would give models trained on different mixes the same small amount of practice with a tool that none had seen. Then I would count how many examples each needed to use it reliably, and how well each could still use its old tools.

Before training the largest pair, I would ask the agent to commit to three answers. **Which mix will help? By how much? What might get worse?**

That is the test I care about. If the ladder cannot improve the decision over the simpler experiment, I would spend the compute on the simpler experiment.

## 9. Research notes

The four-size study ran on one Apple M5 Pro using PyTorch Metal. Each update uses two windows of 8,192 positions. The development score averages natural-log loss over 330,332 valid predictions in 44 repositories. We split by repository, filtered, tokenized, masked and aggregated the data. Some boilerplate recurs across splits. NVIDIA distributes the Flash source under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The [measurements and compute ledger](https://github.com/leeh43/scaling-ladder-agent/blob/main/docs/EVIDENCE.md) cover all four sizes. S4 reduced loss by 0.1670 nats per token relative to S3. A paired 95% interval from 5,000 resamples of whole projects ran from 0.1572 to 0.1770. It captures variation across projects for these fitted models. The four fits used an estimated 482.00 PFLOPs including smoke checks and scoring. The broader comparison series reached 614.61 PFLOPs including earlier attempts. Those totals overlap.

You can download the [repetition results](assets/posts/scaling-ladder-agent/repetition.csv), [four-size results](assets/posts/scaling-ladder-agent/flash.csv) and [project measurements](assets/posts/scaling-ladder-agent/measurements.json).
