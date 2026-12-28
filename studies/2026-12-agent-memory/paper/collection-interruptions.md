# Interruptions during collection

Times below are UTC. These operational events did not change the schedules or model assignments. The evidence ledger reports completed calls. A reader can compare their timing with the events described here. Elapsed time is a process diagnostic. We did not use it as a task score or a cost unit.

## Power interruption on December 22, 2026

The Mac slept for about 20 minutes from approximately 14:55 until 15:16. The active archive sessions on r061 with Opus and r037 with Astra and a Qwen4 repair call on Hypothesis project request 4298 continued. Their responses remained in the study. We subsequently used a timed system sleep assertion while connected to AC power. The experiment did not change persistent sleep preferences.

## Orchestration restart on December 23, 2026

The service controlling the experiment restarted at about 02:35. The two drivers continued briefly. Both exited after saving complete responses and before the next assignment. The last completed arms were r131 with inline text in C at 02:36:44 and SymPy 21702 with the source passage in the direct response run at 02:37:02. These are the times of the local record files. We did not observe either exit code.

We checked that the original processes had exited before starting successors. All 58 completed C sessions had matching receipt digests. There were exactly 58 request files. The driver had persisted its last receipt before writing that session's usage record. We applied the same plan check to its stored trace. It recorded 24% utilization of the reported weekly window. The next assignment was r044 with inline text.

The direct reader had 42 completed entries, including two shared responses. A first attempt to reopen the reader lacked the checkpoint path and stopped at local file verification. It did no inference. The next process verified the original weights and resumed at SymPy 22799 with the summary. The model receives a fresh cache and the scheduled seed on each generation. No submitted entry was replaced. We directed subsequent long-running console progress messages to local log files to survive another disconnection.

We retained the original time limits and the [prospective extension](clock-extension.md) for the reminder repeat and the store transfer. A further change in available working time did not modify their rules.

## Delay between queues on December 23, 2026

The research session paused around 04:41 while the two collection drivers continued. The last of 867 local author responses in W was saved at 04:49:21. The last of 456 hosted responses in J was saved at 05:47:54. Both drivers returned successfully. The next queues began when the research session resumed, with the first request in K saved at 07:17:49 and the first local Argo response at 07:18:17. No participant assignment crossed the gap between those queues. The pause reduced the time available before the original cutoffs. We retained the existing scheduling amendment.

## Battery operation on December 23, 2026

The local Qwen4 site probe stopped when external power was lost. Its last input before the pause was the sixth rotation of Moto 7795 at 11:37:14. There were 266 complete receipts out of 3,248. An attempt to restart while on battery stopped at the power check before loading the model. Each prompt is scored from fresh state. The probe is separate from the earlier generated answers.

The last native writer finished at 13:07:41, after both original clock limits. Both prefixes were empty when we sealed them. We used the previously specified additional window. The repeat saved its 642nd response at 14:56:10, before grading. The first release request was saved at 14:56:20. At 14:59, with 11% battery remaining, we stopped the local test driver to conserve power. Eight of 107 job summaries were complete. The 642 responses, eight summaries and 1,003 shared test result files were readable, with no pending writes. The grader skips completed summaries and uses any completed test on the same edit and job. The pause did not require another model response.

With external power restored we resumed the grader. It saved the ninth job summary at 15:34:44 and the 107th at 15:50:39. Among 456 distinct job and edit combinations the second evaluation reused 88 earlier checks and generated 368 more. The last new result was saved at 16:11:54. Hosted release collection continued throughout.

The local model saved its next score at 16:12:33. A further loss of power paused scoring after input 1,083, the fifth rotation of Serverless 3804 at 16:40:43. The next input was saved at 16:41:51. The last of 3,248 receipts was written at 18:01:42. No input was removed or substituted.

The [status comparison](ratification.md) paused after local response 578 at 19:27:35, during the controls. The worker had already returned all 384 responses comparing the two labels. The power check stopped the process before another call. We restored AC power, verified the checkpoint and retained the first 578 assignments. Response 579 started at 21:03:42 and was saved at 21:03:59. Both adjacent calls used the missing-source condition, on v099 and v101 respectively. We did not examine scores during the pause. The hosted searchable-issue study continued, saving 89 sessions between those two calls.

## Check for changes to the participant software

The inline driver records a digest for each Python file in two experiment packages at startup. It includes analyses being developed for other panels. The full inventory had 137 entries in the first 58 sessions and 143 at restart. Three existing files changed, covering writer assessment, repeated public repairs and release continuity. Six new files covered separate analyses and scheduling. The code that set up the inline jobs, launched the participants and recorded their output was unchanged.

[The build check](../review/builds.py) traces conventional Python imports under `paper_lab` and `native_lab` from each native assignment launcher. It matches those source digests, the schedule, the m3m instructions and the executable digest to each completed request. It records the full inventory and the relevant subset as two separate hashes. Offline readers can recompute the subset and match every row to the session ledger. The check cannot detect a provider change, reconstitute the private requests or certify every external dependency.
