"""Entry point of the engine service: `python -m propdocs_engine`."""


from propdocs_core.logs import configure_logging
from propdocs_engine.worker import EngineWorker

if __name__ == "__main__":
    configure_logging("engine")
    EngineWorker().run_forever()
