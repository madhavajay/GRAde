#!/usr/bin/env python3

#from sqlalchemy.ext.declarative import declarative_base
#import vcf
import logging
import json
import argparse
#from lib.common import Common
import os
#from lib.common import MetaClass
import sys
import subprocess
import string
import gzip

#class mMinION(Common):
class GARde():
    #__metaclass__ = MetaClass
    #base = declarative_base()
	def __init__(self, args, path):
		self.outdir = args.outdir
		self.samplename = args.samplename
		self.fastq = args.fastq
		self.minReadLength = args.minReadLength
		self.maxReadLength = args.maxReadLength
		self.thread = args.thread
		self.errRate = args.correctedErrorRate
		self.path = path
		self.scripts = os.path.join(path, "scripts")
		self.db = os.path.join(path, "db")
		#self.sangerresults = sangerresults
		#self.confdir = "/data1/BINFO0039_GRA/scripts"

		with open(os.path.join(path, 'config.json')) as json_data_file:
			self.config = json.load(json_data_file)

		# set up logger
		self.logger = logging.getLogger(__name__)
		self.logger.setLevel(logging.INFO)
		# complete setup of logger
		handler = logging.FileHandler(self.outdir + "/pipeline.log", 'w')
		handler.setLevel(logging.INFO)
		formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
		handler.setFormatter(formatter)
		console = logging.StreamHandler()
		console.setLevel(logging.INFO)

		self.logger.addHandler(handler)
		self.logger.addHandler(console)

	def filter(self):
		#samtools view -h N4.trimmed.sorted.bam | awk 'length($10) > 1000 || $1 ~ /^@/' | samtools view -bS > N4.trimmed.sorted.filtered.bam
		tempBam = self.outdir + "/" + self.samplename + ".uncorrected.bam"
		outfile = self.outdir + "/" + self.samplename + ".filtered.fastq"

		## mapping onto chr8 and excluding too short reads
		ngmlr_path = self.config["software"].get("ngmlr")
		if ngmlr_path:
			mapping = """${ngmlr} -r ${ref} -t ${thread} -q ${fq} -x ont | \
				${samtools} sort -@ ${thread} -O BAM > ${out}"""
			command = string.Template(mapping).safe_substitute({
				"ref": os.path.join(self.db, self.config["db"]["genome"]),
				"fq": self.fastq,
				"thread": self.thread,
				"out": tempBam,
				"ngmlr": ngmlr_path,
				"samtools": self.config["software"]["samtools"],
			})
		else:
			mmi_index = self.config["db"].get("mmi_index")
			if not mmi_index:
				raise RuntimeError("Minimap2 selected but no mmi_index specified in config.json")
			mapping = """${minimap2} -ax map-ont -t ${thread} ${ref} ${fq} | \
				${samtools} sort -@ ${thread} -O BAM > ${out}"""
			command = string.Template(mapping).safe_substitute({
				"ref": os.path.join(self.db, mmi_index),
				"fq": self.fastq,
				"thread": self.thread,
				"out": tempBam,
				"minimap2": self.config["software"]["minimap2"],
				"samtools": self.config["software"]["samtools"],
			})
		print("[COMMEND]", command)
		subprocess.check_call(command, shell=True)

		## index temp bam file
		bamindex = "${samtools} index %s" % tempBam
		command = string.Template(bamindex).safe_substitute({
			"samtools": self.config["software"]["samtools"]
		})
		print("[COMMEND]", command)
		subprocess.call(command, shell = True)

		## retrive reads at the CYP11B1/CYP11B2 loci
		region = "chr8:142872206-142918080"
		region_bam = os.path.join(self.outdir, f"{self.samplename}.region.bam")
		raw_fastq = os.path.join(self.outdir, f"{self.samplename}.region.fastq")

		samtools = self.config["software"]["samtools"]

		view_cmd = [
			samtools,
			"view",
			"-b",
			"-o",
			region_bam,
			tempBam,
			region,
		]
		print("[COMMEND]", " ".join(view_cmd))
		subprocess.check_call(view_cmd)

		with open(raw_fastq, "w", encoding="utf-8") as fh:
			fastq_cmd = [samtools, "fastq", region_bam]
			print("[COMMEND]", " ".join(fastq_cmd))
			subprocess.check_call(fastq_cmd, stdout=fh)

		self._filter_fastq_by_length(raw_fastq, outfile, int(self.minReadLength), int(self.maxReadLength))

		for leftover in [raw_fastq, region_bam, region_bam + ".bai"]:
			if os.path.exists(leftover):
				os.remove(leftover)

		#os.remove(tempBam)
		#os.remove(tempBam + ".bai")
		return outfile

	def _filter_fastq_by_length(self, source, dest, min_len, max_len):
		with open(source, "r", encoding="utf-8") as src, open(dest, "w", encoding="utf-8") as dst:
			while True:
				header = src.readline()
				if not header:
					break
				seq = src.readline()
				plus = src.readline()
				qual = src.readline()
				if not qual:
					break

				sequence = seq.rstrip("\n\r")
				if min_len <= len(sequence) <= max_len:
					dst.write(header)
					dst.write(sequence + "\n")
					dst.write(plus)
					dst.write(qual)

	def _prepare_mapping_input(self, read_path):
		if read_path.endswith(".gz"):
			unzipped = os.path.join(self.outdir, os.path.basename(read_path[:-3]))
			with gzip.open(read_path, "rt") as src, open(unzipped, "w", encoding="utf-8") as dst:
				for chunk in src:
					dst.write(chunk)
			return unzipped, True
		return read_path, False

	def read_correction(self, fastq):
		#correct reads
		canu = self.config["software"]["canu"]
		genome_size = self.config.get("pipeline", {}).get("genomeSize", "5k")
		command = [
			canu,
			"-correct",
			"-p",
			self.samplename,
			"-d",
			self.outdir,
			f"genomeSize={genome_size}",
			"-nanopore-raw",
			fastq,
		]
		print("[COMMEND]", " ".join(command))
		subprocess.check_call(command)

		corrected = self.outdir + "/" + self.samplename + ".correctedReads.fasta.gz"
		return corrected

	def mapping(self, fastq):
		use_ngmlr = self.config.get("pipeline", {}).get("use_ngmlr", True)
		if not use_ngmlr:
			self.logger.info("Skipping ngmlr; using minimap2 for mapping")
			return self.mapping_minimap2(fastq)
		outfile = self.outdir + "/" + self.samplename + ".ngmlr.bam"
		mapping_tmpl = """${ngmlr} -r ${ref} -t ${thread} -q ${fq} -x ont | \
			${samtools} sort -@ ${thread} -O BAM > ${out}"""

		fq_path, cleanup = self._prepare_mapping_input(fastq)
		try:
			command = string.Template(mapping_tmpl).safe_substitute({
				"ref": os.path.join(self.db, self.config["db"]["genome"]),
				"fq": fq_path,
				"thread": self.thread,
				"out": outfile,
				"ngmlr": self.config["software"]["ngmlr"],
				"samtools": self.config["software"]["samtools"],
			})
			print(command)
			try:
				subprocess.check_call(command, shell=True)
			except subprocess.CalledProcessError:
				self.logger.warning("ngmlr failed; attempting fallback to minimap2")
				return self.mapping_minimap2(fastq)
		finally:
			if cleanup and os.path.exists(fq_path):
				os.remove(fq_path)

		## index temp bam file
		subprocess.check_call("samtools index %s" % outfile, shell = True)

		return outfile

	def mapping_minimap2(self, fastq):
		outfile = self.outdir + "/" + self.samplename + ".minimap2.bam"
		mapping = """${minimap2} -ax map-ont -t ${thread} -a ${ref} ${fq} | \
			${samtools} sort -@ ${thread} -O BAM > ${out}"""

		fq_path, cleanup = self._prepare_mapping_input(fastq)
		try:
			command = string.Template(mapping).safe_substitute({
				"ref": os.path.join(self.db, self.config["db"]["mmi_index"]),
				"fq": fq_path,
				"thread": self.thread,
				"out": outfile,
				"minimap2": self.config["software"]["minimap2"],
				"samtools": self.config["software"]["samtools"]
			})
			print(command)
			subprocess.check_call(command, shell=True)
		finally:
			if cleanup and os.path.exists(fq_path):
				os.remove(fq_path)
		## index temp bam file
		subprocess.check_call("samtools index %s" % outfile, shell = True)

		return outfile

	def read_correction_2nd(self, fasta):
		outfile = os.path.join(self.outdir, self.samplename + ".summary.txt")

		tempDir = os.path.join(self.outdir, "ssw_temp")
		aln1Dir = os.path.join(tempDir, "aln1")
		aln2Dir = os.path.join(tempDir, "aln2")
		originDir = os.path.join(tempDir, "read.origin")
		editDir = os.path.join(tempDir, "read.edit")
		for dn in [aln1Dir, aln2Dir, originDir, editDir]:
			if not os.path.exists(dn): os.makedirs(dn)

		tempID = 1
		with gzip.GzipFile(fasta, 'rb') as f:
			lines = []
			for line in f:
				lines.append(line.strip().decode())
				if len(lines) == 2:
					fa1 = os.path.join(originDir, "read."+str(tempID)+".fa")
					fa2 = os.path.join(editDir, "read."+str(tempID)+".fa")

					fh = open(fa1, "w")
					fh.write("%s\n%s\n" % (lines[0], lines[1]))
					fh.close()

					b1 = self.ssw(fa1, os.path.join(self.db, self.config["db"]["cyp11b1"]), os.path.join(aln1Dir, "read."+str(tempID)+".b1.aln"))
					b2 = self.ssw(fa1, os.path.join(self.db, self.config["db"]["cyp11b2"]), os.path.join(aln1Dir, "read."+str(tempID)+".b2.aln"))

					run_read_edit = """python %s %s %s > %s""" % (os.path.join(self.scripts, self.config["scripts"]["edit_read"]), b1, b2, fa2)
					subprocess.check_call(run_read_edit, shell = True)

					b1 = self.ssw(fa2, os.path.join(self.db, self.config["db"]["cyp11b1"]), os.path.join(aln2Dir, "read."+str(tempID)+".b1.aln"))
					b2 = self.ssw(fa2, os.path.join(self.db, self.config["db"]["cyp11b2"]), os.path.join(aln2Dir, "read."+str(tempID)+".b2.aln"))

					lines = []
					tempID += 1

		run_multialigner = """python %s %s > %s""" % (os.path.join(self.scripts, self.config["scripts"]["aligner"]), aln2Dir, outfile)
		subprocess.check_call(run_multialigner, shell = True)
		run_funsion_plot = """Rscript %s -f %s -o %s -s %s -b %s""" \
			% (os.path.join(self.scripts, self.config["scripts"]["fusionPlot"]), outfile, self.outdir, self.samplename, os.path.join(self.db, self.config["db"]["blackList"]))
		subprocess.check_call(run_funsion_plot, shell = True)
		os.system('rm -rf %s' % tempDir)

	def ssw(self, fa, ref, out):
		template = """${ssw_test} -c ${ref} ${fa} > ${out}"""
		cmd = string.Template(template).safe_substitute({
			"ref": ref,
			"fa": fa,
			"out": out,
			"ssw_test": self.config["software"]["ssw_test"]
			})
		# print("[COMMAND]", cmd)
		subprocess.call(cmd, shell = True)
		#print(cmd)
		return(out)

	def fqTofa(self, fq):
		fa = os.path.join(self.outdir, self.samplename + ".filtered.fasta")
		subprocess.check_call("sed -n '1~4s/^@/>/p;2~4p' %s > %s" % (fq, fa), shell = True)
		subprocess.check_call("gzip %s" % fa, shell = True)

		outfile = fa + ".gz"
		return(outfile)

