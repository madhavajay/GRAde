import argparse
import gzip
import json
import logging
import os
import shutil
import string
import subprocess
import sys
from typing import List


class NoFilteredReadsError(Exception):
    """Raised when no reads remain after region/length filtering."""


class GARde:
    REGION = "chr8:142872206-142918080"

    def __init__(self, args: argparse.Namespace, path: str) -> None:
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

        with open(os.path.join(path, "config.json"), encoding="utf-8") as fh:
            self.config = json.load(fh)

        self.python = sys.executable
        self._resolve_software_paths()

        canu_cfg = self.config.get("canu", {})
        self.canu_genome_size = canu_cfg.get("genomeSize", "5k")
        extra_args = canu_cfg.get("extraArgs", [])
        if isinstance(extra_args, list):
            self.canu_extra_args = [str(arg) for arg in extra_args]
        elif isinstance(extra_args, str):
            self.canu_extra_args = [extra_args]
        else:
            raise TypeError("config.json canu.extraArgs must be a list or string")

        self._has_filtered_reads = False
        self._setup_logger()

    def _setup_logger(self) -> None:
        os.makedirs(self.outdir, exist_ok=True)
        self.logger = logging.getLogger(f"GARde.{self.samplename}")
        self.logger.setLevel(logging.INFO)
        self.logger.handlers.clear()

        handler = logging.FileHandler(os.path.join(self.outdir, "pipeline.log"), mode="w")
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        self.logger.addHandler(handler)

        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter("%(message)s"))
        self.logger.addHandler(console)

    def filter(self) -> str:
        temp_bam = os.path.join(self.outdir, f"{self.samplename}.uncorrected.bam")

        mapping_cmd = string.Template(
            "${ngmlr} -r ${ref} -t ${thread} -q ${fq} -x ont | "
            "${samtools} sort -@ ${thread} -O BAM > ${out}"
        ).safe_substitute(
            {
                "ngmlr": self.config["software"]["ngmlr"],
                "ref": os.path.join(self.db, self.config["db"]["genome"]),
                "thread": self.thread,
                "fq": self.fastq,
                "samtools": self.config["software"]["samtools"],
                "out": temp_bam,
            }
        )
        self._run_shell(mapping_cmd, "Mapping reads with ngmlr")

        index_cmd = f"{self.config['software']['samtools']} index {temp_bam}"
        self._run_shell(index_cmd, "Indexing BAM")

        filtered_fastq = os.path.join(self.outdir, f"{self.samplename}.filtered.fastq")
        self._extract_region_fastq(temp_bam, filtered_fastq)

        if not self._has_filtered_reads:
            message = (
                f"No reads passed filtering for region {self.REGION} "
                f"within length range {self.minReadLength}-{self.maxReadLength}."
            )
            self.logger.error(message)
            raise NoFilteredReadsError(message)

        return filtered_fastq

    def read_correction(self, fastq: str) -> str:
        command: List[str] = [
            self.config["software"]["canu"],
            "-correct",
            "-p",
            self.samplename,
            "-d",
            self.outdir,
            f"genomeSize={self.canu_genome_size}",
        ]
        command.extend(self.canu_extra_args)
        command.extend(["-nanopore-raw", fastq])

        self.logger.info("[COMMAND] %s", " ".join(command))
        try:
            subprocess.check_call(command)
        except subprocess.CalledProcessError as exc:
            self.logger.warning("Canu failed with exit code %s; proceeding without correction.", exc.returncode)
            raise FileNotFoundError("Canu did not complete successfully.") from exc

        corrected = os.path.join(self.outdir, f"{self.samplename}.correctedReads.fasta.gz")
        if not os.path.exists(corrected):
            raise FileNotFoundError(
                f"Canu did not produce corrected reads at {corrected}. "
                "Input FASTQ may be empty or Canu aborted early."
            )
        return corrected

    def mapping(self, fastq: str) -> str:
        outfile = os.path.join(self.outdir, f"{self.samplename}.ngmlr.bam")
        mapping = string.Template(
            "${ngmlr} -r ${ref} -t ${thread} -q ${fq} -x ont | "
            "${samtools} sort -@ ${thread} -O BAM > ${out}"
        ).safe_substitute(
            {
                "ref": os.path.join(self.db, self.config["db"]["genome"]),
                "fq": fastq,
                "thread": self.thread,
                "out": outfile,
                "ngmlr": self.config["software"]["ngmlr"],
                "samtools": self.config["software"]["samtools"],
            }
        )
        self._run_shell(mapping, "Mapping corrected reads with ngmlr")
        self._run_shell(f"{self.config['software']['samtools']} index {outfile}", "Indexing BAM")
        return outfile

    def mapping_minimap2(self, fastq: str) -> str:
        outfile = os.path.join(self.outdir, f"{self.samplename}.minimap2.bam")
        mapping = string.Template(
            "${minimap2} -ax map-ont -t ${thread} -a ${ref} ${fq} | "
            "${samtools} sort -@ ${thread} -O BAM > ${out}"
        ).safe_substitute(
            {
                "ref": os.path.join(self.db, self.config["db"]["mmi_index"]),
                "fq": fastq,
                "thread": self.thread,
                "out": outfile,
                "minimap2": self.config["software"]["minimap2"],
                "samtools": self.config["software"]["samtools"],
            }
        )
        self._run_shell(mapping, "Mapping with minimap2")
        self._run_shell(f"{self.config['software']['samtools']} index {outfile}", "Indexing BAM")
        return outfile

    def read_correction_2nd(self, fasta: str) -> None:
        outfile = os.path.join(self.outdir, f"{self.samplename}.summary.txt")
        temp_dir = os.path.join(self.outdir, "ssw_temp")
        aln1_dir = os.path.join(temp_dir, "aln1")
        aln2_dir = os.path.join(temp_dir, "aln2")
        origin_dir = os.path.join(temp_dir, "read.origin")
        edit_dir = os.path.join(temp_dir, "read.edit")

        for dn in (aln1_dir, aln2_dir, origin_dir, edit_dir):
            os.makedirs(dn, exist_ok=True)

        temp_id = 1
        with gzip.open(fasta, "rt", encoding="utf-8") as fh:
            lines: List[str] = []
            for line in fh:
                lines.append(line.strip())
                if len(lines) == 2:
                    fa1 = os.path.join(origin_dir, f"read.{temp_id}.fa")
                    fa2 = os.path.join(edit_dir, f"read.{temp_id}.fa")

                    with open(fa1, "w", encoding="utf-8") as handle:
                        handle.write(f"{lines[0]}\n{lines[1]}\n")

                    b1 = self.ssw(
                        fa1,
                        os.path.join(self.db, self.config["db"]["cyp11b1"]),
                        os.path.join(aln1_dir, f"read.{temp_id}.b1.aln"),
                    )
                    b2 = self.ssw(
                        fa1,
                        os.path.join(self.db, self.config["db"]["cyp11b2"]),
                        os.path.join(aln1_dir, f"read.{temp_id}.b2.aln"),
                    )

                    edit_script = os.path.join(self.scripts, self.config["scripts"]["edit_read"])
                    with open(fa2, "w", encoding="utf-8") as edit_out:
                        subprocess.check_call([self.python, edit_script, b1, b2], stdout=edit_out)

                    b1 = self.ssw(
                        fa2,
                        os.path.join(self.db, self.config["db"]["cyp11b1"]),
                        os.path.join(aln2_dir, f"read.{temp_id}.b1.aln"),
                    )
                    b2 = self.ssw(
                        fa2,
                        os.path.join(self.db, self.config["db"]["cyp11b2"]),
                        os.path.join(aln2_dir, f"read.{temp_id}.b2.aln"),
                    )

                    lines = []
                    temp_id += 1

        aligner_script = os.path.join(self.scripts, self.config["scripts"]["aligner"])
        with open(outfile, "w", encoding="utf-8") as align_out:
            subprocess.check_call([self.python, aligner_script, aln2_dir], stdout=align_out)

        fusion_plot = os.path.join(self.scripts, self.config["scripts"]["fusionPlot"])
        blacklist = os.path.join(self.db, self.config["db"]["blackList"])
        subprocess.check_call(
            [
                "Rscript",
                fusion_plot,
                "-f",
                outfile,
                "-o",
                self.outdir,
                "-s",
                self.samplename,
                "-b",
                blacklist,
            ]
        )
        shutil.rmtree(temp_dir, ignore_errors=True)

    def ssw(self, fa: str, ref: str, out: str) -> str:
        cmd = [
            self.config["software"]["ssw_test"],
            "-c",
            ref,
            fa,
        ]
        with open(out, "w", encoding="utf-8") as handle:
            subprocess.check_call(cmd, stdout=handle)
        return out

    def fqTofa(self, fq: str) -> str:
        fa = os.path.join(self.outdir, f"{self.samplename}.filtered.fasta")
        with open(fq, "r", encoding="utf-8") as source, open(fa, "w", encoding="utf-8") as dest:
            while True:
                header = source.readline()
                if not header:
                    break
                sequence = source.readline()
                plus = source.readline()
                quality = source.readline()
                if not quality:
                    break

                if not header.startswith("@"):
                    continue
                dest.write(">" + header[1:])
                dest.write(sequence)
        subprocess.check_call(["gzip", fa])
        return f"{fa}.gz"

    def _extract_region_fastq(self, bam_path: str, fastq_out: str) -> None:
        filtered_bam = os.path.join(self.outdir, f"{self.samplename}.filtered.bam")
        samtools = self.config["software"]["samtools"]

        view_cmd = [samtools, "view", "-h", bam_path, self.REGION]
        write_cmd = [samtools, "view", "-b", "-o", filtered_bam, "-"]

        view_proc = subprocess.Popen(view_cmd, stdout=subprocess.PIPE)
        write_proc = subprocess.Popen(write_cmd, stdin=subprocess.PIPE)

        assert view_proc.stdout is not None
        assert write_proc.stdin is not None

        total_reads = 0
        kept_reads = 0

        try:
            for line in view_proc.stdout:
                if line.startswith(b"@"):
                    write_proc.stdin.write(line)
                    continue

                fields = line.rstrip(b"\n").split(b"\t")
                if len(fields) < 10:
                    continue

                total_reads += 1
                read_len = len(fields[9])
                if self.minReadLength <= read_len <= self.maxReadLength:
                    write_proc.stdin.write(line)
                    kept_reads += 1
        finally:
            view_proc.stdout.close()
            write_proc.stdin.close()

        view_return = view_proc.wait()
        if view_return != 0:
            raise subprocess.CalledProcessError(view_return, view_cmd)

        write_return = write_proc.wait()
        if write_return != 0:
            raise subprocess.CalledProcessError(write_return, write_cmd)

        self.logger.info(
            "Filtering retained %d of %d reads in region %s (length %s-%s).",
            kept_reads,
            total_reads,
            self.REGION,
            self.minReadLength,
            self.maxReadLength,
        )

        with open(fastq_out, "wb") as fastq_handle:
            subprocess.check_call([samtools, "fastq", "-@", str(self.thread), filtered_bam], stdout=fastq_handle)

        try:
            os.remove(filtered_bam)
        except OSError:
            pass

        self._has_filtered_reads = os.path.exists(fastq_out) and os.path.getsize(fastq_out) > 0

    def _resolve_software_paths(self) -> None:
        software = self.config.setdefault("software", {})
        required = [
            "samtools",
            "bedtools",
            "minimap2",
            "ngmlr",
            "canu",
            "ssw_test",
        ]
        for tool in required:
            candidate = software.get(tool, tool)
            path = shutil.which(candidate)
            if not path:
                raise FileNotFoundError(f"Required tool '{candidate}' not found on PATH.")
            software[tool] = path

    def _run_shell(self, command: str, description: str) -> None:
        self.logger.info("[COMMAND] %s", command)
        subprocess.check_call(command, shell=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the GRAde detection pipeline.",
        usage="%(prog)s --fastq FASTQ --outdir DIR --samplename NAME [options]",
    )
    parser.add_argument("--samplename", required=True, help="Sample name used for output files.")
    parser.add_argument("--fastq", required=True, help="Input FASTQ (gz) read file.")
    parser.add_argument("--outdir", required=True, help="Output directory.")
    parser.add_argument("--correctedErrorRate", default=0.8, type=float)
    parser.add_argument("--minReadLength", default=3000, type=int)
    parser.add_argument("--maxReadLength", default=5000, type=int)
    parser.add_argument("--thread", default=8, type=int)
    parser.add_argument("--skipCorrection", action="store_true")

    tool_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)

    pipeline = GARde(args, tool_dir)

    try:
        filtered_fastq = pipeline.filter()
    except NoFilteredReadsError:
        pipeline.logger.error("Pipeline aborted because no reads were available after filtering.")
        return

    if args.skipCorrection:
        fasta = pipeline.fqTofa(filtered_fastq)
        pipeline.read_correction_2nd(fasta)
        pipeline.mapping(filtered_fastq)
        return

    try:
        corrected_fasta = pipeline.read_correction(filtered_fastq)
    except FileNotFoundError as exc:
        pipeline.logger.warning("%s Falling back to uncorrected reads.", exc)
        fasta = pipeline.fqTofa(filtered_fastq)
        pipeline.read_correction_2nd(fasta)
        pipeline.mapping(filtered_fastq)
        return

    pipeline.read_correction_2nd(corrected_fasta)
    pipeline.mapping(corrected_fasta)


if __name__ == "__main__":
    main()
