import os
import unittest
from unittest.mock import patch
import httpx
from remote import build, authorized

class Remote(unittest.IsolatedAsyncioTestCase):
    def test_owner(self):
        for email, verified, allowed in [('a@example.org', True, True),
                                         ('b@example.org', True, False),
                                         ('a@example.org', False, False)]:
            self.assertEqual(authorized(dict(google_user_data=dict(email=email,
                verified_email=verified)), 'a@example.org'), allowed)

    @patch.dict(os.environ, PUBLIC_URL='https://example.org',
                OWNER_EMAIL='a@example.org', GOOGLE_CLIENT_ID='fake',
                GOOGLE_CLIENT_SECRET='x'*40)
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

    @patch.dict(os.environ, GOOGLE_CLIENT_SECRET="")
    async def test_locked(self):
        from remote import http_app
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=http_app()),
                                     base_url="https://example.org") as client:
            self.assertEqual((await client.post("/mcp")).status_code, 503)
            self.assertFalse((await client.get("/healthz")).json()["oauth_configured"])
