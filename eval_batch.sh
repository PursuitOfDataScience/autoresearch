#!/bin/bash
#PBS -N eval-bench
#SBATCH --job-name=eval-bench
#SBATCH --account=rcc-staff
#SBATCH --partition=test
#SBATCH --constraint=H100
#SBATCH --exclude=midway3-0423
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --time=02:00:00
#SBATCH --output=/home/youzhi/autoresearch/report/eval_%j.out
#SBATCH --error=/home/youzhi/autoresearch/report/eval_%j.err

set -euo pipefail

TARGET="/home/youzhi/daily-learning/2026-03-10.py"
REPORT_DIR="/home/youzhi/autoresearch/report"
mkdir -p "$REPORT_DIR"

# Temporarily disable nounset for conda activation
set +u
module load python/miniforge-25.3.0
unset CONDA_PREFIX CONDA_PREFIX_1 CONDA_DEFAULT_ENV CONDA_SHLVL
source /software/python-miniforge-25.3.0-el8-x86_64/bin/activate AI
set -u

echo "=== Job $SLURM_JOB_ID started $(date) ==="
echo "=== Node: $SLURM_NODELIST ==="
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || true

# Run the benchmark — it prints "score: K/N" at the very end
python3 "$TARGET" 2>&1 | tee "$REPORT_DIR/eval_${SLURM_JOB_ID}.log"

# Extract and record the score
SCORE=$(grep -oP 'score: \K[0-9]+/[0-9]+' "$REPORT_DIR/eval_${SLURM_JOB_ID}.log" | tail -1)
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
NUM_PROMPTS=$(grep -oP 'Prompts:\s+\K[0-9]+' "$REPORT_DIR/eval_${SLURM_JOB_ID}.log" | tail -1 || echo "?")

echo "$SLURM_JOB_ID	$TIMESTAMP	$NUM_PROMPTS	done	$SCORE" >> "$REPORT_DIR/results.tsv"

echo "=== Job $SLURM_JOB_ID done $(date) | score=$SCORE ==="
