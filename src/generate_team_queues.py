
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = PROJECT_ROOT / "output" / "lifecycle_assignments.csv"
QUEUE_DIR = PROJECT_ROOT / "output" / "team_queues"


def main():

    print("\n========== GENERATING TEAM QUEUES ==========")

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Missing input file: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "lead_id",
        "first_name",
        "last_name",
        "email",
        "company",
        "lifecycle_stage",
        "team_owner",
        "priority",
        "lead_score",
        "routing_reason"
    ]

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    if df["lead_id"].duplicated().any():
        raise ValueError("Duplicate lead IDs found in assignments.")

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)

    teams = [
        "Inside Sales",
        "Enterprise Sales",
        "Customer Success (Onboarding)",
        "Service",
        "Renewals",
        "Win-back",
        "Account Management",
        "Marketing Nurture",
        "Reactivation"
    ]

    total_queued = 0

    for team in teams:

        team_df = df[df["team_owner"] == team].copy()

        # Sort urgent work first, then higher scores.
        team_df["priority_rank"] = team_df["priority"].map({
            "P1": 1,
            "P2": 2,
            "P3": 3
        })

        team_df = team_df.sort_values(
            ["priority_rank", "lead_score"],
            ascending=[True, False]
        )

        team_df = team_df.drop(columns=["priority_rank"])

        # Use a filesystem-safe filename.
        filename = (
            team.lower()
            .replace(" ", "_")
            .replace("(", "")
            .replace(")", "")
            + "_queue.csv"
        )

        output_path = QUEUE_DIR / filename

        team_df[required_columns].to_csv(
            output_path,
            index=False
        )

        count = len(team_df)
        total_queued += count

        print(f"{team}: {count} leads -> {filename}")

    print("\n========== QUEUE VALIDATION ==========")

    print(f"Total assignments: {len(df)}")
    print(f"Total queued leads: {total_queued}")

    if total_queued != len(df):
        raise ValueError("Some leads were not included in team queues.")

    print("PASS: All leads are assigned to exactly one team queue.")


if __name__ == "__main__":
    main()
