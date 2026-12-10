from pathlib import Path


def check_output_directory(directory):
    directory = Path(directory).resolve()
    if (directory / "FROZEN_REV1_3").is_file():
        raise SystemExit(f"Frozen KiCad design: {directory}. Use a separate review copy.")


def check_output_file(path):
    path = Path(path)
    check_output_directory(path.parent)
    check_output_directory(path.resolve().parent)
