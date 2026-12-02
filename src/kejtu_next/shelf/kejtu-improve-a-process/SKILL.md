---
name: kejtu-improve-a-process
description: Improve a process — map the current workflow, identify waste, propose a better workflow and show how to measure its impact.
---

# Improve a process

Kejtu adaptation of Anthropic’s Apache-2.0 Process Optimization skill; see `PROVENANCE.md` and `LICENSE`.

Analyze existing processes and recommend improvements.

## Analysis Framework

### 1. Map Current State
- Document every step, decision point, and handoff
- Identify who does what and how long each step takes
- Note manual steps, approvals, and waiting times

### 2. Identify Waste
- **Waiting**: Time spent in queues or waiting for approvals
- **Rework**: Steps that fail and need to be redone
- **Handoffs**: Each handoff is a potential point of failure or delay
- **Over-processing**: Steps that add no value
- **Manual work**: Tasks that could be automated

### 3. Design Future State
- Eliminate unnecessary steps
- Automate where possible
- Reduce handoffs
- Parallelize independent steps
- Add checkpoints (not gates)

### 4. Measure Impact
- Time saved per cycle
- Error rate reduction
- Cost savings
- Employee satisfaction improvement

## Applying the framework in Kejtu

- Treat the user’s account as the evidence for the current state. Label missing actors or timings as unknown; don’t invent them. Keep required approvals or controls unless the user explicitly makes changing them part of the brief.
- Separate active work from queue or notification delay. Show the arithmetic and assumptions behind any estimate; distinguish a potential saving from a measured result.
- Recommend what to change first and why. Describe a small pilot, a baseline, and at least one follow-up measure (for example time per request, error rate, or time to the next team’s acknowledgement).

## Output

Produce a before/after process comparison with specific improvement recommendations, estimated impact, and an implementation plan.
