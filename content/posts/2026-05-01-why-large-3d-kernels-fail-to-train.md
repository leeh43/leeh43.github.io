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
  - sources/notes/figure-data.md
---

<figure class="poster poster--lead" id="fig-variants" data-figure="bars" data-stage="Benchmark" data-span="0.04" data-dek="Mean Dice of each method, one benchmark at a time. The scale shows a window of 0.04 Dice around the values of each benchmark, so the distances between dots are magnified, and by the same amount every time.">
<div class="poster__data">
<table>
<caption>Rep3D is ahead of recent nnU-Net variants on all five benchmarks</caption>
<thead><tr><th>Method</th><th data-story="Rep3D leads on AMOS-CT. STU-Net-H comes closest.">AMOS-CT</th><th data-story="On AMOS-MRI, MedNeXt moves into second place.">AMOS-MRI</th><th data-story="The gap between Rep3D and the next method is widest on KiTS.">KiTS</th><th data-story="MedNeXt and STU-Net-H finish almost together on MSD Pancreas.">MSD Pancreas</th><th data-story="Rep3D leads on all five benchmarks, including MSD Hepatic Vessel.">MSD Hepatic Vessel</th></tr></thead>
<tbody>
<tr><th>nnU-Net</th><td>0.887</td><td>0.847</td><td>0.706</td><td>0.703</td><td>0.660</td></tr>
<tr><th>ResEnc nnU-Net</th><td>0.892</td><td>0.850</td><td>0.711</td><td>0.706</td><td>0.661</td></tr>
<tr><th>STU-Net-H</th><td>0.900</td><td>0.848</td><td>0.707</td><td>0.712</td><td>0.648</td></tr>
<tr><th>MedNeXt</th><td>0.897</td><td>0.856</td><td>0.720</td><td>0.713</td><td>0.663</td></tr>
<tr data-main><th>Rep3D</th><td>0.910</td><td>0.864</td><td>0.736</td><td>0.723</td><td>0.674</td></tr>
</tbody>
</table>
</div>
<figcaption>Mean Dice of Rep3D and four recent nnU-Net variants on five public 3D medical segmentation benchmarks, with full 1000-epoch schedules. Values from the results tables of the <a href="https://github.com/leeh43/Rep3D">Rep3D repository</a>.</figcaption>
</figure>

Large kernel convolutions offer a scalable alternative to vision transformers for high-resolution 3D volumetric analysis. A convolution kernel is the window of weights that a network slides across a scan. A larger window gives each layer a wider view, and that matters for segmentation, the task of outlining organs and tumors: reliable segmentation requires understanding each region in the context of the surrounding anatomy.

