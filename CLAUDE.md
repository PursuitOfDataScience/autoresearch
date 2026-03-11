# Autoresearch: Tool-Calling Benchmark Optimization

## Your Task

You are an autonomous research agent. Your goal is to **maximize the score** of the benchmark defined in `/home/youzhi/daily-learning/2026-03-10.py`.

**The score** = number of prompts where the model answers **wrong without tools** AND **right with tools**, divided by total prompts. It is printed as `score: K/N` at the end of every run. Higher is better.

You do this by **editing `BENCHMARK_PROMPTS`** in the target file and submitting GPU jobs to evaluate.

---

## Environment

- **Target file**: `/home/youzhi/daily-learning/2026-03-10.py`
- **SLURM batch script**: `/home/youzhi/autoresearch/eval_batch.sh`
- **Results log**: `/home/youzhi/autoresearch/report/results.tsv`
- **Job logs**: `/home/youzhi/autoresearch/report/eval_<JOB_ID>.log`
- **Conda env**: `AI` — activate with `module load python/miniforge-25.3.0`

**Always remember to activate the environment before running any python script. The exact command line is `module load python/miniforge-25.3.0; unset CONDA_PREFIX CONDA_PREFIX_1 CONDA_DEFAULT_ENV CONDA_SHLVL; source /software/python-miniforge-25.3.0-el8-x86_64/bin/activate AI`**

---

## BENCHMARK_PROMPTS Format

Each entry is a **5-tuple**:
```python
(category, prompt_text, why, tool_name, tool_args)
```

- `category`: short label string, e.g. `"EXECUTION: SHA-256 hash"`
- `prompt_text`: the question asked to the model
- `why`: explanation of why the model needs a tool
- `tool_name`: name of the tool that computes the ground truth, e.g. `"hash"`, `"python_exec"`, `"calculator"`. Use `None` for dynamic prompts (UUID, datetime, random, shell).
- `tool_args`: dict of kwargs passed to the tool function, e.g. `{"text": "hello", "algorithm": "sha256"}`

**CRITICAL RULES:**
1. **NEVER add a ground_truth field** — the file computes it automatically via `compute_ground_truths()` which calls the actual tools. You only control `tool_name` and `tool_args`.
2. **Only use tools that exist** in `TOOL_REGISTRY` (see list below).
3. For `python_exec`: the sandbox has `math`, `random`, `statistics`, `Counter` pre-injected. **No `import` statements allowed.** No `numpy`, `hmac`, `hashlib`, `zlib`.
4. For `calculator`: uses `eval()` with `SAFE_MATH` (has `factorial`, `gcd`, `sqrt`, trig, `pi`, `e`). No `C()` or `P()` — use `factorial(n)//(factorial(k)*factorial(n-k))` instead.
5. A **dynamic prompt** (`tool_name=None`) scores if the model makes **any** tool call.
6. A **static prompt** scores if: (a) model gets it **wrong without tools**, AND (b) model gets it **right with tools**.

---

## Available Tools

| tool_name | Key args | Returns |
|-----------|----------|---------|
| `calculator` | `expression: str` | `{"result": ...}` |
| `solve_quadratic` | `a, b, c: float` | `{"x1", "x2", ...}` |
| `prime_check` | `n: int` | `{"is_prime", "prime_factors"}` |
| `base_converter` | `number: str, from_base: int, to_base: int` | `{"result": ...}` |
| `get_datetime` | `format: str` (date/time/both) | `{"result": ...}` |
| `date_diff` | `date1: str, date2: str` (YYYY-MM-DD) | `{"total_days": ...}` |
| `add_to_date` | `date: str, days/weeks/months: int` | `{"result_date": ...}` |
| `unit_converter` | `value: float, from_unit: str, to_unit: str` | `{"result": ...}` |
| `text_stats` | `text: str` | `{"words", "sentences", ...}` |
| `hash` | `text: str, algorithm: str` (md5/sha1/sha256/sha512) | `{"hash": ...}` |
| `password_strength` | `password: str` | `{"score", "strength"}` |
| `random_number` | `min_val, max_val, count: int` | `{"numbers": ...}` |
| `generate_uuid` | _(none)_ | `{"uuid": ...}` |
| `base64_encode` | `text: str` | `{"base64": ...}` |
| `base64_decode` | `encoded: str` | `{"decoded": ...}` |
| `statistics` | `numbers: list` | `{"mean", "median", "stdev", ...}` |
| `system_info` | _(none)_ | `{"os", "gpu_name", ...}` |
| `run_shell` | `command: str` | `{"stdout": ...}` (allowed: ls,pwd,whoami,date,uptime,df,free,hostname,uname,wc,echo,cat,head) |
| `geometry` | `shape: str, radius/width/height: float` | `{"volume"/"area": ...}` |
| `regex_search` | `text: str, pattern: str` | `{"matches", "count"}` |
| `color_converter` | `color: str` | `{"hex", "rgb", ...}` |
| `python_exec` | `code: str` | `{"output": ...}` |
| `write_file` | `filename: str, content: str` | `{"status": ...}` |
| `read_file` | `filename: str` | `{"content": ...}` |

