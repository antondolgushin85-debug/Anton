"""Optional authenticated helper. Accept only flight search fields, never executable input."""
import asyncio
import os
import httpx
from server import mcp


async def run():
    url = os.environ["JOBS_URL"]
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    allowed = set((await mcp.list_tools())[0].inputSchema["properties"])
    auth = {"Authorization": "Bearer " + os.environ["FLIGHT_RUNNER_KEY"]}
    async with httpx.AsyncClient(headers=auth, timeout=38) as client:
        while True:
            try:
                response = await client.get(url)
                if response.status_code in (401, 403):
                    return
                response.raise_for_status()
                job = response.json()
                if not job:
                    continue
                args = job["args"]
                if not isinstance(args, dict) or not set(args) <= allowed:
                    continue
                _, result = await asyncio.wait_for(mcp.call_tool("search_flights", args), 28)
                await client.post(url, json={"id": job["id"], "result": result})
            except Exception as error:
                print("Search helper:", type(error).__name__, flush=True)
                await asyncio.sleep(8)


if __name__ == "__main__":
    asyncio.run(run())
