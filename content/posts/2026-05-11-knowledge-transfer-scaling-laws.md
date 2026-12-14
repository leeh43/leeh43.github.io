---
title: 'Most “medical vision foundation models” are not foundation models yet'
date: 2026-05-11
description: Transfer between 3D medical imaging domains is sharply asymmetric. A pretraining mixture that accounts for it beats data-proportional sampling by up to 58%.
tags: [scaling-laws, foundation-models, medical-imaging]
cover: assets/posts/knowledge-transfer-scaling-laws/cover.png
cover_alt: "Two panels of Figure 1 of the paper. Left: MAE validation loss against training budget for six 3D medical imaging domains, each following its own power law. Right: the transfer matrix between the six domains, whose values differ on the two sides of the diagonal."
featured: true
links:
  - {label: Paper, url: https://arxiv.org/abs/2605.06859}
  - {label: NeurIPS 2026, url: https://neurips.cc/virtual/2026/poster/149904}
  - {label: LinkedIn post, url: https://www.linkedin.com/posts/hl3003_medicalai-foundationmodels-scalinglaws-activity-7459643203139395586-SKy8}
math: false
bibtex: |
  @inproceedings{
  lee2026knowledge,
  title={Knowledge Transfer Scaling Laws for 3D Medical Imaging},
  author={Ho Hin Lee and Dongna Du and Chu Wang and Yuankai Huo and Shi Gu and James Gee and Yifan Wu},
  booktitle={The Fortieth Annual Conference on Neural Information Processing Systems},
  year={2026},
  url={https://openreview.net/forum?id=mLgd1pC49X}
  }
updated: 2026-09-25
draft: false
sources:
  - sources/linkedin_posts.md#2026-05-11
  - sources/linkedin_posts.md#2026-09-25
  - https://arxiv.org/abs/2605.06859
  - https://neurips.cc/virtual/2026/poster/149904
  - https://openreview.net/forum?id=mLgd1pC49X
  - https://arxiv.org/html/2605.06859v1 (Figure 1, used as the cover)
  - https://arxiv.org/html/2605.06859v1 (Table 2, the lead figure)
  - sources/notes/figure-data.md
---

<figure class="poster poster--lead" id="fig-budgets" data-figure="bars" data-history data-stage="Budget" data-rest="3" data-dek="Mean MAE reconstruction loss across six domains. Lower is better. Percentages show the extra loss relative to the transfer-aware mixture.">
<div class="poster__data">
<table>
<caption>Transfer-aware allocation has the lowest loss at every budget</caption>
<thead><tr><th>Mixture</th><th data-story="At the smallest budget, all four mixtures give similar losses.">10K</th><th data-story="At 50K, the gap widens. Data-proportional sampling gives 58% higher loss than transfer-aware sampling.">50K</th><th data-story="At 100K, the transfer-aware mixture still gives the lowest loss.">100K</th><th data-story="The 200K run tests a prediction. This budget was held out when fitting the scaling law.">200K</th></tr></thead>
<tbody>
<tr><th>Uniform</th><td>0.0853 (+7%)</td><td>0.0671 (+49%)</td><td>0.0345 (+31%)</td><td>0.0228 (+2%)</td></tr>
<tr><th>Data-proportional</th><td>0.0843 (+5%)</td><td>0.0712 (+58%)</td><td>0.0365 (+38%)</td><td>0.0233 (+4%)</td></tr>
<tr><th>Transfer-naïve</th><td>0.0835 (+4%)</td><td>0.0799 (+77%)</td><td>0.0399 (+51%)</td><td>0.0283 (+26%)</td></tr>
<tr data-main><th>Transfer-aware</th><td>0.0801</td><td>0.0451</td><td>0.0264</td><td>0.0224</td></tr>
</tbody>
</table>
</div>
<figcaption>Mean MAE reconstruction loss across the six domains for four ways of splitting the same pretraining budget (Table 2 of <a href="https://arxiv.org/abs/2605.06859">the paper</a>). Uniform gives every domain an equal share, and data-proportional follows the number of available volumes. Transfer-naïve uses the fitted per-domain scaling laws without cross-domain transfer; transfer-aware uses both. The scaling law was fitted on the first three budgets, and 200K was held out.</figcaption>
</figure>

Most "medical vision foundation models" today are not really foundation models. They are excellent domain-specialized backbones (pretrained networks that task-specific models are built on), trained on abdominal CT, or brain MRI, or one narrow imaging context. The word "foundation" gets attached because either the backbone or the domain's data scale is large. But a foundation model is supposed to generalize across heterogeneous imaging contexts, not master one.

That gap pulled us back to a more basic question: before scaling model size, how should we allocate data across heterogeneous 3D medical imaging domains? Our paper, [Knowledge Transfer Scaling Laws for 3D Medical Imaging](https://arxiv.org/abs/2605.06859), is about that question.

## 1. The pretraining mixture is still chosen by heuristic {data-toc-label="Mixture heuristics"}

Vision foundation models are moving beyond 2D into volumetric domains such as 3D medical imaging. There, unified pretraining across imaging modalities such as CT, MRI and PET could provide foundation models for diverse clinical tasks. Pretraining is the stage in which a model learns general-purpose representations from a large body of data, before it is adapted to a specific task.

Training such a model means mixing heterogeneous imaging domains, and current mixture strategies remain largely heuristic. Two such heuristics are uniform sampling, which gives every domain an equal share of the training budget, and size-proportional sampling, which gives each domain a share in proportion to the size of its dataset.

Both fix the mixture before training starts. Neither accounts for what one domain contributes to the others.

## 2. Domains scale at different rates, and transfer is asymmetric {data-toc-label="Transfer across domains"}

Our work starts from a simple observation: not all data contributes equally to scaling.

During pretraining, different medical imaging domains scale at variable rates. There is also learnable knowledge transfer between domains, and it is far from uniform: training on one domain can substantially improve another, while the reverse may be much weaker.

A transfer matrix records how much training on each source domain helps each target domain (Figure 1). That matrix is sharply asymmetric. Some domains are high-yield sources that lift many targets, while others are isolated and only help themselves.

<figure class="poster" id="fig-transfer" data-figure="matrix" data-row-label="Target" data-col-label="Source" data-dek="Each cell is τ: how much of the training on a source domain counts toward the target domain. It is 1.00 on the diagonal.">
<div class="poster__data">
<table>
<caption>Transfer between six 3D imaging domains is asymmetric</caption>
<thead><tr><th>Target \ Source</th><th>ABD CT</th><th>ABD MRI</th><th>BRAIN T1</th><th>BRAIN T2</th><th>HN CT</th><th>HN PET</th></tr></thead>
<tbody>
<tr><th>ABD CT</th><td>1.00</td><td>0.56</td><td>0.32</td><td>0.32</td><td>0.25</td><td>0.10</td></tr>
<tr><th>ABD MRI</th><td>0.42</td><td>1.00</td><td>0.20</td><td>0.17</td><td>0.13</td><td>0.18</td></tr>
<tr><th>BRAIN T1</th><td>0.24</td><td>0.21</td><td>1.00</td><td>0.26</td><td>0.16</td><td>0.09</td></tr>
<tr><th>BRAIN T2</th><td>0.49</td><td>0.30</td><td>0.25</td><td>1.00</td><td>0.17</td><td>0.21</td></tr>
<tr><th>HN CT</th><td>0.25</td><td>0.20</td><td>0.20</td><td>0.18</td><td>1.00</td><td>0.28</td></tr>
<tr><th>HN PET</th><td>0.20</td><td>0.03</td><td>0.08</td><td>0.07</td><td>0.05</td><td>1.00</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 1. The 6 × 6 transfer matrix τ, from the source domain (column) to the target domain (row), estimated from pure-domain proxy runs. ABD CT transfers broadly to most domains, while HN PET is largely isolated. Values from Figure 1(c) of <a href="https://arxiv.org/abs/2605.06859">the paper</a>.</figcaption>
</figure>

Both effects are predictable. The MAE reconstruction loss and the cross-domain transfer each follow a power-law trend, with domain-specific behaviors. MAE stands for masked autoencoder, a self-supervised model that hides part of each input and learns to reconstruct it; its reconstruction loss measures how well it does that. Figure 2 gives the fitted exponent of each domain.

<figure class="poster" id="fig-exponents" data-figure="bars" data-dek="The exponent β of each domain. A larger β means the loss falls faster as the training budget grows.">
<div class="poster__data">
<table>
<caption>Each domain scales at its own rate</caption>
<thead><tr><th>Domain</th><th>Exponent β</th></tr></thead>
<tbody>
<tr><th>ABD CT</th><td>0.41</td></tr>
<tr><th>ABD MRI</th><td>0.49</td></tr>
<tr><th>BRAIN T1</th><td>0.21</td></tr>
<tr><th>BRAIN T2</th><td>0.24</td></tr>
<tr><th>HN CT</th><td>0.44</td></tr>
<tr><th>HN PET</th><td>0.76</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 2. Per-domain scaling exponents. The MAE loss of each domain follows L = E + C / T<sup>β</sup> in the training budget T, with β from 0.21 for BRAIN T1 to 0.76 for HN PET, a 3.5-fold range. Values from Figure 1(a) of <a href="https://arxiv.org/abs/2605.06859">the paper</a>.</figcaption>
</figure>

This is what makes the mixture a scaling-law problem. A scaling law is an empirical rule that predicts how a model's loss changes as a resource such as data or compute grows. It often takes the form of a power law, which appears as a straight line on log-log axes, so a curve fitted on small runs can be extrapolated to larger ones.

## 3. Hubs get strategic allocation, islands get direct investment {data-toc-label="Budget allocation"}

So we cast 3D medical data-mixture design, across CT, MRI and PET and across anatomies, as a scaling-law optimization problem. We use the domain-specific scaling behavior and the directed cross-domain transfer to solve for the optimal pretraining mixture under a fixed compute budget.

The allocations that come out have an interpretable hub-and-island structure. Highly transferable domains emerge as hubs: they benefit many others and deserve strategic allocation. Isolated domains act as islands and require direct investment.

Transfer-aware allocation consistently outperforms the uniform and size-proportional heuristics. It outperforms data-proportional sampling by up to 58%, and it generalizes well to unseen budgets, with r=0.989.

The benefit also shows up downstream. Validation on disease classification and on organ and lesion segmentation confirms that the transfer-aware mixtures provide stronger pretrained representations for clinical 3D medical imaging tasks.

## Allocate the data before scaling the model {data-toc-label="Takeaways"}

The takeaway is not a new architecture. It is that principled data allocation is a prerequisite for truly generalizable 3D medical backbones, not an afterthought.

The paper has since been accepted to [NeurIPS 2026](https://neurips.cc/virtual/2026/poster/149904). When I first shared the arXiv version, I was surprised by how much discussion it sparked, from 3D imaging to endoscopy and surgical video. Those conversations reinforced for me that the question goes well beyond one medical imaging setting: when we scale foundation models across heterogeneous domains, how should we decide what data to train on?

Scaling a foundation model is not only about more data or a larger model. It is also about understanding the structure of the data and where useful knowledge actually comes from.

I see this as the start of a longer arc: building medical foundation models from the data up. Understand the structure of the domain before scaling the pipeline.
