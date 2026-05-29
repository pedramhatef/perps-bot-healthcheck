"""Command-line interface for perps-bot-healthcheck."""
import click
from pathlib import Path

from perps_healthcheck import __version__


@click.command()
@click.version_option(version=__version__, prog_name="perps-healthcheck")
@click.argument(
    "path",
    type=click.Path(exists=True, file_okay=True, dir_okay=True, path_type=Path),
)
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False, writable=True, path_type=Path),
    default=None,
    help="Write report to this file instead of stdout.",
)
def main(path: Path, output: Path | None) -> None:
    """Scan a perp-futures trading bot for known bug classes.

    PATH is a file or directory to scan.
    """
    click.echo(f"perps-healthcheck v{__version__}")
    click.echo(f"Scanning: {path.resolve()}")
    click.echo("")
    click.echo("(No checks implemented yet. Next step adds the first one.)")


if __name__ == "__main__":
    main()
