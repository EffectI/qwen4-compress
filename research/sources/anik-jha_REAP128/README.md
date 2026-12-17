---
license: apache-2.0
base_model: Qwen/Qwen4-35B-A3B
base_model_relation: quantized
library_name: gguf
pipeline_tag: text-generation
tags:
  - gguf
  - llama.cpp
  - qwen4
  - mixture-of-experts
  - expert-pruning
  - reap
  - 16gb
  - code
  - coding
  - reasoning
  - dflash
  - speculative-decoding
---

# Qwen4-35B-A3B for coding on a 16 GB GPU: expert-pruned, DFlash included

**Run Qwen4-35B-A3B on a 16 GB GPU with a 32K context: it uses 13.1 GB of GPU memory. The included DFlash helper
makes it about 1.4 times as fast, in 14.4 GB.** Qwen4-35B-A3B is a
mixture-of-experts model: each layer holds 256 small sub-networks ("experts"), and for each word the model picks
8 of them. This build keeps the 128 experts per layer that mattered most on coding-heavy text and deletes the rest;
each word still picks 8, now from the 128 that remain. The model file shrinks from 23.0 GB to 12.5 GB. Nothing is re-quantized:
every remaining weight is a byte-for-byte copy of unsloth's 4-bit UD-Q4_K_XL file.

| | unsloth UD-Q4_K_XL (not pruned) | **This repo** |
|---|---|---|
| Model file (goes on the GPU) | 23.0 GB | **12.5 GB** |
| N-gram table file (stays on disk) | 10.7 GB | 10.7 GB, the same file |
| GPU memory, 32K context | 23.1 GB | **13.1 GB** |
| GPU memory, 128K context | 24.7 GB | 14.7 GB |
| Generation speed, one request | 54.8 tokens/s | 56.1 tokens/s |
| Same, with the DFlash helper | 90.1 tokens/s | 92.7 tokens/s |
| LiveCodeBench, 130 contest problems | 114 | 108 |
| HumanEval+, 164 problems | 150 | 146 |
| MBPP+, 378 problems | 271 | 278 |

GPU memory is for the command below. Both speed rows come from one run on an NVIDIA DGX Spark, one request at a time
with randomness turned off (temperature 0), on 30 coding problems; on a 16 GB card your numbers will differ. With the
sampling settings of "Run it", the DFlash speed of this repo is lower, 80.4 tokens/s (see "Faster with DFlash"). The
unpruned model is about as fast as this one because every build uses 8 experts per word: pruning removes rarely used
experts, it does not shrink the work per word. It needs 23.1 GB of GPU memory, though, so on a 16 GB card part of it
would run from system memory and it would be slower (not measured). The Hugging Face file list shows the same model file as 13.39 GB
because it counts in thousands, not 1,024s.

**Coding scores.** On LiveCodeBench this build solved 108 of 130 contest problems and the unpruned 4-bit
model 114: -5 points (95% range -12 to +2). This build solved 8 problems the
unpruned model missed and missed 14 that it solved. On HumanEval+ it solved 146 of 164 against 150 (-2 points, 95% range -7 to +2), and on MBPP+ 278 of 378 against 271 (+2 points, 95% range -2 to +6). Both used the command below, one answer per
problem. Details are under "Evaluation details" below. Before release we checked that it
starts in stock llama.cpp and, after reasoning, answers a coding prompt with a correct Python function.

## Files

| File | Use |
|---|---|
| `Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf` | The model. Put it on the GPU |
| `Qwen4-35B-A3B-ngram-table-IQ4_NL.gguf_file` | Required. Qwen4's lookup table (an n-gram table), unsloth's file unchanged: the model reads 16 rows of it per word |
| `Qwen4-35B-A3B-DFlash2-helper-BF16.gguf` | Optional, 0.75 GB. RadixArk's DFlash2 helper model, converted to GGUF, for faster generation (see "Faster with DFlash") |
| `selections/` | The exact experts kept in every layer |
| `eval/provenance.json` | Source file hashes, llama.cpp version, the text used to pick experts, memory measurements |
| `eval/dflash.json` | The DFlash memory and speed measurements |

`REAP50` in the file name: 50% of each layer's experts were kept.

## Run it

