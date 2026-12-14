---
title: Self-improvement needs more than self-reflection
date: 2026-10-02
description: When a model misses a lesion on a CT scan, did it ever see it? ReVision3D traces each miss back to the step that lost the evidence.
tags: [self-improving-agents, medical-imaging, evaluation]
cover: assets/posts/revision3d-self-improvement/cover.jpg
cover_alt: "Overview figure of ReVision3D. Volumetric replay renders axial, coronal and sagittal CT views under a fixed verifier; loss attribution traces every miss to its stage; an LLM designer revises the responsible level, and the system is updated only if the development objective J improves beyond seed noise."
featured: true
links:
  - {label: Paper, url: https://arxiv.org/abs/2609.32984}
  - {label: Code, url: https://github.com/leeh43/ReVision3D}
  - {label: Project, url: https://leeh43.github.io/ReVision3D/}
  - {label: LinkedIn post, url: https://www.linkedin.com/posts/hl3003_medicalai-medicalimaging-recursiveselfimprovement-activity-7511668656527900672-gUJ8}
math: false
bibtex: |
  @misc{lee2026revision3dattributionguidedrecursiveselfimprovement,
    title={ReVision3D: Attribution-Guided Recursive Self-Improvement for 3D Medical Perception},
    author={Ho Hin Lee and Yuyin Zhou and Yannan Yu and Shi Gu and Yifan Wu},
    year={2026},
    eprint={2609.32984},
    archivePrefix={arXiv},
    primaryClass={cs.CV},
    url={https://arxiv.org/abs/2609.32984},
  }
draft: false
sources:
  - sources/linkedin_posts.md#2026-10-02
  - sources/revision3d_project_page.md
  - https://leeh43.github.io/ReVision3D/
  - https://arxiv.org/abs/2609.32984
  - https://arxiv.org/bibtex/2609.32984
  - https://github.com/leeh43/ReVision3D
  - https://leeh43.github.io/ReVision3D/static/fig1_overview.png (used as the cover)
  - https://leeh43.github.io/ReVision3D/explorer.html (per-lesion outcomes of the lead figure)
  - sources/notes/figure-data.md
---

<figure class="poster poster--lead" id="fig-lesions" data-figure="board" data-stage="Version" data-unit="lesions" data-item="lesion" data-value-unit="mL" data-group-note="Smaller lesions outside. Select a mark to compare versions.">
<div class="poster__data">
<table data-scan data-cover="ReVision3D" data-name="Liver" data-groups="1–5 mL:52|5–20 mL:31|20–100 mL:17|&gt;100 mL:11" data-values="1.9 2.0 1.9 2.0 2.1 3.6 2.7 1.5 1.6 2.2 2.3 2.5 2.5 2.8 3.0 4.0 1.2 1.3 1.6 2.1 2.6 3.2 3.3 3.4 3.5 3.9 5.0 1.0 1.0 1.1 1.2 1.4 2.0 2.2 2.2 2.5 2.5 1.2 1.8 4.8 4.7 1.6 2.0 2.0 3.4 1.0 1.2 1.7 1.8 1.9 2.7 4.0 5.4 9.8 13 6.4 15 16 9.3 6.8 6.9 7.2 7.7 11 13 13 17 18 5.1 9.5 14 14 17 13 5.8 7.1 7.2 7.9 8.4 13 6.2 6.0 9.3 21 25 28 30 38 67 90 45 95 21 23 30 37 39 44 62 76 124 141 175 179 442 464 532 109 337 131 266">
<caption>Revising perception recovers lesions that the reader never saw</caption>
<thead><tr><th>Version of the reader</th><th>Never seen</th><th>Seen, then discarded</th><th>Kept</th></tr></thead>
<tbody>
<tr data-story="With the frozen encoder, the reader never sees 52 of the 111 liver lesions." data-label="Frozen encoder" data-states="ccbbbacbbbbbbbbbaaaaaaaaaaaaaaaaaaaabaaabaaaaaaaaaaacccbbbcbbbbbbbbbaaaaabaaaaaaaaacccccccbbbbbbbbbacccccccbbaa"><th>Frozen vision encoder</th><td>52</td><td>38</td><td>21</td></tr>
<tr data-story="Hand-picked adapters bring more lesions into view. The reader still discards most of what it sees." data-label="Hand-chosen" data-states="ccccccbbbbbbbbbbbbbbbbbbbbbaaaaaaaaabbbbaaaaaaaaaaaaccccccbbbbbbbbbbbbbbbaaaaabbbaacccccccccbbbbbbbbcccccccbbba"><th>Adapters, hand-chosen</th><td>29</td><td>54</td><td>28</td></tr>
<tr data-story="ReVision3D keeps 36 of the 52 smallest liver lesions, each just 1–5 mL." data-main data-label="ReVision3D" data-states="ccccccccccccccccccccccccccccccccccccbbbbbbbbbaaaaaaaccccccccccccccccccccccccccbbaaaccccccccccccccccccccccccccba"><th>Adapters, designer's (ReVision3D)</th><td>11</td><td>12</td><td>88</td></tr>
</tbody>
</table>
<table data-scan data-name="Kidney" data-groups="1–5 mL:14|5–20 mL:24|20–100 mL:25|&gt;100 mL:18" data-values="1.4 4.0 4.1 4.2 1.5 1.8 2.7 4.8 4.3 2.5 2.9 3.2 3.5 3.7 9.3 11 11 17 18 19 6.9 8.9 11 14 20 20 5.2 6.4 8.5 8.7 12 6.8 5.5 5.7 7.4 15 15 15 20 24 25 26 30 36 37 40 40 41 42 45 47 53 55 56 58 61 61 63 64 94 23 31 24 115 120 132 155 228 240 258 262 286 297 523 529 539 566 775 777 861 875">
<caption>Revising perception recovers lesions that the reader never saw</caption>
<thead><tr><th>Version of the reader</th><th>Never seen</th><th>Seen, then discarded</th><th>Kept</th></tr></thead>
<tbody>
<tr data-story="The frozen encoder misses most kidney lesions in the 1–5 mL group." data-label="Frozen encoder" data-states="caaaaaaacaaaaaccccccaaaaaaaaaaacaaaaaaccccccccccccccccccccccaaacccccccccccccccccc"><th>Frozen vision encoder</th><td>32</td><td>0</td><td>49</td></tr>
<tr data-story="With hand-picked adapters, the biggest gain comes in the 5–20 mL group." data-label="Hand-chosen" data-states="ccccaaaaaaaaaaccccccccccccaaaaaaaaaaaacccccccccccccccccccccccaacccccccccccccccccc"><th>Adapters, hand-chosen</th><td>24</td><td>0</td><td>57</td></tr>
<tr data-story="ReVision3D keeps all but one of the 43 kidney lesions in the two largest size groups." data-main data-label="ReVision3D" data-states="ccccccccaaaaaacccccccccccccccccaaaaaaaccccccccccccccccccccccccacccccccccccccccccc"><th>Adapters, designer's (ReVision3D)</th><td>14</td><td>0</td><td>67</td></tr>
</tbody>
</table>
</div>
<figcaption>Each mark represents one lesion. The discs group lesions by volume. Positions within a disc are schematic and carry no anatomical meaning. Select a mark to compare all three versions. We tested the same reader with a frozen encoder, hand-chosen adapters and adapters chosen by ReVision3D. Each version could flag at most 0.5 false positives per patient. The <a href="https://leeh43.github.io/ReVision3D/explorer.html">test set</a> included 111 liver lesions in 31 patients and 81 kidney lesions in 70 patients.</figcaption>
</figure>

A medical imaging agent can reason fluently about a scan and still fail to see what matters. A finding may never be shown, may be visible but unrecognized, or may be detected and then discarded when observations are combined. Better downstream reasoning cannot recover evidence that never made it through the visual pipeline. Improving the wrong component can leave the actual bottleneck untouched.

That gap pulled us back to a more basic question: before asking a medical imaging agent to improve itself, how do we determine what needs to change, and whether the change actually helps? [ReVision3D](https://leeh43.github.io/ReVision3D/) is our answer for 3D medical perception. The [paper](https://arxiv.org/abs/2609.32984) is on arXiv and the [code](https://github.com/leeh43/ReVision3D) is public.

## 1. An agent's own feedback cannot say what to fix {data-toc-label="Limits of feedback"}

Recursive self-improvement (RSI) is a loop in which a system proposes changes to itself, keeps the ones that help, and repeats. It offers a promising path for overcoming the limited visual capability of current medical imaging agents.

In volumetric imaging the loop is hard to close, because a miss can come from any stage: which slices were looked at (acquisition), how well the model sees (perception), how it was trained (the training recipe), or how its findings were combined (inference).

The challenge is the feedback. Logged trajectories reveal only what the agent inspected, not what an unvisited slice might have shown. And the agent's own judgment cannot independently establish whether it localized a finding correctly.

Self-improvement needs more than self-reflection. It needs a way to identify where evidence is lost, and to verify whether a revision recovers it.

## 2. An annotated volume is an exact replay world {data-toc-label="Volumetric replay"}

Our key insight is that an annotated 3D volume provides both. An annotated volume is a scan that comes with reference masks: the expert's outline of each lesion, marked in the same 3D coordinates as the image.

We treat such volumes as reusable replay environments. Previously unvisited views can be rendered on demand, and localized predictions can be checked against the reference masks. Every missed lesion can then be traced to the stage that lost it: it was never flagged on any slice, or it was flagged and then discarded to meet the false-positive budget.

The loop runs in four steps:

1. Failure attribution identifies the level that is responsible for the lost evidence.
2. A frozen language-model designer proposes a revision at that level: acquisition, perception, training recipe or inference. Frozen means the designer itself is never trained.
3. The change is kept only if it improves the development objective J beyond measured seed noise, the variation between runs that differ only in their random seed.
4. Attribution is recomputed on the remaining failures, so the dominant bottleneck can shift from round to round.

![Overview diagram of ReVision3D: volumetric replay of annotated CT volumes in axial, coronal and sagittal views under a fixed verifier, loss attribution of every miss to a stage, and an LLM designer that revises the responsible level.](assets/posts/revision3d-self-improvement/overview.png "Figure 1. Overview of ReVision3D. (1) Volumetric replay renders alternative CT views and verifies localized predictions with a fixed, mask-grounded verifier. (2) Loss attribution traces each missed lesion to the stage where the evidence was lost. (3) A frozen LLM designer revises the responsible level. CT data: LiTS (Medical Segmentation Decathlon, Task 3), CC BY-SA 4.0; KiTS23, CC BY-NC-SA 4.0. [View the diagram at full size](assets/posts/revision3d-self-improvement/overview.png).")

J is the best recall of lesions of at least 1 mL, averaged over budgets of 0.25, 0.5, 1 and 2 false positives per patient. Recall is the fraction of reference lesions that are found, and a false positive is a flagged location with no matching lesion. Fixing the false-positive budget asks how much is found at a tolerable rate of false alarms.

The verifier and the evaluation objective stay fixed throughout. The system can revise itself, but not the rules that judge it.

## 3. Training recipes saturated; perception was the bottleneck {data-toc-label="Revising perception"}

In our abdominal CT experiments, training-recipe revisions improved how existing detections were used, but eventually saturated. They raised J from 0.379 to 0.529, mostly by improving precision, the share of flagged locations that are real lesions. The maximum reachable recall stayed near 0.57–0.58, and none of fourteen further recipe proposals beat noise.

Attribution then pointed at perception, and revising perception expanded what the reader could detect. The reader is the model that reads the CT slices and reports where the lesions are. Figure 2 shows where the lesions are lost before and after that revision.

<figure class="poster" id="fig-attribution" data-figure="shares" data-dek="The share of lesions that the reader never sees, sees and then discards, or keeps, for three versions of its perception.">
<div class="poster__data">
<table data-name="Liver">
<caption>Only a better way of seeing shrinks the never-seen share</caption>
<thead><tr><th>Perception</th><th>Never seen</th><th>Seen, then discarded</th><th>Kept</th></tr></thead>
<tbody>
<tr><th>Frozen vision encoder</th><td>47%</td><td>34%</td><td>19%</td></tr>
<tr><th>Adapters, hand-chosen</th><td>26%</td><td>49%</td><td>25%</td></tr>
<tr data-main><th>Adapters, designer's (ReVision3D)</th><td>10%</td><td>11%</td><td>79%</td></tr>
</tbody>
</table>
<table data-name="Kidney">
<caption>Only a better way of seeing shrinks the never-seen share</caption>
<thead><tr><th>Perception</th><th>Never seen</th><th>Seen, then discarded</th><th>Kept</th></tr></thead>
<tbody>
<tr><th>Frozen vision encoder</th><td>40%</td><td>0%</td><td>60%</td></tr>
<tr><th>Adapters, hand-chosen</th><td>30%</td><td>0%</td><td>70%</td></tr>
<tr data-main><th>Adapters, designer's (ReVision3D)</th><td>17%</td><td>0%</td><td>83%</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 2. Where each lesion of at least 1 mL ends up at 0.5 false positives per patient, on the held-out test patients: never flagged on any slice, flagged and then discarded to meet the false-positive budget, or kept (paper, Figure 3b). The same 4B reader in every row; only the perception configuration differs.</figcaption>
</figure>

For lesions of at least 1 mL, the final reader reached 79% liver-lesion recall and 83% kidney-tumor recall at under 0.4 false positives per patient, with the largest gains on small lesions. It is one 4B reader, evaluated once on 101 held-out test patients: 31 for liver and 70 for kidney.

That is ahead of the 13 frozen frontier models we evaluated. In that comparison the frontier models read 8 uniform slices and ReVision3D reads every slice. Under the same every-slice protocol, the strongest frozen reader reaches 0.34 liver recall at 0.5 false positives per patient. Figure 3 compares them by lesion size.

<figure class="poster" id="fig-frontier" data-figure="strip" data-others="Each of the 13 frozen frontier models" data-axis="Lesion volume" data-dek="Recall by lesion volume. Point at a grey dot to follow one frontier model across the sizes.">
<div class="poster__data">
<table data-name="Liver">
<caption>The gain is concentrated on small lesions</caption>
<thead><tr><th>Reader</th><th>1–5 mL</th><th>5–20 mL</th><th>20–100 mL</th><th>>100 mL</th><th>All ≥ 1 mL</th></tr></thead>
<tbody>
<tr data-main><th>ReVision3D</th><td>69%</td><td>84%</td><td>100%</td><td>82%</td><td>79%</td></tr>
<tr><th>Mistral Large 3</th><td>6%</td><td>0%</td><td>6%</td><td>82%</td><td>12%</td></tr>
<tr><th>Qwen3.5-397B</th><td>0%</td><td>10%</td><td>6%</td><td>36%</td><td>7%</td></tr>
<tr><th>Gemini 3.1 Pro</th><td>12%</td><td>42%</td><td>71%</td><td>73%</td><td>35%</td></tr>
<tr><th>Gemma 4 31B</th><td>2%</td><td>10%</td><td>41%</td><td>82%</td><td>18%</td></tr>
<tr><th>GPT-5.5</th><td>4%</td><td>13%</td><td>24%</td><td>64%</td><td>15%</td></tr>
<tr><th>Claude Opus 5</th><td>0%</td><td>10%</td><td>18%</td><td>45%</td><td>10%</td></tr>
<tr><th>DeepSeek V4.1 Flash</th><td>0%</td><td>0%</td><td>0%</td><td>55%</td><td>5%</td></tr>
<tr><th>Qwen3.8-27B</th><td>0%</td><td>3%</td><td>24%</td><td>55%</td><td>10%</td></tr>
<tr><th>Qwen3.8-Max</th><td>13%</td><td>35%</td><td>47%</td><td>91%</td><td>32%</td></tr>
<tr><th>GLM-5.3 Flash</th><td>4%</td><td>10%</td><td>29%</td><td>64%</td><td>15%</td></tr>
<tr><th>Qwen3.8-Flash</th><td>2%</td><td>10%</td><td>18%</td><td>45%</td><td>11%</td></tr>
<tr><th>Gemini 3.8 Flash</th><td>8%</td><td>48%</td><td>65%</td><td>91%</td><td>36%</td></tr>
<tr><th>GPT-6 Astra</th><td>13%</td><td>29%</td><td>65%</td><td>82%</td><td>32%</td></tr>
</tbody>
</table>
<table data-name="Kidney">
<caption>The gain is concentrated on small lesions</caption>
<thead><tr><th>Reader</th><th>1–5 mL</th><th>5–20 mL</th><th>20–100 mL</th><th>>100 mL</th><th>All ≥ 1 mL</th></tr></thead>
<tbody>
<tr data-main><th>ReVision3D</th><td>57%</td><td>71%</td><td>96%</td><td>100%</td><td>83%</td></tr>
<tr><th>Mistral Large 3</th><td>0%</td><td>4%</td><td>0%</td><td>61%</td><td>15%</td></tr>
<tr><th>Qwen3.5-397B</th><td>0%</td><td>8%</td><td>56%</td><td>94%</td><td>41%</td></tr>
<tr><th>Gemini 3.1 Pro</th><td>21%</td><td>17%</td><td>68%</td><td>100%</td><td>52%</td></tr>
<tr><th>Gemma 4 31B</th><td>14%</td><td>29%</td><td>72%</td><td>94%</td><td>54%</td></tr>
<tr><th>GPT-5.5</th><td>0%</td><td>17%</td><td>60%</td><td>83%</td><td>42%</td></tr>
<tr><th>Claude Opus 5</th><td>0%</td><td>0%</td><td>28%</td><td>78%</td><td>26%</td></tr>
<tr><th>DeepSeek V4.1 Flash</th><td>7%</td><td>4%</td><td>24%</td><td>67%</td><td>25%</td></tr>
<tr><th>Qwen3.8-27B</th><td>0%</td><td>4%</td><td>36%</td><td>83%</td><td>31%</td></tr>
<tr><th>Qwen3.8-Max</th><td>14%</td><td>17%</td><td>52%</td><td>100%</td><td>46%</td></tr>
<tr><th>GLM-5.3 Flash</th><td>7%</td><td>21%</td><td>32%</td><td>89%</td><td>37%</td></tr>
<tr><th>Qwen3.8-Flash</th><td>0%</td><td>21%</td><td>48%</td><td>94%</td><td>42%</td></tr>
<tr><th>Gemini 3.8 Flash</th><td>21%</td><td>46%</td><td>68%</td><td>100%</td><td>60%</td></tr>
<tr><th>GPT-6 Astra</th><td>14%</td><td>58%</td><td>92%</td><td>100%</td><td>70%</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 3. Recall at no more than 0.5 false positives per patient on the held-out test patients, by lesion volume (paper, Table 1). The frontier models read 8 uniform slices and ReVision3D reads every slice. Liver: 111 lesions in 31 patients. Kidney: 81 lesions in 70 patients.</figcaption>
</figure>

The [interactive demo](https://leeh43.github.io/ReVision3D/explorer.html) steps through all four versions of the system on those 101 patients, with each lesion found or missed.

## Using a capability better is not the same as improving it {data-toc-label="Takeaways"}

The distinction matters: making better use of existing visual capability is not the same as improving that capability. The recipe revisions did the first. The perception revision did the second.

I see this as a step toward medical AI that improves through verifiable experience. Lesion localization is our testbed. The broader question is how to build systems that identify their limitations, revise the right component, and let independent evidence, not just their own confidence, decide what counts as progress.
