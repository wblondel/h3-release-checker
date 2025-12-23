"""NiceGUI Web Application."""
import asyncio
from typing import Optional
from nicegui import app, ui

from app.logic.release_checker import ReleaseChecker, ProgressLogger
from app.logic.config import config
from app.logic.services.jira import get_jira_service
from app.logic.services.psrv import PsrvService
from app.logic.services.tools import ToolsService
from app.logic.utils.path_helper import get_java_exec_path, get_psrv_jar_path
from jira import JIRAError
import re

from urllib.parse import urlparse, parse_qs

class NiceGuiLogger:
    def __init__(self, log_element: ui.log):
        self.log_element = log_element

    def log(self, message: str, nl: bool = True) -> None:
        self.log_element.push(message)

def run_web():
    @ui.page('/')
    def main_page():
        ui.markdown('## Release Check Audit').classes('text-center')
        
        with ui.tabs().classes('w-full justify-center').bind_value(app.storage.user, 'active_tab') as tabs:
            ui.tab('Release Check')
            ui.tab('Get Latest Release')
            ui.tab('Tools Management')

        # Initial tab value from storage or default
        init_tab = app.storage.user.get('active_tab', 'Release Check')

        with ui.tab_panels(tabs, value=init_tab).classes('w-full'):
            
            # --- Release Check Tab ---
            with ui.tab_panel('Release Check'):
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

            # --- Get Latest Release Tab ---
            with ui.tab_panel('Get Latest Release'):
                with ui.column().classes('w-full items-center'):
                    with ui.card().classes('w-full max-w-lg'):
                        ui.label('Find Latest Release').classes('text-xl font-bold mb-4')
                        
                        l_project = ui.input('Project Key', value='ET').classes('w-full')
                        l_prefix = ui.input('Release Prefix', value='H3').classes('w-full')
                        l_result = ui.markdown().classes('mt-4 text-lg w-full break-words')
                        
                        async def fetch_latest():
                            l_result.content = "Fetching..."
                            try:
                                jira = get_jira_service(
                                    server_url=config.services.jira.base_url,
                                    username=config.services.jira.email,
                                    password=config.services.jira.api_key,
                                )
                                
                                loop = asyncio.get_running_loop()
                                # Run fetch in executor to avoid blocking
                                next_release = await loop.run_in_executor(
                                    None, 
                                    lambda: jira.get_next_release(project_key=l_project.value, starts_with=l_prefix.value)
                                )

                                if not next_release:
                                    l_result.content = "**No release found.**"
                                    return

                                status = "Released" if next_release.released else "Unreleased"
                                color = "green" if next_release.released else "red"
                                date = getattr(next_release, "releaseDate", "No release date")
                                
                                l_result.content = f"""
                                **Name:** {next_release.name}  
                                **Status:** <span style="color:{color}">{status}</span>  
                                **Date:** {date}
                                """
                            except Exception as e:
                                error_msg = str(e)
                                # Try to extract clean message from JIRA response
                                if hasattr(e, 'response') and e.response is not None:
                                    try:
                                        error_data = e.response.json()
                                        if 'errorMessages' in error_data and error_data['errorMessages']:
                                            error_msg = error_data['errorMessages'][0]
                                        elif 'errors' in error_data and error_data['errors']:
                                            # Sometimes errors are in a key-value dict
                                            error_msg = ", ".join([f"{k}: {v}" for k, v in error_data['errors'].items()])
                                    except Exception:
                                        pass
                                
                                # Fallback: If it's the raw text dump, truncate it at the headers
                                if "response headers =" in error_msg:
                                    error_msg = error_msg.split("response headers =")[0].strip()
                                
                                l_result.content = f"**Error:** {error_msg}"

                        ui.button('Get Latest', on_click=fetch_latest).classes('mt-2')

            # --- Tools Management Tab ---
            with ui.tab_panel('Tools Management'):
                with ui.row().classes('w-full gap-4 justify-center'):
                    
                    # PSRV Control
                    with ui.card().classes('w-1/2 p-4 max-w-md'):
                        ui.label('PSRV Control').classes('text-xl font-bold mb-4')
                        psrv_log = ui.log().classes('w-full h-40 font-mono text-xs bg-gray-100 p-2 mb-2')
                        
                        async def start_psrv_action():
                            btn_start.disable()
                            btn_stop.disable()
                            psrv_log.push("Starting PSRV...")
                            try:
                                psrv_config = config.services.psrv
                                psrv = PsrvService(
                                    java_path=get_java_exec_path(),
                                    psrv_path=get_psrv_jar_path(),
                                    horizon_home_path=config.filesystem.path / "data" / "psrv",
                                    server_url=psrv_config.server_url,
                                    http_port=psrv_config.http_port,
                                    agent_port=psrv_config.agent_port,
                                    websocket_port=psrv_config.websocket_port,
                                    env=psrv_config.env,
                                    ssh_private_key=psrv_config.ssh_private_key,
                                    setup=psrv_config.setup,
                                    artifactory_host=psrv_config.artifactory_host,
                                    remote_repository=psrv_config.packaging_repository,
                                    open_browser=psrv_config.open_browser,
                                )
                                psrv.start()
                                psrv_log.push(f"PSRV started (PID: {psrv.pid}). Waiting for health...")
                                
                                # Poll for health
                                loop = asyncio.get_running_loop()
                                while True:
                                    is_healthy = await loop.run_in_executor(None, psrv.is_healthy)
                                    if is_healthy:
                                        psrv_log.push("PSRV is Healthy!")
                                        ui.notify("PSRV is Healthy!", type="positive")
                                        break
                                    await asyncio.sleep(2)
                                    psrv_log.push(".")
                                    
                            except Exception as e:
                                psrv_log.push(f"Error: {e}")
                            finally:
                                btn_start.enable()
                                btn_stop.enable()

                        async def stop_psrv_action():
                            btn_start.disable()
                            btn_stop.disable()
                            psrv_log.push("Stopping PSRV...")
                            try:
                                PsrvService.stop()
                                psrv_log.push("PSRV Stopped.")
                                ui.notify("PSRV Stopped.")
                            except Exception as e:
                                psrv_log.push(f"Error: {e}")
                            finally:
                                btn_start.enable()
                                btn_stop.enable()

                        with ui.row().classes('justify-center'):
                            btn_start = ui.button('Start PSRV', on_click=start_psrv_action).classes('bg-green-500')
                            btn_stop = ui.button('Stop PSRV', on_click=stop_psrv_action).classes('bg-red-500')

                    # Tools Update
                    with ui.card().classes('w-1/2 p-4 max-w-md'):
                        ui.label('Update Tools').classes('text-xl font-bold mb-4')
                        update_log = ui.log().classes('w-full h-40 font-mono text-xs bg-gray-100 p-2 mb-2')
                        
                        with ui.row().classes('w-full items-center mb-2') as progress_container:
                            param_progress = ui.linear_progress(value=0, show_value=False).classes('flex-grow mr-2')
                        
                        progress_container.visible = True
                        
                        async def update_java_action():
                            btn_java.disable()
                            progress_container.visible = True
                            param_progress.value = 0
                            # progress_label.text = '0%' # Removed by user previously
                            update_log.push("Updating Java...")
                            
                            loop = asyncio.get_running_loop()
                            
                            # Use a mutable list to store the last progress value in the closure
                            last_progress = [-1.0]

                            def progress_callback(p: float):
                                if p - last_progress[0] >= 0.01 or p >= 1.0:
                                    last_progress[0] = p
                                    def update():
                                        param_progress.set_value(p)
                                    loop.call_soon_threadsafe(update)

                            try:
                                path = await loop.run_in_executor(
                                    None, 
                                    lambda: ToolsService.update_java(progress_callback=progress_callback)
                                )
                                update_log.push(f"Java updated: {path}")
                                ui.notify("Java updated", type="positive")
                            except Exception as e:
                                update_log.push(f"Error: {e}")
                            finally:
                                btn_java.enable()
                                progress_container.visible = True

                        async def update_psrv_action():
                            btn_psrv.disable()
                            progress_container.visible = True
                            param_progress.value = 0
                            update_log.push("Updating PSRV Jar...")
                            
                            loop = asyncio.get_running_loop()
                            
                            last_progress = [-1.0]

                            def progress_callback(p: float):
                                if p - last_progress[0] >= 0.01 or p >= 1.0:
                                    last_progress[0] = p
                                    def update():
                                        param_progress.set_value(p)
                                    loop.call_soon_threadsafe(update)
                            
                            try:
                                path = await loop.run_in_executor(
                                    None, 
                                    lambda: ToolsService.update_psrv(progress_callback=progress_callback)
                                )
                                update_log.push(f"PSRV updated: {path}")
                                ui.notify("PSRV updated", type="positive")
                            except Exception as e:
                                update_log.push(f"Error: {e}")
                            finally:
                                btn_psrv.enable()
                                progress_container.visible = True

                        with ui.row().classes('justify-center'):
                            btn_java = ui.button('Update Java', on_click=update_java_action)
                            btn_psrv = ui.button('Update PSRV', on_click=update_psrv_action)

    ui.run(title='Release Check', port=8080, reload=False, storage_secret='secret-key')

if __name__ in {"__main__", "__mp_main__"}:
    run_web()
