#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="${GRADE_ENV_NAME:-grade}"
ENV_FILE="${GRADE_ENV_FILE:-${REPO_ROOT}/environment.yml}"
CONDA_SUBDIR_OVERRIDE="${GRADE_CONDA_SUBDIR:-osx-64}"

RUNNER="${GRADE_CONDA_EXE:-${MAMBA_EXE:-$(command -v mamba 2>/dev/null || command -v micromamba 2>/dev/null || command -v conda 2>/dev/null || true)}}"

if [[ -z "${RUNNER}" ]]; then
	echo "Error: could not find 'mamba', 'micromamba', or 'conda' on PATH." >&2
	echo "Install one of them (mamba recommended) or set GRADE_CONDA_EXE before running install.sh." >&2
	exit 1
fi

RUNNER_BASENAME="$(basename "${RUNNER}")"

ROOT_PREFIX_DEFAULT="${GRADE_ROOT_PREFIX:-${MAMBA_ROOT_PREFIX:-${MICROMAMBA_ROOT_PREFIX:-${HOME}/micromamba}}}"
export MAMBA_ROOT_PREFIX="${ROOT_PREFIX_DEFAULT}"
export MICROMAMBA_ROOT_PREFIX="${ROOT_PREFIX_DEFAULT}"

if [[ ! -d "${ROOT_PREFIX_DEFAULT}" ]]; then
	if ! mkdir -p "${ROOT_PREFIX_DEFAULT}" 2>/dev/null; then
		echo "Error: unable to create micromamba root prefix at ${ROOT_PREFIX_DEFAULT}." >&2
		echo "Set GRADE_ROOT_PREFIX to a writable location and rerun install.sh." >&2
		exit 1
	fi
fi

if [[ ! -f "${ENV_FILE}" ]]; then
	echo "Error: environment file not found at ${ENV_FILE}" >&2
	exit 1
fi

export CONDA_SUBDIR="${CONDA_SUBDIR_OVERRIDE}"
echo "Using CONDA_SUBDIR=${CONDA_SUBDIR} to target an x86 (osx-64) environment."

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
	declare -a _grade_env_candidates=()
	if [[ -n "${MAMBA_ROOT_PREFIX:-}" ]]; then
		_grade_env_candidates+=("${MAMBA_ROOT_PREFIX}/envs/${ENV_NAME}")
	fi
	if [[ -n "${MICROMAMBA_ROOT_PREFIX:-}" ]]; then
		_grade_env_candidates+=("${MICROMAMBA_ROOT_PREFIX}/envs/${ENV_NAME}")
	fi
	if [[ -n "${CONDA_PREFIX:-}" ]]; then
		_grade_env_candidates+=("${CONDA_PREFIX%/envs/*}/envs/${ENV_NAME}")
	fi
	_grade_env_candidates+=(
		"${HOME}/micromamba/envs/${ENV_NAME}"
		"${HOME}/mambaforge/envs/${ENV_NAME}"
		"${HOME}/miniforge/envs/${ENV_NAME}"
		"${HOME}/miniconda3/envs/${ENV_NAME}"
		"${HOME}/anaconda3/envs/${ENV_NAME}"
	)
	for candidate in "${_grade_env_candidates[@]}"; do
		if [[ -d "${candidate}/conda-meta" ]]; then
			env_exists=1
			break
		fi
	done
fi

if [[ ${env_exists} -eq 1 ]]; then
	echo "Updating existing environment '${ENV_NAME}' from ${ENV_FILE}..."
	if [[ "${RUNNER_BASENAME}" == "micromamba" ]]; then
		"${RUNNER}" install -y -n "${ENV_NAME}" -f "${ENV_FILE}"
	else
		"${RUNNER}" env update --name "${ENV_NAME}" --file "${ENV_FILE}" --prune
	fi
else
	echo "Creating environment '${ENV_NAME}' from ${ENV_FILE}..."
	if [[ "${RUNNER_BASENAME}" == "micromamba" ]]; then
		"${RUNNER}" create -y -n "${ENV_NAME}" -f "${ENV_FILE}"
	else
		"${RUNNER}" env create --name "${ENV_NAME}" --file "${ENV_FILE}"
	fi
fi

echo
echo "Environment '${ENV_NAME}' is ready. Activate with:"
if [[ "${RUNNER_BASENAME}" == "micromamba" ]]; then
	echo "  micromamba activate ${ENV_NAME}"
else
	echo "  conda activate ${ENV_NAME}"
fi
