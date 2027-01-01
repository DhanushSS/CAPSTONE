"""Render a self-contained offline view. Avoid executing fields as HTML."""

from pathlib import Path

from ..io import canonical


def render(metrics, controls, anchor, investigation):
    data = canonical(
        {"metrics": metrics, "controls": controls, "anchor": anchor, "report": investigation}
    )
    template = Path(__file__).with_name("dashboard.html.in").read_bytes()
    return template.replace(b"@@DATA@@", data.replace(b"<", b"\\u003c"))
