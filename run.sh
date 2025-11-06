#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="${GRADE_ENV_NAME:-grade}"
SAMPLE_NAME_DEFAULT="${GRADE_SAMPLE_NAME:-GRAtesting}"
OUTDIR_DEFAULT="${GRADE_OUTDIR:-${REPO_ROOT}/GRAtesting}"
FASTQ_DEFAULT="${GRADE_FASTQ:-${REPO_ROOT}/example/example1.fastq.gz}"

RUNNER="${GRADE_CONDA_EXE:-${MAMBA_EXE:-$(command -v mamba 2>/dev/null || command -v micromamba 2>/dev/null || command -v conda 2>/dev/null || true)}}"

if [[ -z "${RUNNER}" ]]; then
	echo "Error: neither 'mamba' nor 'conda' was found in PATH." >&2
	exit 1
fi

env_exists=0

if command -v python3 >/dev/null 2>&1; then
    if env_json="$(${RUNNER} env list --json 2>/dev/null)" && info_json="$(${RUNNER} info --json 2>/dev/null)"; then
        if [[ -n "${env_json}" && -n "${info_json}" ]]; then
            export GRADE_ENV_LIST_JSON="${env_json}"
            export GRADE_INFO_JSON="${info_json}"
            export GRADE_TARGET_ENV="${ENV_NAME}"
            if python3 - <<'PY'
import json
import os
from pathlib import Path

target = os.environ["GRADE_TARGET_ENV"]
env_list = json.loads(os.environ["GRADE_ENV_LIST_JSON"])
info = json.loads(os.environ["GRADE_INFO_JSON"])

for env_path in env_list.get("envs", []):
    path_obj = Path(env_path)
    if path_obj.name == target and (path_obj / "conda-meta").exists():
        raise SystemExit(0)

env_dirs = info.get("envs directories") or info.get("envs_dirs") or []
for env_dir in env_dirs:
    candidate = Path(env_dir) / target
    if (candidate / "conda-meta").exists():
        raise SystemExit(0)

raise SystemExit(1)
PY
            then
                env_exists=1
            fi
            unset GRADE_ENV_LIST_JSON GRADE_INFO_JSON GRADE_TARGET_ENV
        fi
    fi
fi

if [[ ${env_exists} -eq 0 ]]; then
    echo "Error: environment '${ENV_NAME}' not found. Run ./install.sh first." >&2
    exit 1
fi

if [[ "$#" -eq 0 ]]; then
	mkdir -p "${OUTDIR_DEFAULT}"
	set -- \
		--fastq "${FASTQ_DEFAULT}" \
		--samplename "${SAMPLE_NAME_DEFAULT}" \
		--outdir "${OUTDIR_DEFAULT}"
fi

CMD=("${RUNNER}" run -n "${ENV_NAME}" python "${REPO_ROOT}/GRAde.py")

"${CMD[@]}" "$@"
