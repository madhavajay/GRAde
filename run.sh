#!/usr/bin/env bash

set -euo pipefail

# Run the bundled example using the micromamba environment created by install.sh.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${REPO_ROOT}"

ENV_NAME="${GRADE_ENV_NAME:-grade-py3}"
ENV_PREFIX="${GRADE_ENV_PREFIX:-${REPO_ROOT}/.micromamba/${ENV_NAME}}"
MICROMAMBA_BIN="${MICROMAMBA_BIN:-$(command -v micromamba || true)}"
ROOT_PREFIX="${GRADE_ROOT_PREFIX:-${REPO_ROOT}/.micromamba/root}"
PKGS_DIR="${GRADE_PKGS_DIR:-${REPO_ROOT}/.micromamba/pkgs}"

export MAMBA_ROOT_PREFIX="${ROOT_PREFIX}"
export MICROMAMBA_PKGS_DIRS="${PKGS_DIR}"

if [[ -z "${MICROMAMBA_BIN}" ]]; then
  echo "micromamba not found. Please install micromamba and re-run this script." >&2
  exit 1
fi

if [[ ! -d "${ENV_PREFIX}" ]]; then
  echo "Environment directory '${ENV_PREFIX}' not found. Run ./install.sh first." >&2
  exit 1
fi

set +u
eval "$("${MICROMAMBA_BIN}" shell hook -s bash)"
micromamba activate -p "${ENV_PREFIX}"
set -u

if [[ "$#" -eq 0 ]]; then
  DEFAULT_OUTDIR="${GRADE_OUTDIR:-${REPO_ROOT}/GRAtesting}"
  mkdir -p "${DEFAULT_OUTDIR}"
  set -- \
    --fastq "${REPO_ROOT}/example/example1.fastq.gz" \
    --samplename "${GRADE_SAMPLE_NAME:-GRAtesting}" \
    --outdir "${DEFAULT_OUTDIR}"
fi

python GRAde.py "$@"
