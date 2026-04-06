"""Tools Management Tab."""

from nicegui import ui

from app.web.components.psrv_control import PsrvControl
from app.web.components.tools_update import ToolsUpdate


def tools_management_tab() -> None:
    """Render the tools management UI tab."""
    with ui.row().classes("w-full gap-4 justify-center"):
        # PSRV Control
        PsrvControl()

        # Tools Update
        ToolsUpdate()
