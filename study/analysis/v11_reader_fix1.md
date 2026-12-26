# Protocol v11: reader fix 1 (part M only)

The locked reader (analysis/v11_read.py, sha256 73040ca0…6d5d4d) read parts F and E once on the node (analysis/v11_F.txt,
v11_E.txt). On part M it stopped (analysis/v11_M.txt, kept unchanged): in the strict check it counted rows by their "set" field
before checking the task's mode, and the attention file's rows have no "set" field (KeyError). The smoke did not reach this line,
since it skips the strict check.

analysis/v11_read_fix1.py is v11_read.py with two changes and no other: that count is made only for the route and patch files
(the attention file is still checked to have 13 x 1,000 rows), and the output's first line names the file that read it. Its
--test passes. It read part M once, on the Mac, from the md5-checked copies of the seven node files
(~/research/data-v11/v11runs), into analysis/v11_M_fix1.txt. Every check the locked reader makes on part M was made: the route
files hold 14,300 rows for each set, the patch files 2,000 for each, the attention file 13,000; the calibration files equal the
locked ones.
