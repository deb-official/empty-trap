# Protocol v2: dated log of the judged runs (section 13)

Lock 6b9755f922148aa844734dba9fcd19bc72d81fee. Written from job states, file times and progress counts only; no output has been read.

- **2026-12-16 07:48 EST. Marin-8B's four product scorer jobs will run out of time.** Jobs 2206351, 2206352, 2206355, 2206356 (both parts, both frames) score
  about 0.7 problem-presentations a second, so 8,000 need about 3 h 10 min; the judged submit script gives 3 h (the limit came from the rehearsal's models).
  Slurm refused a longer limit for running jobs. They are left to run out, not cancelled. "It did not finish" allows one rerun, same inputs, seed and code:
  jobs 2211463 to 2211466 (`RERUN=1`, 6 h, rtx-batch), which start only if their first job fails and are cancelled if it ends well. First outputs stay in
  runs/v2 and are hashed here when they end.
- **Same time.** The time limit of the two queued Marin-8B word-problem scorer jobs (2206387, 2206388) was raised from 3 h to 8 h (rtx-batch only) before they started.
  Nothing a score depends on changed.
- v2jw-marin-8b (2206357, the whole-number sample) waits on the first jobs and will be cancelled unrun when they fail; it is submitted again on the files that finish.
- **2026-12-16 10:46 EST.** Timed out at 3 h, files without their closing row: 2206351 (p0, 88,155 rows), 2206352 (p0, second frame, 87,059), 2206355 (p1, 87,847). Each is rerun once:
  2211463 (running since about 09:04), 2211464, 2211465 (queued). 2206356 (p1, second frame) finished in 2:59:51 with its closing row (88,894 lines): complete, so
  its rerun 2211466 cancelled itself. v2jw-marin-8b (2206357) was cancelled unrun. Every other judged job ended well.
- **2026-12-16 12:35 EST. The hand audit's sample is drawn** with the locked sampler and seed (v2-judged/1), from the five models' complete draw-1 files (md5s equal AICR's), while two of
  Marin-8B's scorer reruns were still to end; scorer files play no part in the sample. 100 read and 100 unread replies per model, 50 for a second reader. The reading pages
  (analysis/v2_audit_page.py) show reply and reading only; no mark is pre-set. The keys are not opened before the marks exist. md5s of the sheets and keys:
  - 532c9929b73d42c4edddd20b752531a4 afm-4.5b_audit.tsv
  - 404fc360d5312117b09ddbcbb4b0c657 afm-4.5b_audit_key.jsonl
  - f4c1992e354cb368e5d4fae2c02e7fdf glm4-9b_audit.tsv
  - dfb243d8d012c31f4a2fb2ec8bc2428c glm4-9b_audit_key.jsonl
  - d784c7d2dfb062d8c565080d5d7f5138 granite-8b_audit.tsv
  - 79fa9ff1d47006dbd19a879ae66ca7f6 granite-8b_audit_key.jsonl
  - 2d47902bfe4d1b720e29660cab339f82 marin-8b_audit.tsv
  - 46f0765dffd8e882ba9a2695cb9f81b1 marin-8b_audit_key.jsonl
  - 165ab3453e6ddedcfbae606b82bf29b8 phi4_audit.tsv
  - 39232530bb46515ace48545d164f0247 phi4_audit_key.jsonl
- **2026-12-16 13:53 EST.** Reruns 2211463 (ended 12:03, 89,340 lines, closing row) and 2211464 (ended 13:50, 89,532 lines, closing row) are complete and pulled under the manifest's names (section 13); 93 of 93
  complete files match by md5. First outputs, kept in runs/v2, not complete: p0 margin 49de7ffffa37d688d4f00722d284afe2, p0 margin2 38c665bf789a35c025a50da4cb252be9, p1 margin 387d7f80e0e9c0c6d9b1164d1b289d79.
  Reruns: p0 margin 2388f800073c4c1299b3dc413fc9c2c5, p0 margin2 32848010a304c20a67ecba3c3c8580d1. Still to end: 2211465 (p1 margin), then 2214718 (v2jw-marin-8b). No output has been read.
- **2026-12-16 16:12 EST. Every judged job has ended.** Rerun 2211465 (p1 margin; ended 16:06, 88,736 lines, closing row) is complete, md5 1cf4014ad8ddcab5b2a7be5193fbe99b, and takes the manifest's name; then 2214718 (v2jw-marin-8b, ended 16:10, whole-number sample,
  md5 c356d1258ae8d360823a17d7477855ad). All 95 files the manifest names are pulled and match by md5; none is missing, none is extra. No output has been read. The analysis waits for the hand audit's marks.

- 2026-12-16 23:03 EST, the hand audit's instructions, clarified after the first reader had begun and before any marks file or judged outcome was seen:
  (1) spaces inside a number ("12, 345, 678") do not matter, so an unread reply that is only such a number counts as a bare number and is
  flagged; the page's text said only "spaces around a number". Proposed after looking at the 20 rows of the first reader's page 1, agreed by
  the first reader; it can only add flags. (2) For a reply with several numbers, the protocol's own rule, spelled out: is the number read
  the one the reader takes as the reply's answer. Both are in the instructions that the second reader gets. No row was judged for a reader.
- 2026-12-16 23:09 EST: at the first reader's request, the marks on page 1 (20 rows, 4 flagged) were checked against the written instructions. They follow them; none was changed.
  The other 49 pages have not been looked at for the reader.
- 2026-12-16 23:45 EST: at the first reader's request, pages 1 to 7 (140 rows, 39 flagged; the marks were written into the page file's starting state, 23:42) checked by script against the written rules only: 39 of 39 bare unread replies flagged, 0 of 30 unread replies with other text, 0 of 71 read replies. Whether a read number is the reply's answer was not judged for the reader. No mark changed.

