"""Get Latest Release Tab."""
import asyncio
from nicegui import ui
from app.logic.config import config
from app.logic.services.jira import get_jira_service

def get_latest_release_tab():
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
