import os
import signal
import threading

from fastapi import APIRouter

server_router = APIRouter(
    prefix="/server",
    tags=["server"],
    responses={404: {"description": "Not found"}},
)


def restart_server():
    # Give time for the response to be sent
    threading.Timer(1.0, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()


@server_router.post("/restart")
async def restart():
    """Endpoint to restart the Uvicorn server."""
    # Trigger restart in a separate thread
    threading.Thread(target=restart_server).start()
    return {"message": "Server is restarting..."}


@server_router.get("/health")
async def health():
    """Endpoint to check whether the server is up and running."""
    return {"message": "Server is up and running"}
