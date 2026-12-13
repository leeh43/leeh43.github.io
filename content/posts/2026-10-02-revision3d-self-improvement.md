---
title: Self-improvement needs more than self-reflection
date: 2026-10-02
description: A self-improving imaging agent has to know which stage lost the evidence. Annotated CT volumes can tell it, and on abdominal CT the answer was perception.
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
---

A medical imaging agent can reason fluently about a scan and still fail to see what matters. A finding may never be shown, may be visible but unrecognized, or may be detected and then discarded when observations are combined. Better downstream reasoning cannot recover evidence that never made it through the visual pipeline. Improving the wrong component can leave the actual bottleneck untouched.

That gap pulled us back to a more basic question: before asking a medical imaging agent to improve itself, how do we determine what needs to change, and whether the change actually helps? [ReVision3D](https://leeh43.github.io/ReVision3D/) is our answer for 3D medical perception. The [paper](https://arxiv.org/abs/2609.32984) is on arXiv and the [code](https://github.com/leeh43/ReVision3D) is public.

## An agent's own feedback cannot say what to fix

Recursive self-improvement (RSI) is a loop in which a system proposes changes to itself, keeps the ones that help, and repeats. It offers a promising path for overcoming the limited visual capability of current medical imaging agents.

In volumetric imaging the loop is hard to close, because a miss can come from any stage: which slices were looked at (acquisition), how well the model sees (perception), how it was trained (the training recipe), or how its findings were combined (inference).

The challenge is the feedback. Logged trajectories reveal only what the agent inspected, not what an unvisited slice might have shown. And the agent's own judgment cannot independently establish whether it localized a finding correctly.

Self-improvement needs more than self-reflection. It needs a way to identify where evidence is lost, and to verify whether a revision recovers it.

## An annotated volume is an exact replay world

Our key insight is that an annotated 3D volume provides both. An annotated volume is a scan that comes with reference masks: the expert's outline of each lesion, marked in the same 3D coordinates as the image.

We treat such volumes as reusable replay environments. Previously unvisited views can be rendered on demand, and localized predictions can be checked against the reference masks. Every missed lesion can then be traced to the stage that lost it: it was never flagged on any slice, or it was flagged and then discarded to meet the false-positive budget.

The loop runs in four steps:

1. Failure attribution identifies the level that is responsible for the lost evidence.
2. A frozen language-model designer proposes a revision at that level: acquisition, perception, training recipe or inference. Frozen means the designer itself is never trained.
3. The change is kept only if it improves the development objective J beyond measured seed noise, the variation between runs that differ only in their random seed.
4. Attribution is recomputed on the remaining failures, so the dominant bottleneck can shift from round to round.

J is the best recall of lesions of at least 1 mL, averaged over budgets of 0.25, 0.5, 1 and 2 false positives per patient. Recall is the fraction of reference lesions that are found, and a false positive is a flagged location with no matching lesion. Fixing the false-positive budget asks how much is found at a tolerable rate of false alarms.

The verifier and the evaluation objective stay fixed throughout. The system can revise itself, but not the rules that judge it.

## Training recipes saturated; perception was the bottleneck

In our abdominal CT experiments, training-recipe revisions improved how existing detections were used, but eventually saturated. They raised J from 0.379 to 0.529, mostly by improving precision, the share of flagged locations that are real lesions. The maximum reachable recall stayed near 0.57–0.58, and none of fourteen further recipe proposals beat noise.

Attribution then pointed at perception, and revising perception expanded what the reader could detect. The reader is the model that reads the CT slices and reports where the lesions are.

For lesions of at least 1 mL, the final reader reached 79% liver-lesion recall and 83% kidney-tumor recall at under 0.4 false positives per patient, with the largest gains on small lesions. It is one 4B reader, evaluated once on 101 held-out test patients: 31 for liver and 70 for kidney.

That is ahead of the 13 frozen frontier models we evaluated. In that comparison the frontier models read 8 uniform slices and ReVision3D reads every slice. Under the same every-slice protocol, the strongest frozen reader reaches 0.34 liver recall at 0.5 false positives per patient.

The [interactive demo](https://leeh43.github.io/ReVision3D/explorer.html) steps through all four versions of the system on those 101 patients, with each lesion found or missed.

## Using a capability better is not the same as improving it

The distinction matters: making better use of existing visual capability is not the same as improving that capability. The recipe revisions did the first. The perception revision did the second.

I see this as a step toward medical AI that improves through verifiable experience. Lesion localization is our testbed. The broader question is how to build systems that identify their limitations, revise the right component, and let independent evidence, not just their own confidence, decide what counts as progress.

*Cover: the overview figure from the [ReVision3D project page](https://leeh43.github.io/ReVision3D/). CT data: LiTS (Medical Segmentation Decathlon, Task 3), CC BY-SA 4.0; KiTS23, CC BY-NC-SA 4.0.*
