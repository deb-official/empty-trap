# Log of the symbol test's judged runs (protocol-sym.md, lock ba06b4b2763d4a349735dd45d5429454d0f3090b)

- **2026-12-16 16:12 EST. Submitted once**, after every judged job of protocol v2 had ended (the last at 16:10 EST) and with the lock's hash on the public list since 00:07 EST: 2220466 sym-q1, 2220467 sym-q32, 2220468 sym-granite, 2220469 sym-phi4, from a fresh
  checkout of the lock commit. One thing differs from the locked script: the time limit is 4 h, given on the command line, where the script says 2 h (protocol v2's scorers had run out of time). No output depends on it.
- **2026-12-16 16:45 EST. Three of four ended; nothing read.** sym-q1 (16:14), sym-granite (16:22) and sym-phi4 (16:35) have their closing rows and the right counts (44,002, 44,002 and 132,002 lines). Phi-4's log says FAILED: the process aborted while the engine shut
  down ("terminate called without an active exception"), after all three tasks were done and the closing row was written. The job finished its work and its row count is right, so by the protocol its first output counts and it is not rerun.
  md5: granite ecfa63b1921c31dbb3fb4517f551d9f1, phi4 8bf2eb313f9fc097665855c1ac5c762a. sym-q32 is running (two of three tasks done).
- **2026-12-16 16:57 EST. Read once, with the locked reader** (no difference from the lock in any covered file). sym-q32 ended 16:48 with 132,002 lines, closing row, md5 ae81a284472ce319d4b130ecd2404ab4; q1 md5 04e23e8e4bbd8f2da63f0b19df5eba93. Output: analysis/sym_read.txt.
  **Y1, Y2, Y3 and Y4 HOLD**: all eight cells judged, each statement met in each, three families pass. Predictions met, Y3 (the doubtful one) included. Tabled, professor hint: the first-letter plant comes back on 0.17 to 0.98, so there Y1 and Y2 would be
  contradicted in seven of eight cells; printed in the appendix.
