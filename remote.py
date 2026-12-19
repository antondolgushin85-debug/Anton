import os
from functools import wraps
from fastmcp import FastMCP
from fastmcp.server.auth.providers.google import GoogleProvider
from fastmcp.server.dependencies import get_access_token
from server import search_flights

def setting(name):
    value = os.environ[name].strip()
    if not value:
        raise RuntimeError(name)
    return value

def authorized(claims, owner):
    user = claims.get("google_user_data") or {}
    return (user.get("verified_email") is True and
            str(user.get("email") or "").casefold() == owner.casefold())

def build():
    owner = setting("OWNER_EMAIL")
    url = (os.getenv("PUBLIC_URL") or setting("RENDER_EXTERNAL_URL")).rstrip("/")
    if not url.startswith("https://"):
        raise RuntimeError("HTTPS required")
    auth = GoogleProvider(
        client_id=setting("GOOGLE_CLIENT_ID"),
        client_secret=setting("GOOGLE_CLIENT_SECRET"),
        base_url=url, redirect_path="/auth/callback",
        required_scopes=["openid", "https://www.googleapis.com/auth/userinfo.email"],
        allowed_client_redirect_uris=["https://chatgpt.com/connector_platform_oauth_redirect",
                                      "https://chatgpt.com/connector/oauth/*"])
    app = FastMCP("Google Flights via Fast-Flights", auth=auth)

    @app.tool(annotations={"readOnlyHint": True, "openWorldHint": True})
    @wraps(search_flights)
    async def protected(**kwargs):
        token = get_access_token()
        if not token or not authorized(token.claims, owner):
            raise PermissionError("Доступ разрешён только владельцу.")
        return await search_flights(**kwargs)
    return app

def http_app():
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    ready = all(os.getenv(k, "").strip() for k in
                ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "OWNER_EMAIL"))

    async def status(request):
        return JSONResponse({"service": "flights-mcp", "oauth_configured": ready})

    async def locked(request):
        return JSONResponse({"error": "OAuth setup required"}, status_code=503)

    if not ready:
        return Starlette(routes=[Route("/healthz", status),
                                 Route("/{path:path}", locked, methods=["GET", "POST", "DELETE"])])
    app = build().http_app(path="/mcp", stateless_http=True)
    app.routes.insert(0, Route("/healthz", status))
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(http_app(), host="0.0.0.0", port=int(os.getenv("PORT", "8000")), access_log=False)
