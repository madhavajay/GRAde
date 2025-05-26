#!/bin/bash

# MICROMAMBA_SUBDIR=osx-64 micromamba create -n bioenv-38 python=3.8 canu samtools bedtools ngmlr libssw minimap2 r-base r-optparse r-dplyr r-magrittr r-drc r-optparse -c bioconda -c conda-forge --platform=osx-64

# Initialize micromamba for bash
eval "$(micromamba shell hook --shell bash)"

# Activate your environment
micromamba activate bioenv-38

# Run your pipeline
python3 GRAde.py --fastq example/example1.fastq.gz --samplename GRAtesting --outdir ./GRAtesting

# python3 GRAde.py --fastq example/madhava_3.fastq --samplename madhava --outdir ./madhava --useSpades --minReadLength 100 --maxReadLength 300
# brew install seqtk, spades, gnu-sed canu
# export PATH="/opt/homebrew/opt/gnu-sed/libexec/gnubin:$PATH"
