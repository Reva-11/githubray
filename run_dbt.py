"""Run a dbt build or a named dbt command and propagate its status."""

import sys

from dbt.cli.main import dbtRunner


def main() -> int:
    command = sys.argv[1] if len(sys.argv) > 1 else "build"
    arguments = [
        command,
        "--project-dir",
        "dbt",
        "--profiles-dir",
        "dbt",
    ]
    if len(sys.argv) > 2:
        arguments.extend(["--select", *sys.argv[2:]])

    result = dbtRunner().invoke(arguments)
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
