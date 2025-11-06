#!/usr/bin/env python3

import re
import sys
from typing import Dict, Iterator, Tuple

AlignmentTable = Dict[float, Dict[str, str]]

prog = re.compile(r"\w+\:\s+(\d+)\s+[\w\-]+")


def iter_alignment_blocks(handle: Iterator[str]) -> Iterator[Tuple[str, str, str]]:
	"""Yield (target_line, aln_line, query_line) triples for each block."""
	for _ in range(4):
		next(handle)
	for target_line in handle:
		aln_line = next(handle).strip()
		query_line = next(handle)
		next(handle)
		yield target_line, aln_line, query_line


def build_edit_table(path: str) -> AlignmentTable:
	table: AlignmentTable = {}
	with open(path) as handle:
		for target_line, aln_line, query_line in iter_alignment_blocks(handle):
			target_seq = re.search(r"\s+([ATCG-]+)\s+", target_line).group(1)
			query_seq = re.search(r"\s+([ATCG-]+)\s+", query_line).group(1)
			query_site = int(prog.search(query_line).group(1)) - 1

			for symbol, target_base, query_base in zip(aln_line, target_seq, query_seq):
				if query_base != "-":
					query_site = int(query_site)
					query_site += 1
				else:
					query_site += 0.1

				pattern = f"{query_base}{target_base}"
				origin = "" if query_base == "-" else query_base
				modified = "" if target_base == "-" else target_base

				if symbol in {"*", " "}:
					table[query_site] = {"origin": origin, "modified": modified, "pattern": pattern}

	return table


def edit_sequence(path: str, edit_table: AlignmentTable) -> str:
	out_seq: list[str] = []
	with open(path) as handle:
		for target_line, aln_line, query_line in iter_alignment_blocks(handle):
			target_seq = re.search(r"\s+([ATCG-]+)\s+", target_line).group(1)
			query_seq = re.search(r"\s+([ATCG-]+)\s+", query_line).group(1)
			query_site = int(prog.search(query_line).group(1)) - 1

			for symbol, target_base, query_base in zip(aln_line, target_seq, query_seq):
				if query_base != "-":
					query_site = int(query_site)
					query_site += 1
				else:
					query_site += 0.1

				pattern = f"{query_base}{target_base}"
				origin = "" if query_base == "-" else query_base
				modified = "" if target_base == "-" else target_base

				if query_site in edit_table and pattern == edit_table[query_site]["pattern"]:
					out_seq.append(modified)
				else:
					out_seq.append(origin)
	return "".join(out_seq)


def main() -> None:
	b1, b2 = sys.argv[1:3]
	edit_table = build_edit_table(b1)
	out_seq = edit_sequence(b2, edit_table)
	print(">temp_fasta")
	print(out_seq)


if __name__ == "__main__":
	main()
