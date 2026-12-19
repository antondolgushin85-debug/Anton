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

    @patch.dict(os.environ, SEARCH_WORKER_KEY="fake")
    @patch("httpx.AsyncClient.post")
    async def test_forwarding(self, post):
        from remote import forwarded
        from datetime import date
        post.return_value = httpx.Response(200, request=httpx.Request("POST","https://example.org"),
                                          json={"flights":[{"price":99}]})
        data = await forwarded("https://example.org/search",{"departure":date(2030,1,15)})
        self.assertEqual(data["flights"][0]["price"],99)
        self.assertEqual(post.call_args.kwargs["json"], {"departure":"2030-01-15"})
        with self.assertRaises(ValueError):
            await forwarded("http://example.org",{})

    @patch.dict(os.environ, PUBLIC_URL='https://example.org', OWNER_GITHUB_ID='123',
                GITHUB_CLIENT_ID='fake', GITHUB_CLIENT_SECRET='x'*40,
                SEARCH_WORKER_URL='https://example.org/search')
    @patch("remote.get_access_token")
    @patch("remote.forwarded",return_value={"flights":[{"price":100}]})
    async def test_mcp_gateway(self, forward, token):
        from fastmcp import Client
        token.return_value.claims = {"sub":"123"}
        async with Client(build()) as client:
            args = dict(origin="ALA",destination="IST",departure="2030-01-15")
            result = await client.call_tool("search_flights",args)
            self.assertEqual(result.data["flights"][0]["price"],100)
            token.return_value.claims = {"sub":"432"}
            denied = await client.call_tool("search_flights",args,raise_on_error=False)
            self.assertTrue(denied.is_error)
            forward.assert_awaited_once()
