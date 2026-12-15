
from pathlib import Path
from datetime import datetime
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = PROJECT_ROOT / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)

RUN_TIME = datetime.now()
LOG_FILE = LOG_DIR / f"etl_{RUN_TIME.strftime('%Y%m%d_%H%M%S')}.log"


PIPELINE_STEPS = [
    ("Clean leads", "src/cleaning.py"),
    ("Clean child records", "src/cleaning_children.py"),
    ("Validate cleaned records", "src/validate_cleaning.py"),
    ("Score and route leads", "src/scoring_routing.py"),
    ("Load SQLite warehouse", "src/load_warehouse.py"),
    ("Generate team queues", "src/generate_team_queues.py"),
    ("Run SQL analytics", "src/run_analytics.py"),
    ("Validate SQLite warehouse", "src/check_warehouse.py"),
]


def write_log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    line = f"[{timestamp}] {message}"

    print(line)

    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(line + "\n")


def run_step(step_name, script_path):

    write_log(f"STARTED: {step_name}")

    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / script_path)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    # Save all script output, including row counts.
    if result.stdout:
        with LOG_FILE.open("a", encoding="utf-8") as log:
            log.write(result.stdout)
        print(result.stdout, end="")

    if result.stderr:
        with LOG_FILE.open("a", encoding="utf-8") as log:
            log.write("\n--- STDERR ---\n")
            log.write(result.stderr)
        print(result.stderr, end="", file=sys.stderr)

    if result.returncode != 0:
        write_log(
            f"FAILED: {step_name} "
            f"(exit code {result.returncode})"
        )
        return False

    write_log(f"COMPLETED: {step_name}")

    return True


def main():

    write_log("========== CRM ETL PIPELINE START ==========")

    successful_steps = 0

    for step_name, script_path in PIPELINE_STEPS:

        success = run_step(step_name, script_path)

        if not success:
            write_log(
                "PIPELINE FAILED. Remaining steps were not executed."
            )
            write_log(f"Log file: {LOG_FILE}")
            return 1

        successful_steps += 1

    write_log(
        f"PIPELINE SUCCESSFUL: "
        f"{successful_steps}/{len(PIPELINE_STEPS)} steps completed."
    )

    write_log("========== CRM ETL PIPELINE END ==========")
    write_log(f"Log file: {LOG_FILE}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
