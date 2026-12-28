# NeoQual Operator

voyager-sdk operator for [NeoQual](https://github.com/mskcc/NeoQual-nf) (`dev`). It runs on completed
Tempo Somatic runs, so it is meant to be chained after the TempoSomatic operator.

## What it does

For each Tempo Somatic run it receives (`--run`, or from a Beagle trigger):

1. Skips runs that are not COMPLETED.
2. Reads the pair from the run tags TempoSomatic sets: `sampleNameTumor`, `sampleNameNormal`.
3. Picks NeoQual's inputs from the run's published outputs:
   - `<tumor>__<normal>.somatic.final.maf`
   - `<tumor>__<normal>_hisens.cncf.txt`
   - `<normal>.hla.txt` (Polysolver; Tempo must publish it, see below)
4. Builds one job per pair with a one-row samplesheet (`sample` = `<tumor>__<normal>`), tags for the
   next operator, and `output_directory` = `NEOQUAL_OUTPUT_DIRECTORY/<tumor>__<normal>`.

A pair with a missing or ambiguous input is skipped with a warning, so one bad pair does not stop the batch.

## Requirements

- Tempo must publish the Polysolver HLA file. In `modules/process/LoH/RunPolysolver.nf` of the Tempo
  branch, replace the disabled `publishDir` with:
  `publishDir "${params.outDir}/germline/${idNormal}/polysolver", mode: params.publishDirMode, pattern: "*.hla.txt"`
- The NeoQual pipeline in Beagle needs the `prod` profile (references under `/data1/core006/resources/neoantigen`)
  plus the container profile your cluster uses, set on the Pipeline record (`profiles`).

## Test locally

```bash
pip install -e .
voyager-sdk -vv operator run --run <tempo-somatic-run-id> --dry-run
```