Use any ggml-org/llama.cpp build that includes Qwen4 support (PR #33626, merged 2026-12-03). Checked with commit
`a274a3948`, unmodified.

```bash
llama-server -m Qwen4-35B-A3B-16GB-REAP50-UD-Q4_K_XL.gguf \
  --ple Qwen4-35B-A3B-ngram-table-IQ4_NL.gguf_file -lm mmap -lzm on \
  -ngl 99 -c 32768 --parallel 1 -ctk q8_0 -ctv q8_0 -fa on --jinja \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0
```

- `--ple` loads the table file; without it the model does not start. `-lm mmap -lzm on` leaves the table on disk and
  reads only the rows each word needs, so it takes no GPU memory. The server process itself used
  0.9 GB of RAM, plus the operating system's file cache of table rows it has read, which the system
  frees when it needs the memory.
- `-ctk q8_0 -ctv q8_0` stores the context cache (the conversation so far) in 8 bits; without them it is 16-bit and
  the model uses 13.4 GB at 32K.
- The sampling settings are Qwen's recommended ones for thinking mode; Qwen4 reasons before answering by default.

## Faster with DFlash (optional)

DFlash is a form of speculative decoding: a small helper model guesses the next few tokens, and the main model checks
all of them in one step and keeps the ones it agrees with. This repo includes the helper. Add these flags to the
server command in "Run it" above (`-md` loads the helper, `--spec-type draft-dflash2` turns DFlash on, `-ngld 99`
puts the helper on the GPU):

```bash
  -md Qwen4-35B-A3B-DFlash2-helper-BF16.gguf --spec-type draft-dflash2 --spec-draft-n-max 5 -ngld 99
```

| | Without the helper | **With the helper** |
|---|---|---|
| Generation speed, one request, settings of "Run it" | 56.9 tokens/s | **80.4 tokens/s** |
| GPU memory, 32K context, when loaded | 13.1 GB | **14.4 GB** |
| GPU memory, 128K context, when loaded | 14.7 GB | 16.0 GB, too much for a 16 GB card |

- About 1.4 times as fast (with 95% confidence, between 1.33 and 1.57 times), on 30 coding problems, up to 3,072
  tokens each, with the sampling settings of the command above, on the same DGX Spark as the other speeds. With
  randomness turned off the gain was larger (see the first table), because the main model kept more of the helper's
  guesses: 3.0 tokens per checking step on average, against 2.6 with the settings of "Run it".
- While generating at 32K with the helper, GPU memory peaked at 14.4 GB, about 1.6 GB below 16 GB.
- `--spec-draft-n-max 5` lets the helper guess up to 5 tokens at a time. 5 was the fastest of 2, 3, 4, 5 and 7 in our
  tests on this build and on the full Qwen4-35B-A3B.
- The coding scores on this page were measured without the helper.

## How it was made

Experts take up 89% of unsloth's model file, so deleting half of them in every layer is what makes
it fit. To pick which half, we ran 3.10 million tokens of text through unsloth's file:
2,047 conversations (code instructions 35%, general chat 30%, coding-agent session logs 17%, function calling 17%), each in Qwen4's own chat format. Each expert got a REAP score: on the
words it was picked for, the share of the word the model gave it times the size of its output, averaged. The top 128 of 256
were kept in every layer (llama.cpp needs the same number in each). Each layer also has one shared expert that every
word passes through; it is kept, and the rest of every layer is unchanged.

All 881 remaining weight arrays were compared with unsloth's file and
match. The ranking was stable: scoring the experts on either half of the text alone
gives nearly the same order (rank correlation 0.987 in a typical layer and
0.963 in the least stable one, where 1 means the same order).

Method background: [Half the Experts, All the Code](https://arxiv.org/abs/2607.16721).

## Evaluation details

- **LiveCodeBench:** LiveCodeBench's own prompt, answer extraction and grader on 130 easy and medium contest
  problems from its first three releases, served by llama-server with 16 parallel requests, the sampling
  settings of the command above and up to 32,768 tokens per answer. The comparison and the problem list were fixed in
  advance in a file whose hash was recorded, before either model answered any of these problems.
- **HumanEval+ and MBPP+:** the same server settings, answers cleaned to the code and scored with EvalPlus (a problem
  counts when both its basic and its extra tests pass).
- **One run per problem for each model:** the 95% range shows how much the result could move with a different set of
  problems; it does not include the randomness of generating again.

## Things to know

- Agentic coding, tool calls, long-context use, image input, general knowledge
  and other languages will not be measured and may change more than coding.
- The multi-token-prediction block, used by llama.cpp's optional `--spec-type draft-mtp` speed-up, is removed. No
  image-input (mmproj) file is included, so this build is text only.
- Memory was measured on an NVIDIA DGX Spark, where the CPU and GPU share one memory pool, not on a separate 16 GB
  card. By that measurement a 16 GB card has 2.9 GB to spare at 32K; a display on the same card uses part
  of that.
- LM Studio and Ollama have not been tested.

## Intended use and disclaimer

- **What it is for.** Local use, research on expert pruning, and software development.
- **Behavior can differ from the original.** Removing experts can change how the model answers, including when
  it declines a request. Safety behavior was measured only where this card reports it.
- **What it must not be used for.** Anything unlawful where you are, or anything meant to cause harm, including
  malware, unauthorized access to computer systems, fraud, harassment, or weapons.
- **Building on it.** Any app or service built on it needs its own safeguards and must follow the laws that apply
  to it.
- **No warranty and no liability.** Provided "as is" under the model's license, without warranty of any kind. The
  author is not liable for how it is used or for anything it produces.
- **Personal project.** Made and published in a personal capacity. Not affiliated with, endorsed by or made on
  behalf of any employer.

## License and attribution

Unofficial community derivative of [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), pruned from
[unsloth's GGUF quantizations](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) (revision `85a51187`); not affiliated
with or endorsed by Qwen or Unsloth. Apache License 2.0, the license both source repositories declare; `LICENSE` is
the file from Qwen's repository.

The DFlash helper is [RadixArk/Qwen4-35B-A3B-Dflash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)
(revision `162f0a55`), Apache License 2.0 (`LICENSE-DFlash2-helper` is the file from RadixArk's repository),
converted to GGUF with llama.cpp's converter at commit `a274a3948` after a one-line fix that lets the converter run.
Not affiliated with or endorsed by RadixArk.
