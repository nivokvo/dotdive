# Reproduce the local batch check

The draft fixture writes only to temporary synthetic files. There is no Send button, account, permission prompt, connector, or Mac app. The batch path combines steps that the split path runs in separate processes. Both open fresh synthetic input and compare the resulting draft with the exact expected text.

From the repository root, run `python3 example/batch_draft.py --pairs 6`.

For a comparison, use the same Python version, machine, number of pairs, and workload. Alternate which route goes first. Measure elapsed time from dispatch until readback with one monotonic clock. Report the number of attempts and failures, the median for each route, and the median paired difference. If you also measure cold starts, report them separately.

A returned acknowledgement is not proof of a change. Check the target, generation, exact text, number of writes, and unchanged decoy. If the result is unknown, do not repeat the write automatically. This example tests a controlled, single-writer fixture. It is not a concurrency mechanism for other apps.

The public fixture does not include the private connector adapter. Its timing includes local process startup and temporary files. It does not measure phone calls, network transit, or actions in real apps.
