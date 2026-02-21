import asyncio
from multiprocessing import Process, Queue

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from main.schema import ExecuteRequest
from main.worker import run_unprivileged

app = FastAPI()


@app.post("/execute")
async def execute(request: ExecuteRequest) -> JSONResponse:
    """
    Entrypoint for the API
    """

    result = await asyncio.to_thread(run_blocking, request)
    return JSONResponse(result)


def run_blocking(request: ExecuteRequest) -> dict[str, str]:
    """
    Make the request user-level blocking to ensure a single request holds the
    requestor up to completion.
    """

    q = Queue()
    process = Process(target=run_unprivileged, args=(request, q))

    process.start()
    process.join(timeout=660)  # +1m Edge case failsafe

    if process.is_alive():
        process.terminate()
        process.join()

    return q.get()
