#!/usr/bin/env python3

import sys
import re

infile = "cyp.aln"

prog = re.compile(r'\w+\:\s+(\d+)\s+[\w\-]+')

B1_genome = 142873253
B2_genome = 142910558

print("B1\tB1N\tB2\tB2N\tB1_genome\tB2_genome")
with open(infile) as f:
    for _ in range(4):
        next(f)
    for target in f:
        aln = next(f).strip()
        query = next(f)
        next(f)

        target_seq = re.search(r'\s+([ATCG-]+)\s+', target).group(1)
        query_seq = re.search(r'\s+([ATCG-]+)\s+', query).group(1)

        #print target_seq

        target_site = int(prog.search(target).group(1)) - 1
        query_site = int(prog.search(query).group(1)) - 1

        for i in range(len(aln)):
            if target_seq[i] != "-": target_site += 1
            if query_seq[i] != "-": query_site += 1

            if aln[i] == "*" or aln[i] == " ":
                print(
                    "{target_site}\t{target_base}\t{query_site}\t{query_base}\t{b1_genome}\t{b2_genome}".format(
                        target_site=target_site,
                        target_base=target_seq[i],
                        query_site=query_site,
                        query_base=query_seq[i],
                        b1_genome=B1_genome + target_site,
                        b2_genome=B2_genome + query_site,
                    )
                )


