import os
import unittest
from unittest.mock import patch
import httpx
from remote import build, authorized

class Remote(unittest.IsolatedAsyncioTestCase):
    def test_owner(self):
        self.assertTrue(authorized({"sub": "123"}, "123"))
        self.assertFalse(authorized({"sub": "124"}, "123"))
        self.assertFalse(authorized({}, "123"))

    @patch.dict(os.environ, PUBLIC_URL='https://example.org',
                OWNER_GITHUB_ID='123', GITHUB_CLIENT_ID='fake',
                GITHUB_CLIENT_SECRET='x'*40)
    async def test_http(self):
        server = build()
        tool = await server.get_tool("search_flights")
        self.assertEqual(set(tool.parameters["required"]), {"origin","destination","departure"})
        app = __import__("remote").http_app()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="https://example.org") as client:
            self.assertEqual((await client.post("/mcp")).status_code,401)
            res = await client.get("/.well-known/oauth-authorization-server")
            self.assertEqual(res.status_code,200)
            self.assertTrue(res.json()["authorization_endpoint"].startswith("https://example.org/"))

    @patch.dict(os.environ, GITHUB_CLIENT_SECRET="")
    async def test_locked(self):
        from remote import http_app
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=http_app()),
                                     base_url="https://example.org") as client:
            self.assertEqual((await client.post("/mcp")).status_code, 503)
            self.assertFalse((await client.get("/healthz")).json()["oauth_configured"])

    @patch.dict(os.environ, PUBLIC_URL="", RENDER_EXTERNAL_URL="",
                RAILWAY_PUBLIC_DOMAIN="flights.example.org", OWNER_GITHUB_ID="123",
                GITHUB_CLIENT_ID="fake", GITHUB_CLIENT_SECRET="x"*40)
    async def test_railway(self):
        from remote import http_app
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=http_app()),
                                     base_url="https://flights.example.org") as client:
            self.assertEqual((await client.get("/healthz")).status_code, 200)
            metadata = await client.get("/.well-known/oauth-authorization-server")
            self.assertEqual(metadata.json()["authorization_endpoint"],
                             "https://flights.example.org/authorize")
            self.assertEqual((await client.post("/mcp")).status_code, 401)
