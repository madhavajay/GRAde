#!/usr/bin/env bash

set -euo pipefail

# Create a micromamba environment with x86_64 (osx-64) packages for the GRAde pipeline.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_NAME="${GRADE_ENV_NAME:-grade-py3}"
ENV_PREFIX="${GRADE_ENV_PREFIX:-${REPO_ROOT}/.micromamba/${ENV_NAME}}"
MICROMAMBA_BIN="${MICROMAMBA_BIN:-$(command -v micromamba || true)}"
ROOT_PREFIX="${GRADE_ROOT_PREFIX:-${REPO_ROOT}/.micromamba/root}"
PKGS_DIR="${GRADE_PKGS_DIR:-${REPO_ROOT}/.micromamba/pkgs}"

if [[ -z "${MICROMAMBA_BIN}" ]]; then
  echo "micromamba not found. Please install micromamba and re-run this script." >&2
  exit 1
fi

# Force micromamba to resolve osx-64 packages even on Apple Silicon.
export MICROMAMBA_SUBDIR="${MICROMAMBA_SUBDIR:-osx-64}"
export MAMBA_ROOT_PREFIX="${ROOT_PREFIX}"
export MICROMAMBA_PKGS_DIRS="${PKGS_DIR}"

mkdir -p "${MAMBA_ROOT_PREFIX}" "${MICROMAMBA_PKGS_DIRS}"

if [[ -e "${ENV_PREFIX}" ]]; then
  echo "Removing existing environment directory at ${ENV_PREFIX}" >&2
  if ! rm -rf "${ENV_PREFIX}"; then
    cat >&2 <<EOF

Failed to remove ${ENV_PREFIX}. Please delete it manually (e.g. with 'micromamba env remove -n ${ENV_NAME}' or 'rm -rf ${ENV_PREFIX}') and re-run this script.

EOF
    exit 1
  fi
fi

CHANNELS=(-c bioconda -c conda-forge)

BASE_PACKAGES=(
  "python=3.8"
  "samtools"
  "bedtools"
  "minimap2"
  "ngmlr"
  "libssw"
  "canu"
)

R_PACKAGES=(
  "r-base>=4.2"
  "r-optparse"
  "r-dplyr"
  "r-magrittr"
  "r-drc"
)

mkdir -p "$(dirname "${ENV_PREFIX}")"

"${MICROMAMBA_BIN}" create -y -p "${ENV_PREFIX}" --platform osx-64 "${CHANNELS[@]}" "${BASE_PACKAGES[@]}"

set +e
"${MICROMAMBA_BIN}" install -y -p "${ENV_PREFIX}" --platform osx-64 "${CHANNELS[@]}" "${R_PACKAGES[@]}"
R_INSTALL_STATUS=$?
set -e

if [[ ${R_INSTALL_STATUS} -ne 0 ]]; then
  echo "Optional R package installation failed. Pipeline core functionality is available, but plotting may be unavailable." >&2
fi

echo
echo "Environment ready at: ${ENV_PREFIX}"
echo "Activate it with: eval \"\$(${MICROMAMBA_BIN} shell hook -s bash)\" && micromamba activate -p ${ENV_PREFIX}"
