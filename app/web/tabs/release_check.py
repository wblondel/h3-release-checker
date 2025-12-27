"""Release Check Tab."""
import asyncio
from urllib.parse import urlparse, parse_qs
from nicegui import ui
from app.logic.release_checker import ReleaseChecker

class NiceGuiLogger:
    def __init__(self, log_element: ui.log):
        self.log_element = log_element

    def log(self, message: str, nl: bool = True) -> None:
        self.log_element.push(message)

def release_check_tab():
    with ui.row().classes('w-full gap-4 justify-center'):
        with ui.card().classes('w-1/3'):
            ui.label('Configuration').classes('text-xl font-bold mb-4')
            
            project_key = ui.input('Project Key', value='ET').classes('w-full')
            release_prefix = ui.input('Release Prefix', value='H3').classes('w-full')
            release = ui.input('Release (Optional)').classes('w-full')
            
            def on_reply_id_change(e):
                val = e.value
                if not val:
                    return
                
                try:
                    parsed = urlparse(val)

                    if parsed.hostname == 'teams.microsoft.com':
                        params = parse_qs(parsed.query)
                        parent_msg_id = params.get('parentMessageId')
                        if parent_msg_id:
                            reply_to_message_id.value = str(parent_msg_id[0])
                            reply_to_message_id.update()
                except Exception:
                    pass

            reply_to_message_id = ui.input('Reply To Message ID', on_change=on_reply_id_change).classes('w-full')
            
            ui.separator().classes('my-4')
            
            # Hidden toggles (internal logic defaults)
            stop_psrv = True # Default behavior
            start_psrv = True # Default behavior
            
            # Visible toggles ordered as requested
            # 1. Update tools
            # 2. Hard reset PSRV repo
            # 3. Resync tickets
            # 4. Push commit (Enabled by default)
            
            update_tools = ui.switch('Update tools', value=True)
            hard_reset_repo = ui.switch('Hard reset repo', value=True)
            resync_tickets = ui.switch('Resync tickets', value=True)
            push_commit = ui.switch('Push commit', value=True)
            
            async def run_check():
                log_area.clear()
                logger = NiceGuiLogger(log_area)
                
                checker = ReleaseChecker(
                    project_key=project_key.value,
                    release_prefix=release_prefix.value,
                    release=release.value or None,
                    stop_psrv=stop_psrv,
                    start_psrv=start_psrv,
                    hard_reset_repo=hard_reset_repo.value,
                    update_tools=update_tools.value,
                    resync_tickets=resync_tickets.value,
                    push_commit=push_commit.value,
                    reply_to_message_id=reply_to_message_id.value or "",
                    logger=logger,
                )
                
                ui.notify('Starting release check...')
                spinner.visible = True
                btn.disable()
                
                try:
                    loop = asyncio.get_running_loop()
                    await loop.run_in_executor(None, checker.check)
                    ui.notify('Release check completed successfully!', type='positive')
                except Exception as e:
                    ui.notify(f'Error: {e}', type='negative')
                    log_area.push(f"[ERROR] {e}")
                finally:
                    spinner.visible = False
                    btn.enable()

            ui.separator().classes('my-4')
            
            with ui.row().classes('items-center'):
                btn = ui.button('Run Check', on_click=run_check)
                spinner = ui.spinner()
                spinner.visible = False

        with ui.card().classes('w-2/3 h-screen'):
            ui.label('Logs').classes('text-xl font-bold mb-4')
            log_area = ui.log().classes('w-full h-full font-mono text-sm')
