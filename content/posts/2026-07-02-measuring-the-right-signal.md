---
title: Progress depends on measuring the right signal
date: 2026-07-02
description: "Before scaling a model, measure the signal that matters: how data domains transfer, how much steering an agent needs, whether a benchmark score holds up."
tags: [evaluation, coding-agents, health-ai, scaling-laws]
cover: assets/posts/measuring-the-right-signal/cover.svg
cover_alt: Indigo waves cross on a dotted grid, with one peak marked in orange.
featured: true
links:
  - {label: SWE-Together paper, url: https://arxiv.org/abs/2606.29957}
  - {label: SWE-Together site, url: https://togetherbench.com}
  - {label: Nature Medicine paper, url: https://www.nature.com/articles/s41591-026-04501-8}
  - {label: LinkedIn post, url: https://www.linkedin.com/posts/hl3003_a-theme-i-keep-coming-back-to-across-my-recent-activity-7478274031692156929-JErE}
math: false
draft: false
sources:
  - sources/linkedin_posts.md#2026-07-02
  - sources/linkedin_posts.md#2026-07-01
  - sources/linkedin_posts.md#2026-05-11
  - sources/facts.md
  - https://arxiv.org/abs/2605.06859
  - https://arxiv.org/abs/2606.29957
  - https://togetherbench.com
  - https://www.nature.com/articles/s41591-026-04501-8
---

A theme I keep coming back to across my recent work, from [medical scaling laws](https://arxiv.org/abs/2605.06859), to [SWE-Together](https://arxiv.org/abs/2606.29957), to our [Nature Medicine paper](https://www.nature.com/articles/s41591-026-04501-8), is really simple: progress depends on measuring the right signal.

The three projects sit in different fields: pretraining data for medical imaging, coding agents, and health AI benchmarks. Each one asks what the right signal is in its own field.

## 1. For pretraining data, the signal is how domains scale and transfer {data-toc-label="Pretraining data"}

For scaling laws, the question is how different data domains scale, transfer, and deserve allocation.

A scaling law is an empirical rule that predicts how a model's loss changes as a resource such as data or compute grows. In Knowledge Transfer Scaling Laws for 3D Medical Imaging, we applied that idea to a practical decision: how to allocate data across heterogeneous 3D medical imaging domains, spanning CT, MRI and PET, when pretraining one model on all of them under a fixed compute budget.

Current mixture strategies remain largely heuristic. One example is data-proportional sampling, which gives each domain a share in proportion to the size of its dataset.

What we measured instead is how each domain behaves. Different domains scale at variable rates during pretraining, and knowledge transfer between them is strongly asymmetric: training on one domain can substantially improve another, but the reverse may be much weaker. Both follow predictable power-law trends, so the allocation can be solved as an optimization problem. Transfer-aware allocation outperforms data-proportional sampling by up to 58%.

## 2. For coding agents, the signal includes how much steering was needed {data-toc-label="Coding agents"}

SWE-Together, which I co-authored, is a benchmark for evaluating coding agents in realistic multi-turn user interactions. Multi-turn means the user and the agent go back and forth several times within one task.

Most coding-agent benchmarks are static: an agent receives a complete task description up front and is judged only by its final code. Real coding assistance is interactive, with users clarifying goals, adding constraints, and correcting mistakes over multiple turns.

So the signal is not only whether the final patch passes, but also how much user correction and steering was needed along the way.

[The benchmark](https://togetherbench.com) is reconstructed from real user-agent coding sessions. It has 109 repository-level tasks, curated from 11,260 recorded sessions by selecting those with recoverable repository states, clear user goals, and observable outcomes. To replay an interaction with a different agent, a reactive user simulator built on a large language model (LLM) preserves the original user's intents and provides feedback when the agent's progress requires it.

Figure 1 shows where the two measurements come from. We check the final state of the repository and count how often the user had to correct the agent along the way.

<figure class="poster" id="fig-feedback" data-figure="sequence" data-stage="Step">
<div class="poster__data">
<table>
<caption>Where user feedback enters a coding task</caption>
<thead><tr><th>Step</th><th>Who</th><th>What happens</th></tr></thead>
<tbody>
<tr><th>Request</th><td>User</td><td>The simulated user gives the agent a task based on the original session.</td></tr>
<tr><th>First edit</th><td>Agent</td><td>The agent changes the code. In this example, the change misses part of the request.</td></tr>
<tr data-main><th>Correction</th><td>User</td><td>The user points out the omission. This intervention counts as a corrective feedback turn.</td></tr>
<tr><th>Revision</th><td>Agent</td><td>The agent revises the code. The user can intervene again if necessary.</td></tr>
<tr><th>Check</th><td>Evaluator</td><td>The evaluator checks the final repository. A correct result alone would hide the earlier intervention.</td></tr>
</tbody>
</table>
</div>
<figcaption>Figure 1. An illustrative exchange in <a href="https://togetherbench.com">SWE-Together</a>. The number of corrections varies from task to task.</figcaption>
</figure>

In experiments with frontier coding agents, stronger agents generally achieve higher final success rates while requiring fewer interventions.

That moves evaluation closer to how people actually use coding agents: iterative, collaborative, and intent-driven.

## 3. For health AI, benchmark accuracy is not enough {data-toc-label="Health AI"}

For health AI, the bar is even higher: benchmark accuracy is not enough. We need evaluations that stress-test robustness, reasoning fidelity, shortcut behavior, and real-world readiness.

Our Nature Medicine paper, "Evaluating the robustness and readiness of large frontier models in health AI applications", starts from the fact that large frontier models have demonstrated remarkable performance in a wide range of health application benchmarks. It then applies a series of adversarial stress tests to flagship models and to the benchmarks themselves. A stress test of this kind transforms the input in a simple way and checks whether the model's behavior holds up.

The study reveals prevalent brittleness. Leading systems can guess the correct answer even with key inputs removed, yet may get confused by the slightest prompt alterations, while fabricating convincing but flawed reasoning traces.

Answering correctly without the key input is what shortcut behavior looks like: the answer is right, but not for the reason the benchmark is meant to test.

Using clinician-guided rubrics, the paper also shows that popular health benchmarks vary widely in what they truly measure. The result is a considerable gap between benchmark performance and the robustness evidence needed to support claims about multimodal medical reasoning in health applications.

## Measure first, then scale {data-toc-label="Takeaways"}

One thought connects these projects: before we scale models, we need better measurement of the signal that actually matters.

It is also shaping my future research direction: building self-improving medical agents that can be evaluated through realistic multi-turn interactions, not only static benchmarks.
