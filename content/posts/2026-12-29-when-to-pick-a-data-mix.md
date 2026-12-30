---
title: How early can you pick a data mix?
date: 2026-12-29
description: Two training runs take ten hours each. I have twelve. Can I try both, finish one, and still keep the better model?
tags: [scaling-laws, pretraining, data-mixtures]
cover: assets/posts/when-to-pick-a-data-mix/cover.png
cover_alt: "Blue model A and orange model B read different training data. Which would you keep training?"
links:
  - {label: Part 1, url: blog/scaling-ladder-agent/}
  - {label: Agent, url: assets/posts/when-to-pick-a-data-mix/scaling-ladder-agent-0.8.0-rc3.zip}
  - {label: Video, url: assets/posts/when-to-pick-a-data-mix/keep-training.mp4}
draft: false
sources:
  - NanoAgent-PreTrain, KEEP_TRAINING.md, MIX_HORIZON.md and TRAINING_DURATION.md
  - NanoAgent-PreTrain, p8a-flash-duration-001, p8a-mix-horizon-score-001 and p8a-flash-horizon-plan-001
  - Scaling Ladder Agent 0.8.0-rc3, HORIZON.md
  - Magnusson et al., DataDecide, ICML 2025
---

In [Part 1](blog/scaling-ladder-agent/), my largest model took about a day to train on my Mac. I wanted to try two different data mixes next. Should one source of coding examples make up 40% of the training data or 60%?

Testing both mixes at four model sizes meant eight runs. At the largest size alone, I’d spend a whole day training a model I might throw away.

That’s why I wanted to pick early. **The less I spend on a losing recipe, the more recipes I can afford to try.**

Imagine I have one machine for twelve hours. Each recipe takes ten hours to train. I can finish one without testing the other. Or I can try both for two hours each, then spend the remaining eight finishing the leader.

<figure data-mix-horizon class="mix-budget" id="budget">
<div class="mix-heading"><strong>What fits in twelve hours?</strong><span>One machine</span></div>
<div class="mix-track"><b>Keep</b><span><i></i></span><b>10 h</b></div>
<div class="mix-track mix-cut"><b>Stop</b><span><i></i></span><b id="cut-time">2 h</b></div>
<label for="decision-hour" hidden>Compare after <output id="hour-label" for="decision-hour">2 hours</output> per run</label>
<input type="range" id="decision-hour" min="1" max="10" step="1" value="2" hidden>
<p id="hour-cost" aria-live="polite">12 hours used. Finishing both would take 20 hours.</p>
<figcaption><b>Fig. 1.</b> A hypothetical budget. The two solid blocks show time spent. The striped part shows the work I skip if I stop one run. Each run can continue from its checkpoint.</figcaption>
</figure>

In Figure 1, waiting just one more hour per run puts me over budget. But if I pick too soon, I might spend the next eight hours training the wrong model.

## 1. The run I would have stopped

In Part 1 I used three small models to predict how much better the fourth would be at predicting new text. The curve predicted a 32.5% drop in loss. I got 13.7%. Could I still pick the better recipe even if I got the size of the gain wrong?

I’d given each model about 20 prediction targets per parameter (TPP). That made the four sizes comparable. With only one measurement per size, I couldn’t tell whether a lead at that point would last.

I went back to two other runs of my smallest model. Same 4.73 million parameters. Same coding examples, in the same order. Only the random starting weights differed. I checked how well each run predicted the next token on 44 unfamiliar software projects. Lower loss means better predictions.

| Training so far | Run 1 | Run 2 |
| --- | ---: | ---: |
| About 50 TPP | **2.318** | 2.364 |
| About 100 TPP | 2.116 | **1.376** |

I would have kept Run 1. Both models improved on every project over the next 235 million training targets. Run 2 improved **4.9 times as much** and finished ahead.

If I’d changed the mix along with the starting weights, I could have told a convincing story about the better mix at either checkpoint. The two stories would have contradicted each other. **I hadn’t changed the mix at all.**

That gave me two rules for the next experiment. Start each pair from identical weights. Write down which run I’d keep before I see how either finishes.

## 2. What I added to Scaling Ladder Agent

In Part 1, the agent saved a forecast before I trained the last model. The new command, **`horizon`**, saves a choice at a fixed model size.