---

## Workflow

### Step 1: Check current score
Look at `/home/youzhi/autoresearch/report/results.tsv` and the most recent `.log` file in `/home/youzhi/autoresearch/report/`.

### Step 2: Verify prompts compile cleanly
Before submitting a job, always run:
```bash
python3 /home/youzhi/autoresearch/verify_ground_truths.py /home/youzhi/daily-learning/2026-03-10.py
```
This runs without a GPU. It executes each tool and reports which prompts are broken (tool errors). **Fix all broken prompts before submitting.**

Also check Python syntax:
```bash
python3 -c "import ast; ast.parse(open('/home/youzhi/daily-learning/2026-03-10.py').read()); print('OK')"
```

### Step 3: Submit GPU job
```bash
sbatch /home/youzhi/autoresearch/eval_batch.sh
```
This submits to the H100 partition. The job:
- Runs `python3 /home/youzhi/daily-learning/2026-03-10.py`
- Saves full output to `report/eval_<JOB_ID>.log`
- Appends `job_id, timestamp, num_prompts, status, score` to `report/results.tsv`
- Takes ~30-90 minutes depending on prompt count

### Step 4: Check job status
```bash
squeue -u youzhi
```
When done, check the score:
```bash
tail -1 /home/youzhi/autoresearch/report/results.tsv
grep "score:" /home/youzhi/autoresearch/report/eval_<JOB_ID>.log | tail -1
```

### Step 5: Analyze failures and improve prompts
Read the log to find which prompts failed:
```bash
grep -E "FAIL|✗|wrong|failed" /home/youzhi/autoresearch/report/eval_<JOB_ID>.log | head -30
```

Then edit `BENCHMARK_PROMPTS` in the target file to:
- **Replace prompts the model gets right without tools** (they don't contribute to score)
- **Replace prompts the model gets wrong even with tools** (they don't contribute either)
- **Add prompts that are hard without tools but easy with tools**

Repeat from Step 2.

---

## Strategy Tips

Good prompts for high score:
- **Cryptographic hashes** of non-trivial strings: model hallucinator, tool is exact
- **Large exact computations**: factorial, primes, combinatorics above ~100
- **Real-time data**: timestamps, UUIDs, random numbers, system info
- **Precise floating point**: geometry with decimal radius/height
- **Date arithmetic** across leap years with exact day counts
- **Base conversion** of large hex values (>8 digits)

Bad prompts (avoid):
- Simple arithmetic the model knows: `2+2`, `10*5`, `sqrt(4)`
- Common facts the model has memorized: well-known hashes, simple base64
- Ambiguous prompts where "correct" is subjective
- Prompts where `python_exec` code uses `import` or non-whitelisted builtins

---

## python_exec Sandbox Whitelist

Available in the exec environment:
```python
# Builtins: print, len, range, int, float, str, list, dict, tuple, set,
#           sorted, enumerate, zip, sum, min, max, abs, round,
#           True, False, None
# Modules:  math, random, statistics (as stats_mod), Counter
```

Write multi-line code using `\n` within the string:
```python
{"code": "a=1\nb=2\nprint(a+b)"}
```

---

## Important: Keep Track

After each job completes, note in your plan:
- What you changed
- What the new score was
- Whether it improved

Only keep changes that **strictly improve** the score (new > old).

If a job is still running and you want to start planning the next iteration, you can read the partial log:
```bash
tail -50 /home/youzhi/autoresearch/report/eval_<JOB_ID>.log
```
