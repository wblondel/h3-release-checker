"""PSRV Control Component."""

import asyncio
from typing import Any

from nicegui import ui

from app.logic.services.psrv import PsrvService


class PsrvControl(ui.card):
    """Component to control PSRV instance."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize the PSRV control component."""
        super().__init__(*args, **kwargs)
        self.classes("flex-1 p-4 max-w-md")

        with self:
            ui.label("PSRV Control").classes("text-xl font-bold mb-4")
            self.psrv_log = ui.log().classes("w-full h-40 font-mono text-xs bg-gray-100 p-2 mb-2")

            ui.row().classes("w-full items-center mb-3")

            with ui.row().classes("justify-center"):
                self.btn_start = ui.button("Start PSRV", on_click=self.start_psrv_action).classes("bg-green-500")
                self.btn_stop = ui.button("Stop PSRV", on_click=self.stop_psrv_action).classes("bg-red-500")

    async def start_psrv_action(self) -> None:
        """Start PSRV process asynchronously."""
        self.btn_start.disable()
        self.btn_stop.disable()
        self.psrv_log.push("Starting PSRV...")
        try:
            psrv = PsrvService.from_config()
            psrv.start()
            self.psrv_log.push(f"PSRV started (PID: {psrv.pid}). Waiting for health...")

            # Poll for health
            loop = asyncio.get_running_loop()
            is_healthy = await loop.run_in_executor(
                None,
                lambda: psrv.wait_for_health(logger=self.psrv_log.push),
            )

            if is_healthy:
                self.psrv_log.push("PSRV is Healthy!")
                ui.notify("PSRV is Healthy!", type="positive")
            else:
                self.psrv_log.push("PSRV failed to start (timeout).")
                ui.notify("PSRV failed to start.", type="negative")

        except Exception as e:  # noqa: BLE001
            self.psrv_log.push(f"Error: {e}")
        finally:
            self.btn_start.enable()
            self.btn_stop.enable()

    def stop_psrv_action(self) -> None:
        """Stop PSRV process synchronously."""
        self.btn_start.disable()
        self.btn_stop.disable()
        self.psrv_log.push("Stopping PSRV...")
        try:
            PsrvService.stop()
            self.psrv_log.push("PSRV Stopped.")
            ui.notify("PSRV Stopped.")
        except Exception as e:  # noqa: BLE001
            self.psrv_log.push(f"Error: {e}")
        finally:
            self.btn_start.enable()
            self.btn_stop.enable()
