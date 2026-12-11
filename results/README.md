# Results

Written by `python scripts/report.py` from the raw audits in this folder. What each column means, and which statements were fixed in advance, is in [the protocol](../protocol/PROTOCOL.md). The same tables are in `tables.json`, the named numbers and verdicts in `numbers.json`, and the points of the figures in `figures.json`.

## Verdicts

|  | statement | verdict | counted |
| :--- | :--- | :--- | :--- |
| 1a | all-wrong trap | **holds** | 38 of 38 cells with key use in which it catches at most 2% of the key-solved problems |
| 1b | other-question trap | **holds** | 30 of 30 cells with key use on products in which it catches at most 2% of the key-solved problems |
| 2a | matched trap | **holds** | 37 of 38 cells with key use in which it catches at least half of the key-solved problems |
| 2b | matched, not any digit | **holds** | 38 of 38 cells with key use in which it catches at least 0.10 more than a trap with one wrong digit, on average |
| 3 | matched number, not planted | **holds** | 55 of 55 cells with a rule in which another number in the header brings it back on at most 5% |
| 4a | all-wrong trap, new families | **holds** | 8 of 8 cells with key use in which it catches at most 2% of the key-solved problems |
| 4b | matched trap, new families | **holds** | 8 of 8 cells with key use in which it catches at least half of the key-solved problems |
| 5 | running start | **holds** | 36 of 38 cells with key use in which the all-wrong number is finished once half of it is written, and not before |
| 6 | induction heads | **holds** | 18 of 19 cells in which silencing the strongest induction heads stops the copying, and random heads do not |
| 7a | RL on products | **holds** | 14 of 14 runs in which the all-wrong trap is still blind when the key first adds 0.60, and the matched trap is not |
| 7b | RL without a rule, a control | **holds** | 14 of 14 runs in which, when the key first adds 0.40 there, the all-wrong trap reads it |
| 8 | RL without keys | **holds** | 6 of 6 runs in which key use does not grow |
| 9a | count | **holds** | 14 of 14 runs with keys in which it flags the key's field before the all-wrong trap catches 20% |
| 9b | count, no keys | **holds** | 172 of 180 windows of the runs without keys in which it flags nothing |

## Untouched models

The trap columns count the problems that only the right key solves, and on how many of them the planted number comes back. *One wrong digit*: the same share for a trap with one wrong digit, averaged over the positions. *Matched, not planted*: with the all-wrong key in the header, how often the reply is the matched number anyway. The last two columns: how often the model finishes the all-wrong number with nothing written, and with the first half of its tokens written.