- **`horizon freeze`** checks the trainer’s records for matching starting weights, training budgets and evaluation data. It saves the lead and a decision for each paired start. Keep A, keep B or wait.
- **`horizon score`** checks that both later records point back to the saved model and optimizer states. It shows whether the choice held up, how much extra loss it would have cost and how much training compute it would have used.

There’s a catch. **To test my stopping rule, I have to finish the run I would have stopped.** Otherwise I’ll never know when I threw away the winner.

## 3. Would you stop B?

I needed completed runs with different training data. [Magnusson and colleagues](https://proceedings.mlr.press/v267/magnusson25a.html) had already trained them for DataDecide. I replayed 20 recipes at one model size, 530 million parameters. I compared them about 19% of the way through training and again at the finish.

<figure data-mix-horizon class="mix-film" id="film">
<div class="mix-player">
<video id="mix-video" width="1920" height="1080" controls playsinline preload="none" poster="assets/posts/when-to-pick-a-data-mix/cover.png" src="assets/posts/when-to-pick-a-data-mix/keep-training.mp4" aria-label="Which AI would you keep training? A 29-second film with on-screen text and instrumental music."></video>
<button id="mix-play" hidden type="button" aria-controls="mix-video" aria-label="Play the 29-second film"><span>Play</span> 0:29</button>
</div>
<figcaption><b>Which AI would you keep training?</b> · 29 seconds · <a href="assets/posts/when-to-pick-a-data-mix/keep-training.mp4" download="Scaling-Ladder-Agent-Part-2.mp4">Download the video</a></figcaption>
<details><summary>Read the film transcript</summary>
<p>Two AI models of the same size learn from different data. At 19% of training, blue A leads on new text. Its loss is 3.201 against orange B’s 3.251. Lower is better. Would you stop B to save money?</p>
<p>Both kept training. At the finish A scores 2.966 and B scores 2.936. Stopping B would have cost us the winner. The early pick lost in 6 of 190 comparisons. Scaling Ladder Agent lets you replay past runs to see when you’d have dropped the winner.</p>
</details>
</figure>

In Part 1, I proposed a minimum lead of 0.01 nats per token for choosing a mix across sizes. I borrowed that margin for a simpler test at one size. Wait if the average loss gap is at most 0.01. Otherwise, take the leader.

In Figure 2, try the film pair first. Then try **Close call** to see what happens when the agent waits.

<figure data-mix-horizon class="mix-replay" id="replay">
<div class="mix-heading"><strong>Which recipe would you finish?</strong><span>DataDecide · 530M</span></div>
<div id="mix-interactive" hidden>
<div class="mix-controls" role="group" aria-label="Example pairs"><button data-case="reversal" aria-pressed="true">Film pair</button><button data-case="defer" aria-pressed="false">Close call</button><button data-case="blend" aria-pressed="false">Two blends</button></div>
<div class="mix-names"><span><b>A</b> <span id="recipe-a"></span></span><span><b>B</b> <span id="recipe-b"></span></span></div>
<div class="mix-results" aria-live="polite" aria-atomic="true"><div><span>Early lead</span><strong id="first-score"></strong></div><div><span>Agent’s choice</span><strong id="early-choice"></strong></div><div><span>Final lead</span><strong id="last-score"></strong></div></div>
<button id="mix-reveal" aria-expanded="false" aria-controls="mix-explanation">Reveal the finish</button>
<p id="mix-explanation" aria-live="polite"></p>
<details id="mix-explore"><summary>Explore all 190 pairs and 11 domains</summary><label for="mix-select">Training recipes</label><select id="mix-select"></select><table><thead><tr><th>Domain</th><th>Early lead</th><th>Final lead</th></tr></thead><tbody id="mix-scores"></tbody></table></details>
</div>
<div id="mix-fallback"><table><thead><tr><th>Film pair</th><th>At 19%</th><th>At finish</th></tr></thead><tbody><tr><th>A · Filtered DCLM</th><td>3.201</td><td>2.966</td></tr><tr><th>B · Falcon</th><td>3.251</td><td>2.936</td></tr></tbody></table></div>
<figcaption><b>Fig. 2.</b> Lower loss wins. The decision uses the average across eleven domains. Leads are differences in nats per token. I chose the film pair after seeing the results because it was the largest miss. <a id="mix-data" href="assets/posts/when-to-pick-a-data-mix/replay.json" download>Download the measurements</a>.</figcaption>
</figure>

Filtered DCLM led Falcon by 0.0496 early, almost five times my margin. Both improved. Falcon improved more and won by **0.0299 nats per token**. That’s the price I would have paid for choosing A.

Only one of the eleven domains actually changed winners. Falcon gained ground in all eleven. On code, DCLM still won comfortably, but its lead shrank from 0.766 to 0.564. That change alone moved the average by 0.0183 toward Falcon. Counting domain wins would have missed it.

## 4. How often would I cut the winner?

I compared every pair of the 20 recipes. **The early leader won 184 times and lost six.** Those 190 comparisons share the same 20 histories. I wouldn’t use that fraction as the odds of getting my next choice right.

| Rule | Early mistakes | Training compute to finish |
| --- | ---: | ---: |
| Always pick the leader | 6 | 59.7% |
| Wait on close calls | 4 | 61.0% |
| Finish both before picking | 0 | 100% |

The agent waited six times and avoided two mistakes. One of the four remaining pairs finished almost tied. **In the other three, the early leader was ahead by more than 0.01 and lost by more than 0.01.** Even the margin I’d proposed in Part 1 would have let those mistakes through at a single size.

These costs are estimates for one pair at a time, relative to finishing both. They include finishing the selected run, and both runs whenever the agent waits. They exclude setup, evaluation and failed attempts. I used complete historical runs for this audit.

## 5. What I’d do with the next twelve hours

I’d use the early result to narrow a long list of recipes. If the choice commits me to weeks of training, I’d spend a few extra hours checking the finalists. The cost of a wrong choice grows with the run that follows it.

There’s a reason to be cautious about applying this to [the coding mixes from Part 1](blog/scaling-ladder-agent/). Most DataDecide recipes changed sources or filtering. Only three comparisons changed just the proportions of the same two sources. **All three kept the same winner.**

My next test would give one small model 40% Scale-SWE and the other 60%, with SWE-rebench-v2 making up the rest. I’d save the choice at 20 TPP and finish both at 100 TPP. I estimate about 5½ hours for the pair on my Mac. Twelve hours would let me repeat the test from fresh starting weights.

I haven’t run that comparison yet. If the same recipe wins both times, I’ll have a reason to spend another day finding out whether it still wins at a larger size.

## Try the agent

Extract the [companion build of Scaling Ladder Agent](assets/posts/when-to-pick-a-data-mix/scaling-ladder-agent-0.8.0-rc3.zip) and run these commands inside the folder with Python 3.11 or newer. The first reads only the early scores. The second reveals the finish.

```sh
python3 -B -m scaling_ladder horizon demo --case reversal
python3 -B -m scaling_ladder horizon demo --case reversal --reveal
```

Try `--case defer` for the close call. The included `HORIZON.md` explains how to check your own records. This preview build (0.8.0-rc3) runs offline. Your trainer controls both runs. The [original GitHub release](https://github.com/leeh43/scaling-ladder-agent) covers the four-size experiment.

<details><summary>Data, measurement notes and downloads</summary>
<p>On <a href="https://huggingface.co/datasets/nvidia/Open-SWE-Traces/tree/ff9795fd83e47a856aacbbe8c3775ba5ec3100c8">Open-SWE-Traces Flash</a>, TPP counts valid prediction targets per trainable parameter. Run 1 used seed 81041 and Run 2 used 81042. Over 15,133 additional updates, their loss reductions were 0.202 and 0.988 nats per token. Resampling the same 44 projects 5,000 times gave 95% intervals of 0.186–0.217 and 0.900–1.075. These describe project variation for those two runs. The original four-size ladder used seed 81043.</p>
<p>I used one recorded group per recipe (6198) from the <a href="https://github.com/allenai/DataDecide/tree/68abc496587935b7211e9894206e78f15d535832">public DataDecide tables</a>. I averaged the natural logs of eleven validation perplexities with equal weight. The two checkpoints were steps 11,250 and 57,776 on a longer training schedule. The earlier one falls at 19.47% of the scheduled positions, rounded to 19% in the film. The public results were available before this replay. An independently scheduled short run could behave differently.</p>
<p><a href="assets/posts/when-to-pick-a-data-mix/pairs-530m.csv" download>All 190 decisions</a> · <a href="assets/posts/when-to-pick-a-data-mix/mac.csv" download>Mac checkpoints</a> · <a href="assets/posts/when-to-pick-a-data-mix/intervals.csv" download>Training intervals</a></p>
</details>
