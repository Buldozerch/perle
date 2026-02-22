from rich.box import SQUARE
from rich.console import Console
from rich.table import Table
from rich.text import Text


def show_channel_info(project_name):
    console = Console()

    table = Table(
        show_header=False,
        box=SQUARE,
        border_style="bright_green",
        pad_edge=True,
        width=70,
    )

    table.add_column("Content", style="bright_green", justify="center")

    table.add_row(Text("─" * 40, style="bright_green"))
    table.add_row(Text(f" {project_name} ", style="bold bright_green"))
    table.add_row(Text("Grind Boys", style="italic green"))
    table.add_row("")
    table.add_row(Text("Soft for private community", style="blue"))
    table.add_row(Text("Thanks for your trust", style="blue"))
    table.add_row(Text("─" * 40, style="bright_green"))

    console.print("\n")
    console.print(table, justify="center")
    console.print("\n")
