# GRAde
A GRA detection pipeline

## Clone GRAde via Git Large File Storage (LFS) 
Install Git Large File Storage: https://git-lfs.github.com/
```
sudo apt-get install git-lfs 
# or install with conda
conda install -c conda-forge git-lfs
```
Clone this repository
```
git clone https://github.com/hsu-binfo/GRAde.git
```

## Setup
This project now targets Python 3. Install the dependencies with **mamba** (or **micromamba/conda**, if preferred) using the helper script:

```
./install.sh
```

The script pins `CONDA_SUBDIR` to `osx-64` so the environment resolves to x86 packages (helpful on Apple Silicon). Override the target platform via `GRADE_CONDA_SUBDIR`, use `GRADE_ENV_NAME` to change the environment name, and set `GRADE_ROOT_PREFIX` if you want the conda root to live somewhere other than the default `~/micromamba`. To force a specific solver binary, export `GRADE_CONDA_EXE` (or `MAMBA_EXE`) before running the script.

## Running the pipeline
Use `run.sh` to execute the workflow inside the conda environment. With no arguments it runs the bundled example read:

```
./run.sh
```

Provide your own inputs by passing them through to `GRAde.py`:

```
./run.sh --fastq /path/to/sample.fastq.gz --samplename MySample --outdir /tmp/output
```

Environment variables let you override the defaults consumed by `run.sh` on the fly (`GRADE_FASTQ`, `GRADE_SAMPLE_NAME`, `GRADE_OUTDIR`).
