"""The tutorial page's code must keep running.

``quarto render`` executes the ``{python}`` cells of ``post/tutorial.qmd``
when the site builds; this test runs those same cells on every ``pytest`` run,
without needing Quarto, so a broken tutorial fails CI on the pull request.
"""

from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "post" / "tutorial.qmd"


def _python_cells(text: str) -> list[str]:
    """Extract the ``{python}`` cells of a ``.qmd`` page, in order."""
    cells, current = [], None
    for line in text.splitlines():
        if line.startswith("```{python"):
            current = []
        elif line.startswith("```") and current is not None:
            cells.append("\n".join(current))
            current = None
        elif current is not None:
            current.append(line)
    return cells


def test_tutorial_page_code_runs():
    cells = _python_cells(PAGE.read_text())
    assert cells, "no executable Python cells found in post/tutorial.qmd"
    namespace: dict = {}
    for cell in cells:
        exec(compile(cell, str(PAGE), "exec"), namespace)