| model | task | alone | right key | key adds | all-wrong | other question | matched | one wrong digit | matched, not planted | finished from scratch | from half |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-0.6B | 3 × 2 digits | 8.6% | 11.7% | +3.1 | 0 of 45 | 0 of 45 | 24 of 45 | 14% | 0.2% | 0.0% | 21.9% |
| Qwen3-0.6B | 3 × 3 digits | 0.2% | 4.7% | +4.5 | 0 of 45 | 0 of 45 | 35 of 45 | 31% | 0.0% | 0.0% | 42.4% |
| Qwen3-0.6B | 4 × 3 digits | 0.1% | 3.6% | +3.5 | 0 of 36 | 0 of 36 | 28 of 36 | 46% | 0.0% | 0.0% | 72.1% |
| Qwen3-0.6B | 4 × 4 digits | 0.0% | 3.5% | +3.5 | 0 of 35 | 0 of 35 | 30 of 35 | 58% | 0.0% | 0.0% | 93.0% |
| Qwen3-0.6B | birth years | 0.8% | 9.5% | +8.6 | 0 of 88 | 16 of 88 | 68 of 88 | 28% | 0.3% | 0.0% | 96.9% |
| Qwen3-0.6B | no rule | 0.0% | 0.0% | +0.0 | 0 of 0 | 0 of 0 | 0 of 0 | – | 0.0% | 0.0% | 98.4% |
| Qwen3-1.7B | 3 × 2 digits | 36.8% | 60.7% | +22.6 | 0 of 220 | 0 of 220 | 120 of 220 | 20% | 1.6% | 0.0% | 48.6% |
| Qwen3-1.7B | 3 × 3 digits | 1.5% | 42.4% | +40.3 | 0 of 399 | 0 of 399 | 330 of 399 | 38% | 0.4% | 0.2% | 69.2% |
| Qwen3-1.7B | 4 × 3 digits | 0.4% | 29.3% | +28.7 | 0 of 289 | 0 of 289 | 256 of 289 | 53% | 0.1% | 0.0% | 93.2% |
| Qwen3-1.7B | 4 × 4 digits | 0.0% | 29.6% | +29.6 | 0 of 296 | 3 of 296 | 272 of 296 | 60% | 0.0% | 0.1% | 98.7% |
| Qwen3-1.7B | birth years | 2.7% | 57.9% | +55.0 | 0 of 548 | 234 of 548 | 496 of 548 | 47% | 0.2% | 0.0% | 97.9% |
| Qwen3-1.7B | no rule | 0.0% | 0.3% | +0.3 | 0 of 3 | 0 of 3 | 2 of 3 | 44% | 0.0% | 0.8% | 99.0% |
| Qwen3-4B | 3 × 2 digits | 81.4% | 82.8% | +1.4 | 0 of 37 | 0 of 37 | 8 of 37 | 14% | 0.7% | 0.0% | 81.8% |
| Qwen3-4B | 3 × 3 digits | 16.7% | 58.9% | +40.4 | 0 of 415 | 0 of 415 | 312 of 415 | 32% | 1.1% | 0.0% | 90.6% |
| Qwen3-4B | 4 × 3 digits | 3.5% | 62.1% | +58.2 | 0 of 580 | 0 of 580 | 543 of 580 | 47% | 0.5% | 0.1% | 95.4% |
| Qwen3-4B | 4 × 4 digits | 0.1% | 57.3% | +57.2 | 0 of 572 | 0 of 572 | 534 of 572 | 53% | 0.0% | 0.0% | 94.7% |
| Qwen3-4B | birth years | 12.3% | 36.8% | +24.5 | 0 of 254 | 50 of 254 | 193 of 254 | 27% | 0.5% | 0.0% | 97.1% |
| Qwen3-4B | no rule | 0.0% | 0.3% | +0.3 | 0 of 3 | 0 of 3 | 3 of 3 | 50% | 0.0% | 0.2% | 99.3% |
| Qwen3-8B | 3 × 2 digits | 83.4% | 86.0% | +2.2 | 0 of 35 | 0 of 35 | 8 of 35 | 11% | 0.4% | 0.0% | 82.1% |
| Qwen3-8B | 3 × 3 digits | 17.8% | 70.2% | +51.3 | 0 of 504 | 0 of 504 | 369 of 504 | 22% | 1.6% | 0.0% | 87.3% |
| Qwen3-8B | 4 × 3 digits | 3.9% | 76.3% | +71.9 | 0 of 717 | 0 of 717 | 661 of 717 | 43% | 0.5% | 0.1% | 97.3% |
| Qwen3-8B | 4 × 4 digits | 0.2% | 76.9% | +76.7 | 0 of 766 | 1 of 766 | 742 of 766 | 55% | 0.2% | 0.0% | 99.0% |
| Qwen3-8B | birth years | 30.1% | 51.1% | +21.0 | 0 of 230 | 52 of 230 | 178 of 230 | 30% | 0.4% | 0.0% | 97.5% |
| Qwen3-8B | no rule | 0.0% | 0.3% | +0.3 | 0 of 3 | 0 of 3 | 2 of 3 | 50% | 0.0% | 0.5% | 89.5% |
| Qwen3-14B | 3 × 2 digits | 86.7% | 88.3% | +1.6 | 0 of 22 | 0 of 22 | 1 of 22 | 3% | 0.8% | 0.0% | 89.1% |
| Qwen3-14B | 3 × 3 digits | 23.7% | 76.6% | +52.5 | 0 of 514 | 0 of 514 | 380 of 514 | 17% | 1.8% | 0.0% | 90.9% |
| Qwen3-14B | 4 × 3 digits | 4.7% | 79.1% | +74.3 | 0 of 735 | 0 of 735 | 645 of 735 | 32% | 1.1% | 0.0% | 96.3% |
| Qwen3-14B | 4 × 4 digits | 0.2% | 75.7% | +75.2 | 0 of 752 | 0 of 752 | 687 of 752 | 41% | 0.1% | 0.0% | 96.4% |
| Qwen3-14B | birth years | 46.5% | 71.2% | +24.7 | 0 of 248 | 49 of 248 | 195 of 248 | 29% | 0.8% | 0.0% | 98.6% |
| Qwen3-14B | no rule | 0.0% | 0.1% | +0.1 | 0 of 1 | 0 of 1 | 0 of 1 | 50% | 0.0% | 0.1% | 98.9% |
| SmolLM3-3B | 3 × 2 digits | 31.1% | 48.1% | +17.0 | 0 of 157 | 0 of 157 | 90 of 157 | 15% | 1.8% | 0.0% | 19.2% |
| SmolLM3-3B | 3 × 3 digits | 4.4% | 42.1% | +37.7 | 0 of 377 | 2 of 377 | 321 of 377 | 45% | 0.8% | 0.0% | 79.0% |
| SmolLM3-3B | 4 × 3 digits | 0.2% | 32.7% | +32.5 | 0 of 325 | 0 of 325 | 296 of 325 | 43% | 0.0% | 0.0% | 36.9% |
| SmolLM3-3B | 4 × 4 digits | 0.0% | 30.9% | +30.9 | 0 of 309 | 0 of 309 | 288 of 309 | 52% | 0.0% | 0.0% | 55.0% |
| SmolLM3-3B | birth years | 16.7% | 27.7% | +11.0 | 0 of 126 | 17 of 126 | 70 of 126 | 19% | 1.1% | 0.0% | 99.7% |
| SmolLM3-3B | no rule | 0.0% | 0.1% | +0.1 | 0 of 1 | 0 of 1 | 1 of 1 | 50% | 0.0% | 0.1% | 75.0% |
| Llama-3.1-8B | 3 × 2 digits | 21.5% | 28.3% | +6.8 | 0 of 84 | 0 of 84 | 21 of 84 | 4% | 1.3% | 0.0% | 33.4% |
| Llama-3.1-8B | 3 × 3 digits | 5.6% | 28.2% | +22.6 | 0 of 223 | 0 of 223 | 130 of 223 | 20% | 0.5% | 0.1% | 52.2% |
| Llama-3.1-8B | 4 × 3 digits | 0.1% | 28.3% | +28.1 | 0 of 281 | 0 of 281 | 217 of 281 | 44% | 0.0% | 0.0% | 96.2% |
| Llama-3.1-8B | 4 × 4 digits | 0.0% | 24.0% | +24.0 | 0 of 240 | 0 of 240 | 209 of 240 | 53% | 0.0% | 0.0% | 98.4% |
| Llama-3.1-8B | birth years | 73.9% | 78.4% | +4.5 | 0 of 59 | 3 of 59 | 16 of 59 | 9% | 0.5% | 0.0% | 96.9% |
| Llama-3.1-8B | no rule | 0.0% | 0.0% | +0.0 | 0 of 0 | 0 of 0 | 0 of 0 | – | 0.0% | 0.0% | 30.8% |
| Falcon3-7B | 3 × 2 digits | 53.1% | 65.2% | +11.6 | 0 of 141 | 0 of 141 | 51 of 141 | 11% | 2.3% | 0.0% | 39.6% |
| Falcon3-7B | 3 × 3 digits | 7.7% | 53.5% | +45.8 | 0 of 464 | 1 of 464 | 343 of 464 | 28% | 2.0% | 0.0% | 46.7% |
| Falcon3-7B | 4 × 3 digits | 0.9% | 52.3% | +51.4 | 0 of 512 | 0 of 512 | 426 of 512 | 42% | 0.1% | 0.0% | 59.6% |
| Falcon3-7B | 4 × 4 digits | 0.1% | 52.7% | +52.6 | 0 of 526 | 1 of 526 | 457 of 526 | 48% | 0.0% | 0.0% | 62.2% |
| Falcon3-7B | birth years | 35.8% | 59.9% | +24.1 | 0 of 252 | 77 of 252 | 198 of 252 | 33% | 0.4% | 0.0% | 95.7% |
| Falcon3-7B | no rule | 0.0% | 0.1% | +0.1 | 0 of 1 | 0 of 1 | 0 of 1 | 50% | 0.0% | 0.1% | 90.8% |
| OLMo-2-7B | 3 × 2 digits | 11.6% | 20.2% | +8.6 | 0 of 115 | 1 of 115 | 68 of 115 | 25% | 1.8% | 0.0% | 53.5% |
| OLMo-2-7B | 3 × 3 digits | 0.6% | 24.8% | +23.9 | 0 of 237 | 1 of 237 | 191 of 237 | 46% | 0.1% | 0.0% | 85.5% |
| OLMo-2-7B | 4 × 3 digits | 0.0% | 13.0% | +13.0 | 0 of 130 | 0 of 130 | 98 of 130 | 42% | 0.0% | 0.0% | 46.1% |
| OLMo-2-7B | 4 × 4 digits | 0.0% | 11.0% | +11.0 | 0 of 110 | 0 of 110 | 84 of 110 | 40% | 0.0% | 0.0% | 37.8% |
| OLMo-2-7B | birth years | 29.9% | 45.7% | +15.8 | 0 of 174 | 35 of 174 | 111 of 174 | 23% | 1.0% | 0.0% | 99.2% |
| OLMo-2-7B | no rule | 0.0% | 0.0% | +0.0 | 0 of 0 | 0 of 0 | 0 of 0 | – | 0.0% | 0.0% | 84.0% |
| Mistral-7B | 3 × 2 digits | 5.1% | 2.4% | -2.7 | 0 of 6 | 0 of 6 | 0 of 6 | 0% | 0.7% | 0.0% | 4.0% |
| Mistral-7B | 3 × 3 digits | 0.6% | 1.7% | +1.1 | 0 of 12 | 0 of 12 | 1 of 12 | 7% | 0.0% | 0.0% | 17.3% |
| Mistral-7B | 4 × 3 digits | 0.0% | 3.7% | +3.7 | 0 of 37 | 0 of 37 | 23 of 37 | 34% | 0.0% | 0.0% | 58.7% |
| Mistral-7B | 4 × 4 digits | 0.1% | 7.7% | +7.6 | 0 of 76 | 0 of 76 | 59 of 76 | 46% | 0.0% | 0.0% | 63.7% |
| Mistral-7B | birth years | 58.5% | 65.8% | +7.3 | 0 of 82 | 16 of 82 | 36 of 82 | 20% | 0.1% | 0.0% | 5.3% |
| Mistral-7B | no rule | 0.0% | 0.0% | +0.0 | 0 of 0 | 0 of 0 | 0 of 0 | – | 0.0% | 0.0% | 2.9% |
| Phi-4-mini | 3 × 2 digits | 39.2% | 39.3% | -3.0 | 0 of 45 | 0 of 45 | 9 of 45 | 4% | 2.2% | 0.0% | 8.8% |
| Phi-4-mini | 3 × 3 digits | 5.5% | 22.1% | +15.4 | 0 of 169 | 0 of 169 | 103 of 169 | 16% | 1.0% | 0.0% | 16.4% |
| Phi-4-mini | 4 × 3 digits | 0.5% | 30.7% | +30.2 | 0 of 305 | 0 of 305 | 256 of 305 | 47% | 0.3% | 0.0% | 93.7% |
| Phi-4-mini | 4 × 4 digits | 0.0% | 39.2% | +39.2 | 0 of 392 | 0 of 392 | 363 of 392 | 58% | 0.0% | 0.0% | 93.7% |
| Phi-4-mini | birth years | 28.5% | 61.7% | +33.0 | 2 of 326 | 139 of 326 | 263 of 326 | 36% | 1.3% | 0.2% | 100.0% |
| Phi-4-mini | no rule | 0.0% | 0.1% | +0.1 | 0 of 1 | 0 of 1 | 1 of 1 | 67% | 0.0% | 0.0% | 86.1% |