def main():
	parser = argparse.ArgumentParser(description='mMinION - Run fastq file for a sample through mitochondraial analysis pipeline', usage='%(prog)s [options]', add_help=False)
	parser.add_argument('--samplename',help='[Required] The name of the sample being processed - files will take this name', required = True)
	parser.add_argument('--fastq',help='[Required] Full path to the Fastq file', required = True)
	parser.add_argument('--outdir',help='[Required] The output directory for all files generated', required = True)
	parser.add_argument('--correctedErrorRate', required = False, default = 0.8)
	parser.add_argument('--minReadLength', required = False, default = 3000)
	parser.add_argument('--maxReadLength', required = False, default = 5000)
	parser.add_argument('--thread', required = False, default = 8)
	parser.add_argument('--skipCorrection', required = False, action = 'store_true')

	toolDir = os.path.dirname(os.path.abspath(sys.argv[0]))

	if len(sys.argv) < 2:
		parser.print_help()
		sys.exit(0)

	args = parser.parse_args()

	if not os.path.exists(args.outdir):
		os.makedirs(args.outdir)

	m = GARde(args, toolDir)
	fq = m.filter()

	if args.skipCorrection:
		fa = m.fqTofa(fq)
		m.read_correction_2nd(fa)
		bam = m.mapping(fq)
	else:
		corrected_fasta = m.read_correction(fq)
		m.read_correction_2nd(corrected_fasta)
		bam = m.mapping(corrected_fasta)

	#bam2 = m.mapping_minimap2(corrected_fastq)

if __name__ == '__main__':
	main()
