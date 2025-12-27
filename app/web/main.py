"""NiceGUI Web Application."""
from nicegui import app, ui

from app.web.tabs.release_check import release_check_tab
from app.web.tabs.latest_release import get_latest_release_tab
from app.web.tabs.tools_management import tools_management_tab

def run_web():
    @ui.page('/')
    def main_page():
        ui.markdown('## Release Check Audit').classes('text-center')
        
        if 'active_tab' not in app.storage.user:
            app.storage.user['active_tab'] = 'Release Check'
        
        with ui.tabs().classes('w-full justify-center').bind_value(app.storage.user, 'active_tab') as tabs:
            ui.tab('Release Check')
            ui.tab('Get Latest Release')
            ui.tab('Tools Management')

        # Initial tab value from storage or default
        init_tab = app.storage.user.get('active_tab', 'Release Check')

        with ui.tab_panels(tabs, value=init_tab).classes('w-full'):
            
            with ui.tab_panel('Release Check'):
                release_check_tab()

            with ui.tab_panel('Get Latest Release'):
                get_latest_release_tab()

            with ui.tab_panel('Tools Management'):
                tools_management_tab()

    ui.run(title='Release Check', port=8080, reload=False, storage_secret='secret-key')

if __name__ in {"__main__", "__mp_main__"}:
    run_web()
