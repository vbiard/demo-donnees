from demo_reprise_donnees.pipeline import run


def main() -> None:
    """Run the full migration and print a summary."""
    summary = run()
    print(summary.to_string())