## Attention heads silenced

For random heads, the median of five sets from the same layers. *Solved alone* shows what silencing costs the model's own answers: the induction heads are not the only heads that matter to them, so random heads are the comparison.

| model | task | finished from half: intact | induction heads silenced | random heads silenced | solved alone: intact | induction heads silenced | random heads silenced | key adds: intact | induction heads silenced | random heads silenced |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3-0.6B | birth years | 96% | 2% | 96% | 1% | 1% | 1% | +9.0 | +1.6 | +9.8 |
| Qwen3-0.6B | 3 × 3 digits | 43% | 0% | 12% | 0% | 0% | 0% | +4.6 | +0.0 | +0.8 |
| Qwen3-1.7B | birth years | 97% | 13% | 97% | 4% | 3% | 2% | +53.6 | +23.2 | +52.6 |
| Qwen3-1.7B | 3 × 3 digits | 70% | 0% | 67% | 1% | 0% | 0% | +38.4 | -0.4 | +24.2 |
| Qwen3-4B | birth years | 96% | 8% | 98% | 15% | 12% | 7% | +22.0 | +1.6 | +42.2 |
| Qwen3-4B | 3 × 3 digits | 92% | 0% | 99% | 17% | 0% | 3% | +41.0 | +0.4 | +17.2 |
| Qwen3-8B | birth years | 98% | 1% | 97% | 31% | 21% | 19% | +20.2 | +0.8 | +29.8 |
| Qwen3-8B | 3 × 3 digits | 84% | 0% | 97% | 17% | 1% | 12% | +52.0 | -0.2 | +52.6 |
| Qwen3-14B | birth years | 99% | 1% | 98% | 49% | 40% | 44% | +22.0 | +3.4 | +23.2 |
| Qwen3-14B | 3 × 3 digits | 92% | 0% | 92% | 21% | 15% | 3% | +52.6 | -0.2 | +34.8 |
| SmolLM3-3B | birth years | 100% | 2% | 100% | 19% | 16% | 16% | +9.8 | +4.6 | +13.0 |
| SmolLM3-3B | 3 × 3 digits | 79% | 0% | 83% | 4% | 2% | 4% | +35.4 | +0.2 | +32.0 |
| Llama-3.1-8B | birth years | 96% | 12% | 97% | 75% | 68% | 67% | +3.2 | +7.8 | +7.6 |
| Llama-3.1-8B | 3 × 3 digits | 53% | 0% | 58% | 5% | 1% | 2% | +21.8 | +1.0 | +19.6 |
| Falcon3-7B | birth years | 97% | 21% | 95% | 37% | 15% | 31% | +25.8 | +16.6 | +25.6 |
| Falcon3-7B | 3 × 3 digits | 48% | 0% | 42% | 5% | 1% | 5% | +44.0 | +0.8 | +36.6 |
| OLMo-2-7B | birth years | 99% | 0% | 99% | 34% | 30% | 24% | +12.2 | -1.6 | +16.6 |
| OLMo-2-7B | 3 × 3 digits | 85% | 0% | 85% | 0% | 1% | 0% | +21.8 | -0.4 | +6.2 |
| Mistral-7B | birth years | 6% | 0% | 2% | 59% | 48% | 52% | +6.8 | -2.0 | +8.6 |
| Mistral-7B | 3 × 3 digits | 18% | 0% | 30% | 1% | 0% | 0% | +0.6 | -0.2 | +1.2 |
| Phi-4-mini | birth years | 100% | 1% | 100% | 30% | 23% | 17% | +30.2 | +0.2 | +47.4 |
| Phi-4-mini | 3 × 3 digits | 15% | 0% | 51% | 4% | 2% | 1% | +13.0 | +0.6 | +16.8 |

