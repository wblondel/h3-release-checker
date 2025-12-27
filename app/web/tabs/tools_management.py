"""Tools Management Tab."""
import asyncio

from nicegui import ui

from app.logic.config import config
from app.logic.services.java import JavaService
from app.logic.services.psrv import PsrvService

def tools_management_tab():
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
                    psrv = PsrvService.from_config()
                    psrv.start()
                    psrv_log.push(f"PSRV started (PID: {psrv.pid}). Waiting for health...")
                    
                    # Poll for health
                    loop = asyncio.get_running_loop()
                    is_healthy = await loop.run_in_executor(
                        None, 
                        lambda: psrv.wait_for_health(logger=lambda msg: psrv_log.push(msg))
                    )
                    
                    if is_healthy:
                        psrv_log.push("PSRV is Healthy!")
                        ui.notify("PSRV is Healthy!", type="positive")
                    else:
                         psrv_log.push("PSRV failed to start (timeout).")
                         ui.notify("PSRV failed to start.", type="negative")
                        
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
                update_log.push("Updating Java...")
                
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
                        lambda: JavaService.update_java(progress_callback=progress_callback)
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
                        lambda: PsrvService.update_psrv(progress_callback=progress_callback)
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
