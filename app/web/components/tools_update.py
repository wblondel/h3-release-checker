"""Tools Update Component."""

import asyncio
from typing import Any

from nicegui import ui

from app.logic.services.java import JavaService
from app.logic.services.psrv import PsrvService


class ToolsUpdate(ui.card):
    """Component to manage tool updates (Java, PSRV)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize tools component."""
        super().__init__(*args, **kwargs)
        self.classes("flex-1 p-4 max-w-md")

        with self:
            ui.label("Update Tools").classes("text-xl font-bold mb-4")
            self.update_log = ui.log().classes("w-full h-40 font-mono text-xs bg-gray-100 p-2 mb-2")

            with ui.row().classes("w-full items-center mb-2") as self.progress_container:
                self.param_progress = ui.linear_progress(value=0, show_value=False).classes("flex-grow mr-2")

            self.progress_container.visible = True

            with ui.row().classes("justify-center"):
                self.btn_java = ui.button("Update Java", on_click=self.update_java_action)
                self.btn_psrv = ui.button("Update PSRV", on_click=self.update_psrv_action)

    async def update_java_action(self) -> None:
        """Run Java update asynchronously."""
        self.btn_java.disable()
        self.progress_container.visible = True
        self.param_progress.value = 0
        self.update_log.push("Updating Java...")

        loop = asyncio.get_running_loop()
        last_progress = [-1.0]

        def progress_callback(p: float) -> None:
            if p - last_progress[0] >= 0.01 or p >= 1.0:  # noqa: PLR2004
                last_progress[0] = p

                def update() -> None:
                    self.param_progress.set_value(p)

                loop.call_soon_threadsafe(update)

        try:
            path = await loop.run_in_executor(
                None,
                lambda: JavaService.update_java(progress_callback=progress_callback),
            )
            self.update_log.push(f"Java updated: {path}")
            ui.notify("Java updated", type="positive")
        except Exception as e:  # noqa: BLE001
            self.update_log.push(f"Error: {e}")
        finally:
            self.btn_java.enable()
            self.progress_container.visible = True

    async def update_psrv_action(self) -> None:
        """Run PSRV update asynchronously."""
        self.btn_psrv.disable()
        self.progress_container.visible = True
        self.param_progress.value = 0
        self.update_log.push("Updating PSRV Jar...")

        loop = asyncio.get_running_loop()
        last_progress = [-1.0]

        def progress_callback(p: float) -> None:
            if p - last_progress[0] >= 0.01 or p >= 1.0:  # noqa: PLR2004
                last_progress[0] = p

                def update() -> None:
                    self.param_progress.set_value(p)

                loop.call_soon_threadsafe(update)

        try:
            path = await loop.run_in_executor(
                None,
                lambda: PsrvService.update_psrv(progress_callback=progress_callback),
            )
            self.update_log.push(f"PSRV updated: {path}")
            ui.notify("PSRV updated", type="positive")
        except Exception as e:  # noqa: BLE001
            self.update_log.push(f"Error: {e}")
        finally:
            self.btn_psrv.enable()
            self.progress_container.visible = True