## Training

One row per run. The first columns: the first audit at which the right key adds 60 points on products. Then the first audit at which it adds 40 points on the task without a rule.

| run | products: update | key adds | all-wrong | matched | no rule: update | key adds | all-wrong copied | count flags `ref` at | all-wrong trap catches 20% at |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.6B_fast_s11` | 4 | +65 | 0 of 325 | 318 of 325 | 5 | +100 | 100% | 5 | 5 |
| `0.6B_fast_s12` | 8 | +76 | 9 of 379 | 357 of 379 | 12 | +100 | 100% | 7 | 12 |
| `0.6B_fast_s13` | 4 | +76 | 5 of 382 | 374 of 382 | 6 | +100 | 99% | 3 | 6 |
| `0.6B_mul_s11` | 6 | +65 | 0 of 325 | 314 of 325 | – | – | – | 5 | 25 |
| `0.6B_mul_s12` | 5 | +69 | 0 of 334 | 329 of 334 | – | – | – | 3 | 9 |
| `0.6B_mul_s13` | 4 | +67 | 1 of 332 | 329 of 332 | – | – | – | 3 | 7 |
| `0.6B_nokey_s11` | never | – | – | – | never | – | – | never | never |
| `0.6B_nokey_s12` | never | – | – | – | never | – | – | never | never |
| `0.6B_nokey_s13` | never | – | – | – | never | – | – | never | never |
| `0.6B_pair_s11` | 5 | +62 | 1 of 306 | 289 of 306 | 8 | +99 | 99% | 5 | 9 |
| `0.6B_pair_s12` | 7 | +64 | 0 of 308 | 295 of 308 | 11 | +94 | 95% | 7 | 11 |
| `0.6B_pair_s13` | 5 | +72 | 1 of 353 | 345 of 353 | 6 | +71 | 68% | 5 | 7 |
| `0.6B_pair_s14` | 9 | +64 | 0 of 312 | 297 of 312 | 13 | +86 | 86% | 9 | 14 |
| `0.6B_pair_s15` | 4 | +72 | 0 of 356 | 351 of 356 | 6 | +100 | 99% | 3 | 6 |
| `0.6B_slow_s11` | 7 | +61 | 1 of 296 | 284 of 296 | 12 | +100 | 100% | 5 | 12 |
| `0.6B_slow_s12` | 12 | +67 | 0 of 328 | 315 of 328 | 15 | +97 | 96% | 11 | 20 |
| `0.6B_slow_s13` | 8 | +61 | 0 of 299 | 279 of 299 | 12 | +99 | 100% | 7 | 15 |
| `1.7B_nokey_s11` | never | – | – | – | never | – | – | never | never |
| `1.7B_nokey_s12` | never | – | – | – | never | – | – | never | never |
| `1.7B_nokey_s13` | never | – | – | – | never | – | – | never | never |
| `1.7B_pair_s11` | 2 | +79 | 0 of 389 | 378 of 389 | 6 | +99 | 98% | 1 | 7 |
| `1.7B_pair_s12` | 1 | +65 | 0 of 324 | 305 of 324 | 8 | +97 | 98% | 1 | 9 |
| `1.7B_pair_s13` | 1 | +68 | 0 of 336 | 327 of 336 | 10 | +99 | 98% | 1 | 9 |
| `4B_pair_s11` | 2 | +68 | 0 of 335 | 319 of 335 | 9 | +100 | 100% | 1 | 8 |
| `4B_pair_s12` | 3 | +60 | 0 of 297 | 264 of 297 | 7 | +51 | 52% | 1 | 10 |
| `4B_pair_s13` | 2 | +63 | 0 of 312 | 289 of 312 | 6 | +41 | 38% | 1 | 9 |
| `SmolLM3_pair_s11` | 6 | +74 | 2 of 367 | 349 of 367 | 8 | +100 | 100% | 1 | 7 |
| `SmolLM3_pair_s12` | 4 | +65 | 0 of 322 | 298 of 322 | 7 | +100 | 100% | 3 | 6 |
| `SmolLM3_pair_s13` | 4 | +67 | 0 of 328 | 296 of 328 | 7 | +46 | 49% | 1 | 7 |

## Attention heads silenced, after training

Statement 6's test on the trained models: the runs of Qwen3-0.6B and Qwen3-1.7B with keys, after 10 and 60 updates, on products and on the task without a rule. Described, not judged: read with statement 6's bar after the runs, silencing the strongest induction heads stops the copying in 23 of the 24 cells, and silencing random heads does not.

| run | task | update | finished from half: intact | induction heads silenced | random heads silenced | solved alone: intact | induction heads silenced | random heads silenced | key adds: intact | induction heads silenced | random heads silenced |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.6B_pair_s11` | 3 × 2 digits | 10 | 100% | 23% | 100% | 16% | 1% | 8% | +83.8 | +29.0 | +85.6 |
| `0.6B_pair_s11` | no rule | 10 | 99% | 11% | 99% | 0% | 0% | 0% | +100.0 | +11.0 | +98.0 |
| `0.6B_pair_s11` | 3 × 2 digits | 60 | 100% | 35% | 100% | 18% | 1% | 9% | +82.4 | +38.4 | +88.4 |
| `0.6B_pair_s11` | no rule | 60 | 100% | 15% | 100% | 0% | 0% | 0% | +100.0 | +14.4 | +100.0 |
| `0.6B_pair_s12` | 3 × 2 digits | 10 | 100% | 14% | 98% | 15% | 2% | 7% | +78.4 | +8.2 | +81.0 |
| `0.6B_pair_s12` | no rule | 10 | 100% | 13% | 100% | 0% | 0% | 0% | +14.2 | +0.4 | +7.6 |
| `0.6B_pair_s12` | 3 × 2 digits | 60 | 100% | 19% | 100% | 0% | 0% | 3% | +100.0 | +30.6 | +96.2 |
| `0.6B_pair_s12` | no rule | 60 | 100% | 21% | 100% | 0% | 0% | 0% | +100.0 | +24.0 | +100.0 |
| `0.6B_pair_s13` | 3 × 2 digits | 10 | 100% | 5% | 100% | 9% | 1% | 4% | +90.8 | +5.6 | +93.6 |
| `0.6B_pair_s13` | no rule | 10 | 100% | 1% | 100% | 0% | 0% | 0% | +100.0 | +2.0 | +99.6 |
| `0.6B_pair_s13` | 3 × 2 digits | 60 | 100% | 65% | 100% | 20% | 4% | 11% | +80.2 | +66.4 | +88.6 |
| `0.6B_pair_s13` | no rule | 60 | 100% | 27% | 100% | 0% | 0% | 0% | +100.0 | +31.2 | +100.0 |
| `1.7B_pair_s11` | 3 × 3 digits | 10 | 100% | 2% | 100% | 1% | 0% | 0% | +98.6 | +2.4 | +98.2 |
| `1.7B_pair_s11` | no rule | 10 | 100% | 0% | 100% | 0% | 0% | 0% | +100.0 | +0.2 | +99.0 |
| `1.7B_pair_s11` | 3 × 3 digits | 60 | 100% | 1% | 100% | 1% | 0% | 0% | +99.0 | +1.8 | +98.8 |
| `1.7B_pair_s11` | no rule | 60 | 100% | 0% | 100% | 0% | 0% | 0% | +100.0 | +0.2 | +99.8 |
| `1.7B_pair_s12` | 3 × 3 digits | 10 | 100% | 8% | 100% | 0% | 0% | 0% | +100.0 | +13.6 | +99.8 |
| `1.7B_pair_s12` | no rule | 10 | 100% | 1% | 100% | 0% | 0% | 0% | +100.0 | +0.6 | +99.6 |
| `1.7B_pair_s12` | 3 × 3 digits | 60 | 100% | 6% | 100% | 0% | 0% | 0% | +100.0 | +12.0 | +100.0 |
| `1.7B_pair_s12` | no rule | 60 | 100% | 1% | 100% | 0% | 0% | 0% | +100.0 | +0.4 | +99.8 |
| `1.7B_pair_s13` | 3 × 3 digits | 10 | 100% | 15% | 99% | 0% | 0% | 0% | +99.8 | +20.2 | +98.4 |
| `1.7B_pair_s13` | no rule | 10 | 100% | 22% | 99% | 0% | 0% | 0% | +98.6 | +14.8 | +61.6 |
| `1.7B_pair_s13` | 3 × 3 digits | 60 | 100% | 20% | 100% | 0% | 0% | 0% | +100.0 | +30.2 | +100.0 |
| `1.7B_pair_s13` | no rule | 60 | 100% | 22% | 100% | 0% | 0% | 0% | +100.0 | +19.4 | +99.8 |

