"""Release Check Tab."""

from nicegui import ui

from app.web.components.release_check_form import ReleaseCheckForm


def release_check_tab() -> None:
    """Render the release check tab."""
    with ui.row().classes("w-full gap-4 justify-center items-start"):
        # The form is rendered first (left side)
        form = ReleaseCheckForm()

        # The log container is rendered next (right side)
        with ui.card().classes("w-2/3 h-[calc(100vh-100px)]"):
            ui.label("Logs").classes("text-xl font-bold mb-4")
            log_area = ui.log().classes("w-full h-full font-mono text-sm max-h-full")

        # Wire up the form to the newly created log area
        form.log_area = log_area