- 2026-12-17 00:15 EST: **THE FIRST READER'S MARKS** (audit-marks-first.tsv, written 00:13, md5 a854f813ade08a01dc5152227d08c422; copied to
  analysis/v2-audit/, split per model there). Checked by script against the written rules: 1,000 rows in the page's order, 55 bare unread
  replies all "should-read", 445 unread replies with other text and 500 read replies all "ok"; none marked "inside". Then, and only then,
  the keys were opened by `v2_audit_sample.py rates` (analysis/v2_audit_rates.txt): misread 0 of 100 in every model; wrongly unread
  AFM-4.5B 54 of 100 (over the 2% line), Marin-8B 1 of 100 (at the line), GLM-4-9B, Granite and Phi-4 0 of 100.
  So section 7's correction applies to AFM-4.5B: a corrected read-out (digit groups split by a comma and a space), logged as a deviation,
  checked by the second reader; the lock's unchanged script's report stays the judged report and the paper's sentences follow it (section
  19's row, decided before the audit); both reports are published with every differing verdict word listed. The second reader's marks are
  not in. v2_analysis.py has NOT run.
- 2026-12-17 00:16 EST: **DEVIATION (section 7's correction), written before v2_analysis.py has run on the judged files:** analysis/v2_analysis_corrected.py
  imports the locked script unchanged (md5 checked) and changes only the strict read-out: where it reads nothing, a first line whose
  number is written with spaces between its digits (with or without commas), and no other digit on that line, is read as that number;
  as in the locked read-out only the first line counts. On the audit's 1,000 replies (`--test`): every reply the reader flagged is
  read, as its digits (55, three of them with irregular groups); 35 more are read anew, all AFM-4.5B replies whose first line is such a
  number followed by working, which the locked read-out reads when the number has no spaces; nothing else changes. To be checked by
  the second reader. The locked script's report stays the judged one.
- 2026-12-17 00:45 EST: **THE SECOND READER'S MARKS** (a person outside the project, asked by the author, who has seen no judged outcome; none existed):
  audit-marks-second.tsv (00:41, md5 be524b9e22fe972dc58c7b7cb392feee): 250 rows in the page's order, 15 should-read, 235 ok; agrees
  with the first reader on 250 of 250. audit-marks-correction.tsv (00:42, md5 362a7bca9a3140caa6b2aff7c167c424): the 90 corrected
  readings, 90 ok: the corrected read-out is confirmed. Copied to analysis/v2-audit/.
  **DEVIATION:** section 7 says the readers are named in the paper; the second reader asked not to be named (the author agrees). The
  paper will say "a second reader outside the project, who asked not to be named". The audit is complete; v2_analysis.py may now run, once.
- 2026-12-17 01:45 EST: **THE JUDGED REPORT**: analysis/v2_report.txt, the locked script, once, Python 3.14.7, --lock 6b9755f…, 00:46:18 to 01:44:15, exit 0, nothing on stderr, md5 9dd580a61441e927d010060445abdf10. Committed before any sentence is written. The corrected run is going.
- 2026-12-17 02:42 EST: **THE CORRECTED REPORT** (analysis/v2_report_corrected.txt, v2_analysis_corrected.py, 01:44 to 02:42, exit 0, nothing on stderr, md5
  7ef248f9f218870d71d33c35eca1ca85) and the diff (analysis/v2_report_diff.txt): 20 verdict words differ, all from one change:
  under the corrected read-out AFM-4.5B's use in the deciding cell is not established, so AFM is not judged; claims 1 and 2 hold 3 of 3
  there (GLM, Granite, Marin), as in the judged report. 9.5.2 turns from a miss to a hit. The paper's sentences follow the judged report.
