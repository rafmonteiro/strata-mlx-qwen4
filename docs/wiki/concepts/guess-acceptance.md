---
id: guess-acceptance
kind: metric
area: answers
status: current
---
# Guess acceptance

> 中文摘要:草稿头的猜测被模型接受的比例。它主要由内容决定:改写文件、推理高,散文低。
> 同一个引擎在不同内容上的接受率能差一倍,所以别人报告的接受率不能直接拿来比。

## What it is

The share of the head's guesses the trunk keeps, and with it the tokens a pass settles. It belongs to the text
being written more than to the engine.

## In this engine

Counted by `strata_mlx/drafting.py:Policy` as the run goes, by how sure the head was of each run of guesses.

## Relations

(Its relations are the ones that point at it: see [[draft-window]].)

## What we know

- A longer build-planner coding request on the 24 GiB M4 Pro, Q2_0 and default adaptive draft policy, accepts
  2,212 of 2,633 proposed tokens (84.0%) over 3,090 output tokens. The unedited module passes 116/119
  independent checks but has broken cycle witnesses: draft acceptance measures agreement with the trunk,
  not whether generated code meets the task [e51].

- On a real 24 GiB M4 Pro, Q2_0 with the default adaptive draft policy, one 110-token plain-English answer
  about unified memory accepts 55 of 164 proposed tokens (33.5%). This short answer is not the same workload
  as the M4 Max prose benchmarks; it does not contradict their higher acceptance [e50].

- Q2_0, M4 Max, 256 tokens, greedy, guesses as sure as the head is: prose 63-69% kept, code 59-69%, reasoning
  78-89%, rewriting a file 77-89% [e44].
- The head's sureness of a run of guesses predicts whether they are kept, well for answers that repeat or reason
  step by step, poorly for prose [e13].
- Elsewhere: oMLX reports 97% on Python code with long context, and 68.8% on another model page; the figure is
  the content's, not a target.
- Qwen4-35B-A3B with its own draft block, 24 GiB M4 Pro: code 30.6-37.2 tok/s against 15.8-22.2 without,
  Portuguese prose 21.6-22.9 against 18.5-20.5 [e54].

## Open questions

- Acceptance by content type was measured once in a session (prose 58%, code 81%, long code 88-92%, a rewrite
  100%, three guesses always) and not kept as a result file.
