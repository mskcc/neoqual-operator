import logging
import os

from voyager_sdk.operator.operator import Operator

NEOQUAL_OUTPUT_DIRECTORY = "/data1/core006/neoqual-test/v1"

# Tempo somatic publishes every file into its single "outputs" port; NeoQual's inputs are picked by name
MAF_PATTERN = "{tumor}__{normal}.somatic.final.maf"
CNCF_PATTERN = "{tumor}__{normal}_hisens.cncf.txt"
# Polysolver (germline, named after the normal). Tempo must publish it: RunPolysolver.nf has publishDir disabled
HLA_PATTERN = "{normal}.hla.txt"


class NeoQual(Operator):
    """Runs NeoQual on completed Tempo Somatic runs (one job per tumor/normal pair)."""

    logger = logging.getLogger(__name__)

    def __init__(
            self,
            request_id=None,
            run_ids=None,
            pipeline=None,
            pairing=None,
            output_directory_prefix=None,
            file_group=None,
            job_group_id=None,
            job_group_notifier_id=None,
            **kwargs):
        """
        run_ids: ids of Tempo Somatic runs (passed by --run or by a Beagle trigger)
        pipeline: {
            "pipeline_id": "",
            "pipeline_format": "",
            "pipeline_link": "",
            "pipeline_version: "",
            "pipeline_entrypoint": ""
        },
        """
        super().__init__(
            request_id=request_id,
            run_ids=run_ids or [],
            pipeline=pipeline,
            pairing=pairing,
            output_directory_prefix=output_directory_prefix,
            file_group=file_group,
            job_group_id=job_group_id,
            job_group_notifier_id=job_group_notifier_id,
            **kwargs)

    def get_jobs(self):
        """
        :return: A list of dicts where each dict contains
            :app: pipeline id
            :inputs: dict of inputs for the pipeline run
            :name: run name
            :tags: run tags (read by the next operator in the chain)
            :output_directory: where NeoQual writes this pair's results
        """
        jobs = []
        for run in self.get_runs():
            if not run.is_completed:
                self.logger.warning("Skipping run %s: status %s", run.run_id, run.status)
                continue

            tumor, normal = self.get_pair(run)
            if not (tumor and normal):
                self.logger.warning("Skipping run %s: no tumor/normal in tags %s", run.run_id, run.tags)
                continue

            maf = self.find_output(run, MAF_PATTERN.format(tumor=tumor, normal=normal))
            cncf = self.find_output(run, CNCF_PATTERN.format(tumor=tumor, normal=normal))
            hla = self.find_output(run, HLA_PATTERN.format(tumor=tumor, normal=normal))
            if not (maf and cncf and hla):
                self.logger.warning(
                    "Skipping %s__%s (run %s): maf=%s cncf=%s hla=%s",
                    tumor, normal, run.run_id, bool(maf), bool(cncf), bool(hla))
                continue

            jobs.append(self.create_job(run, tumor, normal, maf, cncf, hla))
        return self.unique(jobs)

    @staticmethod
    def get_pair(run):
        """Tumor and normal of a Tempo Somatic run, from the tags TempoSomatic sets on its jobs."""
        return run.tags.get("sampleNameTumor"), run.tags.get("sampleNameNormal")

    def find_output(self, run, file_name):
        files = run.output_files(pattern=file_name)
        if len(files) != 1:
            self.logger.warning("Run %s: expected 1 output named %s, found %s", run.run_id, file_name, len(files))
            return None
        return files[0]

    @staticmethod
    def file_input(run_file):
        """A file input Beagle resolves to its path when it renders the samplesheet."""
        if run_file.file_id:
            return {"class": "File", "location": f"bid://{run_file.file_id}"}
        return {"class": "File", "location": f"iris://{run_file.path}"}

    def create_job(self, run, tumor, normal, maf, cncf, hla):
        sample = f"{tumor}__{normal}"
        inputs = {
            "input": [
                {
                    "sample": sample,
                    "maf": self.file_input(maf),
                    "facets_hisens_cncf": self.file_input(cncf),
                    "hla_file": self.file_input(hla),
                }
            ],
        }
        tags = {
            "sampleNameTumor": tumor,
            "sampleNameNormal": normal,
            "tempoSomaticRunId": run.run_id,
        }
        for key in ("cmoSampleName", "target", "igoRequestId"):
            if run.tags.get(key):
                tags[key] = run.tags[key]
        return dict(
            app=self._pipeline["pipeline_id"],
            inputs=inputs,
            name=f"NeoQual ({normal}, {tumor})",
            tags=tags,
            output_directory=os.path.join(NEOQUAL_OUTPUT_DIRECTORY, sample),
        )

    @staticmethod
    def unique(jobs):
        unique_jobs = []
        for job in jobs:
            if job not in unique_jobs:
                unique_jobs.append(job)
        return unique_jobs
