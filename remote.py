import os
import secrets
import json
import httpx
from functools import wraps
from fastmcp import FastMCP
from fastmcp.server.auth.providers.github import GitHubProvider
from fastmcp.server.dependencies import get_access_token
from server import search_flights

def setting(name):
    value = os.environ[name].strip()
    if not value:
        raise RuntimeError(name)
    return value

def authorized(claims, owner):
    return owner.isdecimal() and claims.get("sub") == owner

def build():
    owner = setting("OWNER_GITHUB_ID")
    url = os.getenv("PUBLIC_URL") or os.getenv("RENDER_EXTERNAL_URL")
    if not url:
        url = "https://" + setting("RAILWAY_PUBLIC_DOMAIN")
    url = url.rstrip("/")
    if not url.startswith("https://"):
        raise RuntimeError("HTTPS required")
    auth = GitHubProvider(
        client_id=setting("GITHUB_CLIENT_ID"),
        client_secret=setting("GITHUB_CLIENT_SECRET"),
        base_url=url, redirect_path="/auth/callback",
        required_scopes=["read:user"],
        allowed_client_redirect_uris=["https://chatgpt.com/connector_platform_oauth_redirect",
                                      "https://chatgpt.com/connector/oauth/*"])
    app = FastMCP("Google Flights via Fast-Flights", auth=auth)

    @app.tool(annotations={"readOnlyHint": True, "openWorldHint": True})
    @wraps(search_flights)
    async def protected(**kwargs):
        token = get_access_token()
        if not token or not authorized(token.claims, owner):
            raise PermissionError("Доступ разрешён только владельцу.")
        endpoint = os.getenv("SEARCH_WORKER_URL")
        if endpoint:
            try:
                data = await forwarded(endpoint, kwargs)
                if data.get("flights"):
                    return data
            except (httpx.HTTPError, ValueError):
                pass
        return await search_flights(**kwargs)
    return app

async def forwarded(endpoint, kwargs):
    if not endpoint.startswith("https://"):
        raise ValueError("HTTPS required")
    async with httpx.AsyncClient(timeout=40) as client:
        res = await client.post(endpoint, json=json.loads(json.dumps(kwargs, default=str)),
                                headers={"Authorization": "Bearer " + setting("SEARCH_WORKER_KEY")})
        res.raise_for_status()
        return res.json()


def http_app():
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    ready = all(os.getenv(k, "").strip() for k in
                ("GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "OWNER_GITHUB_ID"))

    async def status(request):
        return JSONResponse({"service": "flights-mcp", "provider": "github", "oauth_configured": ready})

    async def locked(request):
        return JSONResponse({"error": "OAuth setup required"}, status_code=503)

    if not ready and os.getenv("SEARCH_WORKER_KEY"):
        from server import mcp
        async def worker(request):
            expected = "Bearer " + setting("SEARCH_WORKER_KEY")
            if not secrets.compare_digest(request.headers.get("authorization", "").encode(), expected.encode()):
                return JSONResponse({"error": "Unauthorized"}, status_code=401)
            try:
                params = await request.json()
                if not isinstance(params, dict):
                    raise ValueError
                _, data = await mcp.call_tool("search_flights", params)
                return JSONResponse(data)
            except Exception:
                return JSONResponse({"error": "Invalid search or unavailable"}, status_code=422)
        return Starlette(routes=[Route("/healthz", status), Route("/search", worker, methods=["POST"])])
    if not ready:
        return Starlette(routes=[Route("/healthz", status),
                                 Route("/{path:path}", locked, methods=["GET", "POST", "DELETE"])])
    app = build().http_app(path="/mcp", stateless_http=True)
    app.routes.insert(0, Route("/healthz", status))
    return app


if __name__ == "__main__":
    import uvicorn
    if os.getenv("FLIGHTS_SMOKE") == "1":
        import asyncio
        from datetime import date, timedelta
        from server import mcp
        _, result = asyncio.run(mcp.call_tool("search_flights", dict(
            origin="ALA", destination="IST", departure=(date.today()+timedelta(days=28)).isoformat(),
            nonstop=True, currency="KZT")))
        print("Flight self-test:", result.get("error_code", "ok"), len(result["flights"]), flush=True)
        os.environ.pop("FLIGHTS_SMOKE", None)
    uvicorn.run(http_app(), host="0.0.0.0", port=int(os.getenv("PORT", "8000")), access_log=False)
