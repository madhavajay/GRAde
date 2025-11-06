#!/usr/bin/env python3

import glob
import os
import re
import sys
from typing import Iterator, Tuple

prog = re.compile(r"\w+\:\s+(\d+)\s+[\w\-]+")


def iter_alignment_blocks(handle: Iterator[str]) -> Iterator[Tuple[str, str, str]]:
	"""Yield (target_line, aln_line, query_line) triples for each block in an alignment file."""
	for _ in range(4):
		next(handle)
	for target_line in handle:
		aln_line = next(handle).strip()
		query_line = next(handle)
		next(handle)
		yield target_line, aln_line, query_line


def fasta_parsing(fn: str, trim_min: int, trim_max: int) -> str:
	seq: list[str] = []
	with open(fn) as handle:
		next(handle)
		for line in handle:
			seq.append(line.strip())
	return "".join(seq)[trim_min - 1 : trim_max]


def aln_parsing(fn: str, trim_min: int, trim_max: int) -> list[str]:
	"""Return query bases aligned to reference positions within [trim_min, trim_max]."""
	span = trim_max - trim_min + 1
	out_seq: list[str] = [" "] * span
	with open(fn) as handle:
		for target_line, aln_line, query_line in iter_alignment_blocks(handle):
			target_seq = re.search(r"\s+([ATCG-]+)\s+", target_line).group(1)
			query_seq = re.search(r"\s+([ATCG-]+)\s+", query_line).group(1)
			target_site = int(prog.search(target_line).group(1)) - 1

			for target_base, query_base in zip(target_seq, query_seq):
				if target_base != "-":
					target_site += 1
					if trim_min <= target_site <= trim_max:
						out_seq[target_site - trim_min] = query_base
	return out_seq


def major_sites(source: str) -> Tuple[list[int], list[int]]:
	cyp_aln = os.path.join(source, "cyp_4k.aln")
	b1_major: list[int] = []
	b2_major: list[int] = []
	with open(cyp_aln) as handle:
		for target_line, aln_line, query_line in iter_alignment_blocks(handle):
			b1_seq = re.search(r"\s+([ATCG-]+)\s+", target_line).group(1)
			b2_seq = re.search(r"\s+([ATCG-]+)\s+", query_line).group(1)
			b1_site = int(prog.search(target_line).group(1)) - 1
			b2_site = int(prog.search(query_line).group(1)) - 1

			for base1, base2 in zip(b1_seq, b2_seq):
				if base1 != "-":
					b1_site += 1
					if base1 != base2:
						b1_major.append(b1_site)
				if base2 != "-":
					b2_site += 1
					if base1 != base2:
						b2_major.append(b2_site)
	return b1_major, b2_major


def main() -> None:
	read_dir = sys.argv[1]
	path = os.path.dirname(os.path.abspath(__file__))
	source = os.path.join(path, "../db")

	b1_min = 84
	b1_max = 3965
	b2_min = 18
	b2_max = 3906

	b1_fa = fasta_parsing(os.path.join(source, "CYP11B1_4k.fasta"), b1_min, b1_max)
	b2_fa = fasta_parsing(os.path.join(source, "CYP11B2_4k.fasta"), b2_min, b2_max)
	b1_major, b2_major = major_sites(source)

	print("Pos\tCount\tMis\tRate\tMajor\tGene")

	b1_count = [0.0] * (b1_max - b1_min + 1)
	b1_mismatch = [0.0] * (b1_max - b1_min + 1)

	for fn in glob.glob(os.path.join(read_dir, "*.b1.aln")):
		seq = aln_parsing(fn, b1_min, b1_max)
		for idx, base in enumerate(seq):
			if base != " ":
				b1_count[idx] += 1
				if base != b1_fa[idx]:
					b1_mismatch[idx] += 1

	for idx, (count, mismatch) in enumerate(zip(b1_count, b1_mismatch)):
		pos = b1_min + idx
		observed = 1 if count == 0 else count
		rate = mismatch / observed
		is_major = "Yes" if pos in b1_major else "No"
		print(f"{pos}\t{int(count)}\t{int(mismatch)}\t{rate:.3f}\t{is_major}\tCYP11B1")

	b2_count = [0.0] * (b2_max - b2_min + 1)
	b2_mismatch = [0.0] * (b2_max - b2_min + 1)

	for fn in glob.glob(os.path.join(read_dir, "*.b2.aln")):
		seq = aln_parsing(fn, b2_min, b2_max)
		for idx, base in enumerate(seq):
			if base != " ":
				b2_count[idx] += 1
				if base != b2_fa[idx]:
					b2_mismatch[idx] += 1

	for idx, (count, mismatch) in enumerate(zip(b2_count, b2_mismatch)):
		pos = b2_min + idx
		observed = 1 if count == 0 else count
		rate = mismatch / observed
		is_major = "Yes" if pos in b2_major else "No"
		print(f"{pos}\t{int(count)}\t{int(mismatch)}\t{rate:.3f}\t{is_major}\tCYP11B2")


if __name__ == "__main__":
	main()
