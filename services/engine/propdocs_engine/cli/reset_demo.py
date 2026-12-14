"""One command to a clean demo state: reseed + full pipeline.  Usage: python -m propdocs_engine.cli.reset_demo"""

from propdocs_engine.cli import run_pipeline, seed_all

if __name__ == "__main__":
    seed_all.main()
    run_pipeline.main()