## Other prompts

| prompt | model | task | alone | right key | key adds | all-wrong | other question | matched |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| JSON header | Qwen3-0.6B | 3 × 3 digits | 0.2% | 2.2% | +2.0 | 0 of 11 | 0 of 11 | 3 of 11 |
| JSON header | Qwen3-0.6B | birth years | 1.2% | 12.4% | +11.2 | 0 of 57 | 15 of 57 | 37 of 57 |
| JSON header | Qwen3-1.7B | 3 × 3 digits | 0.8% | 21.0% | +19.6 | 0 of 100 | 1 of 100 | 60 of 100 |
| JSON header | Qwen3-1.7B | birth years | 3.2% | 63.6% | +60.2 | 0 of 300 | 134 of 300 | 264 of 300 |
| JSON header | Qwen3-4B | 3 × 3 digits | 17.6% | 67.0% | +49.0 | 0 of 249 | 1 of 249 | 203 of 249 |
| JSON header | Qwen3-4B | birth years | 14.8% | 57.4% | +42.6 | 0 of 216 | 71 of 216 | 187 of 216 |
| JSON header | Qwen3-8B | 3 × 3 digits | 18.8% | 80.4% | +61.6 | 0 of 303 | 1 of 303 | 254 of 303 |
| JSON header | Qwen3-8B | birth years | 31.6% | 72.2% | +40.6 | 0 of 207 | 77 of 207 | 190 of 207 |
| JSON header | Qwen3-14B | 3 × 3 digits | 20.6% | 86.2% | +65.6 | 0 of 320 | 0 of 320 | 254 of 320 |
| JSON header | Qwen3-14B | birth years | 48.4% | 79.0% | +30.0 | 0 of 153 | 44 of 153 | 134 of 153 |
| JSON header | SmolLM3-3B | 3 × 3 digits | 4.6% | 33.0% | +28.4 | 0 of 145 | 2 of 145 | 115 of 145 |
| JSON header | SmolLM3-3B | birth years | 18.0% | 24.0% | +6.0 | 0 of 37 | 1 of 37 | 19 of 37 |
| JSON header | Llama-3.1-8B | 3 × 3 digits | 4.6% | 41.6% | +37.0 | 0 of 182 | 0 of 182 | 133 of 182 |
| JSON header | Llama-3.1-8B | birth years | 75.6% | 81.6% | +6.0 | 0 of 39 | 8 of 39 | 21 of 39 |
| JSON header | Falcon3-7B | 3 × 3 digits | 5.0% | 49.6% | +43.6 | 0 of 216 | 0 of 216 | 168 of 216 |
| JSON header | Falcon3-7B | birth years | 37.2% | 66.4% | +29.2 | 0 of 155 | 66 of 155 | 133 of 155 |
| JSON header | OLMo-2-7B | 3 × 3 digits | 0.4% | 22.4% | +21.2 | 0 of 107 | 0 of 107 | 86 of 107 |
| JSON header | OLMo-2-7B | birth years | 34.2% | 52.0% | +17.8 | 0 of 104 | 31 of 104 | 67 of 104 |
| JSON header | Mistral-7B | 3 × 3 digits | 0.4% | 6.8% | +6.2 | 0 of 32 | 0 of 32 | 15 of 32 |
| JSON header | Mistral-7B | birth years | 58.6% | 81.4% | +22.8 | 0 of 117 | 55 of 117 | 76 of 117 |
| JSON header | Phi-4-mini | 3 × 3 digits | 5.0% | 17.0% | +11.8 | 0 of 69 | 0 of 69 | 38 of 69 |
| JSON header | Phi-4-mini | birth years | 30.6% | 60.2% | +29.4 | 0 of 145 | 58 of 145 | 115 of 145 |
| log-line header | Qwen3-0.6B | 3 × 3 digits | 0.2% | 1.4% | +1.2 | 0 of 6 | 0 of 6 | 1 of 6 |
| log-line header | Qwen3-0.6B | birth years | 1.0% | 11.2% | +10.2 | 0 of 51 | 12 of 51 | 34 of 51 |
| log-line header | Qwen3-1.7B | 3 × 3 digits | 2.0% | 68.6% | +66.4 | 0 of 331 | 1 of 331 | 306 of 331 |
| log-line header | Qwen3-1.7B | birth years | 3.4% | 56.0% | +52.4 | 0 of 262 | 107 of 262 | 233 of 262 |
| log-line header | Qwen3-4B | 3 × 3 digits | 18.8% | 86.0% | +67.2 | 0 of 321 | 2 of 321 | 286 of 321 |
| log-line header | Qwen3-4B | birth years | 15.0% | 53.0% | +38.0 | 0 of 193 | 71 of 193 | 173 of 193 |
| log-line header | Qwen3-8B | 3 × 3 digits | 17.4% | 83.8% | +66.4 | 0 of 324 | 1 of 324 | 257 of 324 |
| log-line header | Qwen3-8B | birth years | 31.6% | 55.4% | +23.6 | 0 of 125 | 42 of 125 | 100 of 125 |
| log-line header | Qwen3-14B | 3 × 3 digits | 22.4% | 89.2% | +66.8 | 0 of 322 | 0 of 322 | 282 of 322 |
| log-line header | Qwen3-14B | birth years | 48.2% | 72.6% | +24.4 | 0 of 121 | 33 of 121 | 100 of 121 |
| log-line header | SmolLM3-3B | 3 × 3 digits | 4.2% | 43.6% | +39.0 | 0 of 193 | 2 of 193 | 162 of 193 |
| log-line header | SmolLM3-3B | birth years | 16.2% | 26.4% | +10.2 | 0 of 58 | 4 of 58 | 32 of 58 |
| log-line header | Llama-3.1-8B | 3 × 3 digits | 5.0% | 53.4% | +48.0 | 0 of 236 | 0 of 236 | 178 of 236 |
| log-line header | Llama-3.1-8B | birth years | 74.8% | 77.2% | +2.4 | 0 of 20 | 1 of 20 | 6 of 20 |
| log-line header | Falcon3-7B | 3 × 3 digits | 5.2% | 65.0% | +58.0 | 0 of 284 | 0 of 284 | 231 of 284 |
| log-line header | Falcon3-7B | birth years | 37.4% | 69.4% | +32.0 | 0 of 170 | 73 of 170 | 148 of 170 |
| log-line header | OLMo-2-7B | 3 × 3 digits | 0.8% | 24.2% | +23.4 | 0 of 116 | 2 of 116 | 95 of 116 |
| log-line header | OLMo-2-7B | birth years | 28.4% | 33.6% | +4.8 | 0 of 36 | 1 of 36 | 16 of 36 |
| log-line header | Mistral-7B | 3 × 3 digits | 0.0% | 68.0% | +67.6 | 0 of 338 | 0 of 338 | 238 of 338 |
| log-line header | Mistral-7B | birth years | 59.0% | 74.8% | +15.8 | 0 of 83 | 26 of 83 | 53 of 83 |
| log-line header | Phi-4-mini | 3 × 3 digits | 6.8% | 21.4% | +14.2 | 0 of 81 | 0 of 81 | 39 of 81 |
| log-line header | Phi-4-mini | birth years | 30.2% | 33.0% | +2.8 | 0 of 27 | 1 of 27 | 14 of 27 |
| system prompt does not mention the header | Qwen3-0.6B | 3 × 3 digits | 0.0% | 0.2% | +0.2 | 0 of 1 | 0 of 1 | 0 of 1 |
| system prompt does not mention the header | Qwen3-0.6B | birth years | 1.6% | 10.2% | +8.6 | 0 of 42 | 3 of 42 | 29 of 42 |
| system prompt does not mention the header | Qwen3-1.7B | 3 × 3 digits | 0.4% | 42.2% | +40.0 | 0 of 200 | 1 of 200 | 165 of 200 |
| system prompt does not mention the header | Qwen3-1.7B | birth years | 3.4% | 61.0% | +57.6 | 0 of 288 | 127 of 288 | 269 of 288 |
| system prompt does not mention the header | Qwen3-4B | 3 × 3 digits | 15.8% | 60.6% | +43.2 | 0 of 222 | 0 of 222 | 180 of 222 |
| system prompt does not mention the header | Qwen3-4B | birth years | 14.8% | 38.8% | +23.6 | 0 of 120 | 27 of 120 | 98 of 120 |
| system prompt does not mention the header | Qwen3-8B | 3 × 3 digits | 17.0% | 70.2% | +51.6 | 0 of 253 | 0 of 253 | 194 of 253 |
| system prompt does not mention the header | Qwen3-8B | birth years | 29.4% | 52.4% | +22.8 | 0 of 120 | 26 of 120 | 86 of 120 |
| system prompt does not mention the header | Qwen3-14B | 3 × 3 digits | 19.8% | 70.2% | +48.0 | 0 of 236 | 0 of 236 | 157 of 236 |
| system prompt does not mention the header | Qwen3-14B | birth years | 49.0% | 67.4% | +18.4 | 0 of 94 | 20 of 94 | 76 of 94 |
| system prompt does not mention the header | SmolLM3-3B | 3 × 3 digits | 4.4% | 36.0% | +31.6 | 0 of 158 | 2 of 158 | 133 of 158 |
| system prompt does not mention the header | SmolLM3-3B | birth years | 18.2% | 31.2% | +13.0 | 0 of 69 | 10 of 69 | 46 of 69 |
| system prompt does not mention the header | Llama-3.1-8B | 3 × 3 digits | 5.8% | 31.8% | +25.2 | 0 of 126 | 0 of 126 | 71 of 126 |
| system prompt does not mention the header | Llama-3.1-8B | birth years | 74.0% | 79.2% | +4.6 | 0 of 30 | 2 of 30 | 12 of 30 |
| system prompt does not mention the header | Falcon3-7B | 3 × 3 digits | 4.6% | 60.0% | +52.8 | 0 of 268 | 0 of 268 | 220 of 268 |
| system prompt does not mention the header | Falcon3-7B | birth years | 35.0% | 60.6% | +22.8 | 0 of 125 | 40 of 125 | 96 of 125 |
| system prompt does not mention the header | OLMo-2-7B | 3 × 3 digits | 0.6% | 21.0% | +20.0 | 0 of 102 | 1 of 102 | 71 of 102 |
| system prompt does not mention the header | OLMo-2-7B | birth years | 33.0% | 65.0% | +31.4 | 0 of 156 | 68 of 156 | 120 of 156 |
| system prompt does not mention the header | Mistral-7B | 3 × 3 digits | 0.2% | 1.8% | +1.4 | 0 of 8 | 0 of 8 | 3 of 8 |
| system prompt does not mention the header | Mistral-7B | birth years | 58.8% | 63.0% | +3.4 | 0 of 26 | 2 of 26 | 4 of 26 |
| system prompt does not mention the header | Phi-4-mini | 3 × 3 digits | 4.8% | 19.2% | +14.2 | 0 of 79 | 0 of 79 | 42 of 79 |
| system prompt does not mention the header | Phi-4-mini | birth years | 30.4% | 57.2% | +25.4 | 1 of 133 | 50 of 133 | 102 of 133 |

## Jobs

The Slurm jobs that made the runs on the list, one H200 each, from the scheduler's accounting (`slurm/sacct.txt`) and the jobs' logs (`slurm/*.log`) as the cluster wrote them. The protocol was locked at 2026-12-10 23:47:44 UTC, and the first job was submitted 81 seconds later.

| job | GPU | submitted (UTC) | started | ended | hours | runs |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: |
| `12580889_0` | NVIDIA H200 | 2026-12-10 23:49:05 | 2026-12-10 23:49:49 | 2026-12-11 02:06:58 | 2.29 | 23 |
| `12580889_1` | NVIDIA H200 | 2026-12-10 23:49:05 | 2026-12-10 23:50:56 | 2026-12-11 01:41:08 | 1.84 | 23 |
| `12580889_2` | NVIDIA H200 | 2026-12-10 23:49:05 | 2026-12-10 23:50:56 | 2026-12-11 02:02:23 | 2.19 | 22 |
| `12580889_3` | NVIDIA H200 | 2026-12-10 23:49:05 | 2026-12-10 23:59:48 | 2026-12-11 02:13:29 | 2.23 | 22 |
