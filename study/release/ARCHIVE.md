# Code, raw results and readers (anonymised copy for review)

This copy holds what the paper's numbers come from, beyond the released study: the raw model replies, the scripts that read them, and the
text output of each script. The numbers in the paper are copied from those outputs.

## Check it

    python3 -I reproduce.py              # every reader, no GPU, standard library only
    python3 -I reproduce.py sym_read     # one of them

Each line says whether the rerun gives the stored output. `commands.json` lists the command behind each output.

## What is where

| Folder | Contents |
|---|---|
| `code/release` | the released study: code, protocol, raw results |
| `code/penalty` | the training code of the penalty study |
| `code/pilots` | the code that ran most pilots |
| `jobs` | the scripts and run lists of the symbol test, the later pilots and the training runs |
| `data` | raw results, one folder per experiment (JSON lines: a configuration row, then one row per problem) |
| `analysis` | the readers (`NAME.py`) and their stored outputs (`NAME.txt`) |
| `e1-protocol-v1.1.md`, `e1v12/` | the penalty study's protocol and its addendum (the arm without a penalty) |
| `protocol-sym.md`, `sym-log.md` | the symbol test's protocol and its run log |

| Data folder | In the paper |
|---|---|
| `e1tier1`, `e1tier2`, `e1v12` | the penalty study: Tier 1, Tier 2, the arm without a penalty |
| `late`, `signal`, `mixed` | pilots that train models that already copy, or draw the wrong digit's place anew |
| `symtest`, `sym` | the symbol test and its screen |
| `sq`, `sq2` | pilots with answers that are not numbers |
| `pg`, `cr`, `pw`, `mp`, `ph`, `pv-f`, `cc`, `ab2`, `mg` | pilots on presentations, plants, prefixes and certainty |
| `order`, `order2`, `dist` | pilots on digit order and on the certainty of each digit |
| `think`, `think-long`, `think-long2`, `rb`, `rr` | pilots with reasoning |

## What was judged and what was not

The released study, the penalty study and the symbol test were judged by statements and code fixed before their runs. Everything else here is
exploratory.

## What differs from the originals

- Names, paths, commit ids and addresses that lead to the authors were replaced. So the hashes of these files are not those named in the
  protocols; the originals are kept, and the public version will carry them. `e1v12/e1v12_read.py` checks the md5 of `e1_read.py`; here it
  holds the md5 of the anonymised file.
- Rows made from ClashEval's passages are left out because of its terms. The scripts that need them are left out too.
- Protocol v2's data are not here yet.
