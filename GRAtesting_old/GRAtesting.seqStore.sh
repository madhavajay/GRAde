#!/bin/sh


#  Paths to things we run.

bin="/Users/madhavajay/micromamba/envs/grade/bin"

pn=/Users/madhavajay/micromamba/envs/grade/bin/perl
pe=`command -v $pn`
pv=`command    $pn --version | grep version`

jn=/Users/madhavajay/micromamba/envs/grade/lib/jvm/bin/java
je=`command -v $jn`
if [ "x$je" = "x" ]; then
   je=$jn
fi
jv=`command    $jn -showversion 2>&1 | head -n 1`

cn=/Users/madhavajay/micromamba/envs/grade/bin/canu
ce=`command -v $cn`
cv=`command    $cn -version`

#  Report paths.

echo ""
echo "Found perl (from '$pn'):"
echo "  $pe"
echo "  $pv"
echo ""
echo "Found java (from '$jn'):"
echo "  $je"
echo "  $jv"
echo ""
echo "Found canu (from '$cn'):"
echo "  $ce"
echo "  $cv"
echo ""

#  Environment for any object storage.

export CANU_OBJECT_STORE_CLIENT=
export CANU_OBJECT_STORE_CLIENT_UA=
export CANU_OBJECT_STORE_CLIENT_DA=
export CANU_OBJECT_STORE_NAMESPACE=
export CANU_OBJECT_STORE_PROJECT=




/Users/madhavajay/micromamba/envs/grade/bin/sqStoreCreate \
  -o ./GRAtesting.seqStore.BUILDING \
  -minlength 1000 \
  -genomesize 5000 \
  -coverage   200 \
  -bias       0 \
  -raw -nanopore GRAtesting.filtered /Users/madhavajay/dev/grade3/GRAde/GRAtesting/GRAtesting.filtered.fastq \
&& \
mv ./GRAtesting.seqStore.BUILDING ./GRAtesting.seqStore \
&& \
exit 0

exit 1