In practice, simply enlarging the window often stops helping. One comparison in our results shows the problem. On the AMOS multi-organ benchmark, [3D UX-Net](https://arxiv.org/abs/2209.15076), our earlier large-kernel network, reaches a mean Dice of 0.890 on CT and 0.841 on MRI with kernel size k=7. With k=21 it reaches 0.891 and 0.840. (Dice measures the overlap between a predicted segmentation and the reference, from 0 to 1.)

That is the core question behind [Rep3D](https://leeh43.github.io/Rep3D-page/): why does naively scaling up 3D convolution kernels, for example to 21×21×21, so often fail to improve segmentation? The paper, [Spatially-Adaptive Gradient Re-parameterization for 3D Large Kernel Optimization](https://arxiv.org/abs/2505.19603), was accepted to [ICML 2026](https://icml.cc/virtual/2026/poster/60610), and the [code](https://github.com/leeh43/Rep3D) is public.

## 1. The center of the kernel learns faster than its edges {data-toc-label="Kernel convergence"}

Our answer, backed by both theory and experiments, is that the optimization dynamics across the kernel are spatially non-uniform. Central elements converge fast, and peripheral ones lag behind. During training, the center of a large 3D window receives stronger learning signals than its edges, which leaves the outer parts under-trained.

The same center-to-periphery behavior is observed in effective receptive fields (ERFs). The effective receptive field of a unit is the region of the input that actually influences its output.

The theory starts from structural re-parameterization, a technique that trains a block as parallel branches, such as a large kernel beside a small one, and then merges them into one equivalent kernel. The small kernel only overlaps the central region of the merged kernel. So the central elements receive gradient signal from both branches, while the periphery receives it only from the large one.

We show that such blocks implicitly train with a spatially varying learning rate, faster at the kernel center and slower at the periphery, and that these spatially varying learning rates are crucial for convergence. The result holds under both SGD and AdamW, two standard optimizers.

## 2. Rep3D makes the spatial bias explicit and learnable {data-toc-label="Rep3D"}

Rep3D translates this implicit dynamic into an explicit, learnable spatial bias on a single large-kernel branch. Each block is one 21×21×21 depthwise convolution, with no parallel small-kernel paths during training. (A depthwise convolution applies a separate kernel to each channel.)

The module that does this is Low-Rank Receptive Bias Modeling (LRBM). It has two parts:

- A fixed prior `P`: a mask centered on the kernel that decays with distance from the center, inspired by the ERF.
- A learned correction `f_θ(P)`: a tiny two-layer depthwise generator adds a correction to the prior, adapting the update pattern to the data and the anatomy of the task.

The sum, `M = P + f_θ(P)`, is a modulation mask that multiplies the kernel weights element by element. In doing so it adaptively re-weights the kernel updates during training, rebalancing how different parts of the large window learn.

![Method overview of Rep3D. Left: structural re-parameterization, a block with 21×21×21 and 3×3×3 depthwise convolutions, converges from local to global. Right: Rep3D, where a generator turns a distance-decay prior into a learnable receptive bias that multiplies the weights of one 21×21×21 kernel.](assets/posts/why-large-3d-kernels-fail-to-train/overview.png "Figure 1. (a) Structural re-parameterization, as in CSLA blocks, merges a small and a large kernel but optimizes every kernel element with the same learning rate, so local regions converge faster than global ones. (b) Rep3D adds a learnable spatial bias through a generator network, which modulates each element of the large kernel with a prior based on distance decay. From the paper. [View the diagram at full size](assets/posts/why-large-3d-kernels-fail-to-train/overview.png).")

The generator adds a few thousand parameters per block and is needed only during training. At inference it is discarded, so the deployed model is a plain convolutional network with zero deployment overhead.

## 3. A plain encoder, ahead on five segmentation benchmarks {data-toc-label="Five benchmarks"}

We evaluated Rep3D on five public 3D medical segmentation benchmarks covering CT and MRI. AMOS is multi-organ segmentation, in CT and in MRI. KiTS covers kidney, tumor and cyst. The two MSD tasks cover the pancreas and the hepatic vessels, each with tumors.

Figure 2 gives mean Dice for Rep3D with the fixed prior alone and with the learned correction.

<figure class="poster" id="fig-benchmarks" data-figure="pairs" data-min="0.65" data-max="0.95" data-dek="Mean Dice on each benchmark. The scale starts at 0.65, so the distances between dots are magnified.">
<div class="poster__data">
<table>
<caption>The learned correction improves on the fixed prior on every benchmark</caption>
<thead><tr><th>Benchmark</th><th>Fixed prior only</th><th>With learned correction</th></tr></thead>
<tbody>
<tr><th>AMOS-CT</th><td>0.902</td><td>0.910</td></tr>
<tr><th>AMOS-MRI</th><td>0.855</td><td>0.864</td></tr>
<tr><th>KiTS</th><td>0.727</td><td>0.736</td></tr>
<tr><th>MSD Pancreas</th><td>0.715</td><td>0.723</td></tr>
<tr><th>MSD Hepatic Vessel</th><td>0.658</td><td>0.674</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 2. Mean Dice of Rep3D on five public 3D medical segmentation benchmarks, with the fixed prior alone and with the learned correction. Values from the results tables of the <a href="https://github.com/leeh43/Rep3D">Rep3D repository</a>.</figcaption>
</figure>

On all five, Rep3D outperforms the transformer and CNN baselines we compared against, including SwinUNETR, UNesT-B, 3D UX-Net, MedNeXt, STU-Net-H and ResEnc nnU-Net (p < 0.01).

The learned correction improves on the fixed prior on every benchmark. And the mask is not tied to our architecture: added to the existing 3D UX-Net backbone without architectural changes, LRBM lifts its mean Dice on AMOS-CT from 0.890 to 0.897.

## The limit was optimization, not capacity {data-toc-label="Takeaways"}

Rep3D is built around a simple hypothesis: large-kernel performance is limited less by representational capacity than by spatially non-uniform optimization.

When kernels are scaled up naively, performance saturates because the optimization dynamics across kernel elements are non-uniform. Rep3D closes that optimization gap, which is what had kept kernels as large as 21×21×21 impractical in 3D settings.

Because the fix lives only in training, the results suggest a practical path toward medical AI models that can use larger anatomical context while keeping deployment simple.
