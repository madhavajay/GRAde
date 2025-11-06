#!/usr/bin/env python3

import sys

resFile = sys.argv[1]
diffFile = sys.argv[2]

res = {}
with open(resFile) as f:
    for line in f:
        data = line.strip().split("\t")
        uid = data.pop(0)
        res[uid] = data

index = 1
with open(diffFile) as f:
    for line in f:
        data = line.strip().split("\t")
        if data[4] in res and data[5] in res:
            print(
                "{index}\t{diff}\t{res_left}\t{res_right}".format(
                    index=index,
                    diff="\t".join(data),
                    res_left="\t".join(res[data[4]]),
                    res_right="\t".join(res[data[5]]),
                )
            )
        elif data[4] in res:
            print(
                "{index}\t{diff}\t{res_left}\tNA\tNA\tNA".format(
                    index=index, diff="\t".join(data), res_left="\t".join(res[data[4]])
                )
            )
        elif data[5] in res:
            print(
                "{index}\t{diff}\tNA\tNA\tNA\t{res_right}".format(
                    index=index, diff="\t".join(data), res_right="\t".join(res[data[5]])
                )
            )
        index += 1
