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

if __name__ == "__main__":
    build().run(transport="http", host="0.0.0.0", port=int(os.getenv("PORT", "8000")),
                path="/mcp", stateless_http=True)
