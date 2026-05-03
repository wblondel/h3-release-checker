"""Release Check Form Component."""

import traceback
from typing import Any
from urllib.parse import parse_qs, urlparse

from nicegui import ui

from app.logic.release_checker import ReleaseChecker, ReleaseCheckerConfig


class NiceGuiLogger:
    """A logger that pushes messages to a nicegui log element."""

    def __init__(self, log_element: ui.log) -> None:
        """Initialize the logger.

        Args:
            log_element: The UI element to log to.
        """
        self.log_element = log_element

    def log(self, message: str, *, nl: bool = True) -> None:  # noqa: ARG002
        """Log a message."""
        self.log_element.push(message)


class ReleaseCheckForm(ui.card):
    """Release check form component."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Initialize form."""
        super().__init__(*args, **kwargs)
        self.log_area = None
        self.classes("w-2/3")

        with self:
            ui.label("Configuration").classes("text-xl font-bold mb-4")

            self.project_key = ui.input("Project Key", value="ET").classes("w-full")
            self.release_prefix = ui.input("Release Prefix", value="H3").classes("w-full")
            self.release = ui.input("Release (Optional)").classes("w-full")

            self.reply_to_message_id = ui.input("Reply To Message ID", on_change=self.on_reply_id_change).classes(
                "w-full"
            )

            ui.separator().classes("my-4")

            # Hidden toggles (internal logic defaults)
            self.stop_psrv = True
            self.start_psrv = True

            self.update_tools = ui.switch("Update tools", value=True)
            self.hard_reset_repo = ui.switch("Hard reset repo", value=True)
            self.resync_tickets = ui.switch("Resync tickets", value=True)
            self.push_commit = ui.switch("Push commit", value=True)

            ui.separator().classes("my-4")

            with ui.row().classes("items-center"):
                self.btn = ui.button("Run Check", on_click=self.run_check)
                self.spinner = ui.spinner()
                self.spinner.visible = False

    def on_reply_id_change(self, e: Any) -> None:
        """Handle reply ID change from Teams URL."""
        val = e.value
        if not val:
            return

        try:
            parsed = urlparse(val)
            if parsed.hostname == "teams.microsoft.com":
                params = parse_qs(parsed.query)
                parent_msg_id = params.get("parentMessageId")
                if parent_msg_id:
                    self.reply_to_message_id.value = str(parent_msg_id[0])
                    self.reply_to_message_id.update()
        except Exception:  # noqa: S110, BLE001
            pass

    async def run_check(self) -> None:
        """Execute the release check asynchronously."""
        if not self.log_area:
            ui.notify("No log area configured.", type="warning")
            return

        try:
            self.log_area.clear()
            ui_logger = NiceGuiLogger(self.log_area)

            checker = ReleaseChecker(
                checker_config=ReleaseCheckerConfig(
                    project_key=self.project_key.value,
                    release_prefix=self.release_prefix.value,
                    release=self.release.value,
                    stop_psrv=self.stop_psrv,
                    start_psrv=self.start_psrv,
                    hard_reset_repo=self.hard_reset_repo.value,
                    update_tools=self.update_tools.value,
                    resync_tickets=self.resync_tickets.value,
                    push_commit=self.push_commit.value,
                    reply_to_message_id=self.reply_to_message_id.value or "",
                    logger=ui_logger,
                )
            )

            ui.notify("Starting release check...")
            self.spinner.visible = True
            self.btn.disable()

            await checker.check_async()
            ui.notify("Release check completed successfully!", type="positive")
        except Exception as e:  # noqa: BLE001
            tb_str = traceback.format_exc()
            ui.notify(f"Error: {e}", type="negative")
            if self.log_area:
                self.log_area.push(f"[ERROR] {e}\n{tb_str}")
        finally:
            self.spinner.visible = False
            self.btn.enable()
