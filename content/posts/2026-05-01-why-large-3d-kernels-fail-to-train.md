---
title: Why very large 3D kernels fail to train
date: 2026-05-01
description: In a 21×21×21 kernel the center converges fast and the edges lag. Rep3D re-weights kernel updates with a learned spatial bias, then drops it at inference.
tags: [large-kernels, 3d-segmentation, medical-imaging]
cover: assets/posts/why-large-3d-kernels-fail-to-train/cover.png
cover_alt: "Method overview from the Rep3D paper. Left: structural re-parameterization, a block with 21×21×21 and 3×3×3 depthwise convolutions whose kernel converges from local to global. Right: Rep3D, where a generator turns a distance-decay prior into a learnable receptive bias that multiplies the weights of a single 21×21×21 kernel."
links:
  - {label: Paper, url: https://arxiv.org/abs/2505.19603}
  - {label: Code, url: https://github.com/leeh43/Rep3D}
  - {label: Project, url: https://leeh43.github.io/Rep3D-page/}
  - {label: LinkedIn post, url: https://www.linkedin.com/posts/hl3003_github-leeh43rep3d-activity-7455866360716345344-T51Q}
math: false
bibtex: |
  @inproceedings{lee2026rep3d,
    title     = {Spatially-Adaptive Gradient Re-parameterization for 3D Large Kernel Optimization},
    author    = {Lee, Ho Hin and Liu, Quan and Bao, Shunxing and Huo, Yuankai and Landman, Bennett A.},
    booktitle = {Proceedings of the 43rd International Conference on Machine Learning (ICML)},
    year      = {2026}
  }
draft: false
sources:
  - sources/linkedin_posts.md#2026-05-01
  - sources/linkedin_posts.md#2026-07-05
  - sources/facts.md
  - https://arxiv.org/abs/2505.19603
  - https://github.com/leeh43/Rep3D
  - https://leeh43.github.io/Rep3D-page/
  - https://icml.cc/virtual/2026/poster/60610
  - https://arxiv.org/abs/2209.15076
  - https://github.com/leeh43/Rep3D/blob/main/assets/idea_figure.png (used as the cover, cropped to the diagram)
---

Large kernel convolutions offer a scalable alternative to vision transformers for high-resolution 3D volumetric analysis. A convolution kernel is the window of weights that a network slides across a scan. A larger window gives each layer a wider view, and that matters for segmentation, the task of outlining organs and tumors: reliable segmentation requires understanding each region in the context of the surrounding anatomy.

In practice, simply enlarging the window often stops helping. One comparison in our results shows the problem. On the AMOS multi-organ benchmark, [3D UX-Net](https://arxiv.org/abs/2209.15076), our earlier large-kernel network, reaches a mean Dice of 0.890 on CT and 0.841 on MRI with kernel size k=7. With k=21 it reaches 0.891 and 0.840. (Dice measures the overlap between a predicted segmentation and the reference, from 0 to 1.)

That is the core question behind [Rep3D](https://leeh43.github.io/Rep3D-page/): why does naively scaling up 3D convolution kernels, for example to 21×21×21, so often fail to improve segmentation? The paper, [Spatially-Adaptive Gradient Re-parameterization for 3D Large Kernel Optimization](https://arxiv.org/abs/2505.19603), was accepted to [ICML 2026](https://icml.cc/virtual/2026/poster/60610), and the [code](https://github.com/leeh43/Rep3D) is public.

## The center of the kernel learns faster than its edges

Our answer, backed by both theory and experiments, is that the optimization dynamics across the kernel are spatially non-uniform. Central elements converge fast, and peripheral ones lag behind. During training, the center of a large 3D window receives stronger learning signals than its edges, which leaves the outer parts under-trained.

The same center-to-periphery behavior is observed in effective receptive fields (ERFs). The effective receptive field of a unit is the region of the input that actually influences its output.

The theory starts from structural re-parameterization, a technique that trains a block as parallel branches, such as a large kernel beside a small one, and then merges them into one equivalent kernel. The small kernel only overlaps the central region of the merged kernel. So the central elements receive gradient signal from both branches, while the periphery receives it only from the large one.

We show that such blocks implicitly train with a spatially varying learning rate, faster at the kernel center and slower at the periphery, and that these spatially varying learning rates are crucial for convergence. The result holds under both SGD and AdamW, two standard optimizers.

## Rep3D makes the spatial bias explicit and learnable

Rep3D translates this implicit dynamic into an explicit, learnable spatial bias on a single large-kernel branch. Each block is one 21×21×21 depthwise convolution, with no parallel small-kernel paths during training. (A depthwise convolution applies a separate kernel to each channel.)

The module that does this is Low-Rank Receptive Bias Modeling (LRBM). It has two parts:

- A fixed prior `P`: a mask centered on the kernel that decays with distance from the center, inspired by the ERF.
- A learned correction `f_θ(P)`: a tiny two-layer depthwise generator adds a correction to the prior, adapting the update pattern to the data and the anatomy of the task.

The sum, `M = P + f_θ(P)`, is a modulation mask that multiplies the kernel weights element by element. In doing so it adaptively re-weights the kernel updates during training, rebalancing how different parts of the large window learn.

The generator adds a few thousand parameters per block and is needed only during training. At inference it is discarded, so the deployed model is a plain convolutional network with zero deployment overhead.

## A plain encoder, ahead on five segmentation benchmarks

We evaluated Rep3D on five public 3D medical segmentation benchmarks covering CT and MRI. AMOS is multi-organ segmentation, in CT and in MRI. KiTS covers kidney, tumor and cyst. The two MSD tasks cover the pancreas and the hepatic vessels, each with tumors.

The table gives mean Dice for Rep3D with the fixed prior alone and with the learned correction.

| Benchmark | Fixed prior only | With learned correction |
|---|---|---|
| AMOS-CT | 0.902 | 0.910 |
| AMOS-MRI | 0.855 | 0.864 |
| KiTS | 0.727 | 0.736 |
| MSD Pancreas | 0.715 | 0.723 |
| MSD Hepatic Vessel | 0.658 | 0.674 |

On all five, Rep3D outperforms the transformer and CNN baselines we compared against, including SwinUNETR, UNesT-B, 3D UX-Net, MedNeXt, STU-Net-H and ResEnc nnU-Net (p < 0.01).

The learned correction improves on the fixed prior on every benchmark. And the mask is not tied to our architecture: added to the existing 3D UX-Net backbone without architectural changes, LRBM lifts its mean Dice on AMOS-CT from 0.890 to 0.897.

## The limit was optimization, not capacity

Rep3D is built around a simple hypothesis: large-kernel performance is limited less by representational capacity than by spatially non-uniform optimization.

When kernels are scaled up naively, performance saturates because the optimization dynamics across kernel elements are non-uniform. Rep3D closes that optimization gap, which is what had kept kernels as large as 21×21×21 impractical in 3D settings.

Because the fix lives only in training, the results suggest a practical path toward medical AI models that can use larger anatomical context while keeping deployment simple.

*Cover: the method overview figure from the [Rep3D repository](https://github.com/leeh43/Rep3D).*
