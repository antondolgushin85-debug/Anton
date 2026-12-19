import os
import sys
import unittest
from unittest.mock import patch
import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from server import mcp

args = dict(origin="sfo", destination="LAX", departure="2030-05-01")


class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        config = StdioServerParameters(command=sys.executable, args=["server.py"])
        async with stdio_client(config) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tool = (await session.list_tools()).tools[0]
            self.assertEqual(tool.name, "search_flights")
            self.assertEqual(set(tool.inputSchema["required"]), set(args))
            result = await session.call_tool(tool.name, dict(args, destination="SFO"))
            self.assertTrue(result.isError)
    @patch("server.parse")
    @patch("httpx.AsyncClient.get")
    async def test_search(self, get, parse):
        from types import SimpleNamespace
        from fast_flights.model import Airport
        leg = Airport("Airport", "SFO")
        get.return_value = httpx.Response(200, request=httpx.Request("GET","https://example.org"))
        parse.return_value = [SimpleNamespace(flights=[leg]*n,price=99,airlines=["A"]) for n in (2,1)]
        _, data = await mcp.call_tool("search_flights", dict(args, nonstop=True, return_date="2030-05-10"))
        self.assertTrue(data["round_trip"])
        self.assertEqual([f["stops"] for f in data["flights"]], [0])
        self.assertEqual(data["flights"][0]["price"],99)

    @patch("httpx.AsyncClient.get", side_effect=httpx.ConnectError("offline"))
    async def test_fallback(self, get):
        _, data = await mcp.call_tool("search_flights", args)
        self.assertIn("warning", data)
        self.assertIn("google.com/travel/flights",data["search_url"])

    async def test_validation(self):
        for extra in [dict(origin="12"), dict(adults=0), dict(return_date="2030-04-01")]:
            with self.assertRaises(Exception):
                await mcp.call_tool("search_flights", dict(args, **extra))

    @patch("httpx.AsyncClient.get")
    async def test_retry(self, get):
        page = httpx.Response(200, request=httpx.Request("GET","https://www.google.com"))
        get.side_effect = [httpx.ReadTimeout("timeout"), page]
        with patch("server.parse", return_value=[]):
            _, data = await mcp.call_tool("search_flights", args)
        self.assertEqual(get.await_count, 2)
        self.assertNotIn("error_code", data)

    @patch("httpx.AsyncClient.get")
    async def test_limit(self, get):
        get.return_value = httpx.Response(429, request=httpx.Request("GET","https://www.google.com"))
        _, data = await mcp.call_tool("search_flights", args)
        self.assertEqual(data["error_code"], "google_access_limited")
        get.assert_awaited_once()

    @patch("cards.rendered", return_value=([], "no_cards"))
    @patch("fallback.search_alternate", return_value=[{"price": 100}])
    @patch("server.load_options")
    async def test_recover(self, load, alternate, rendered):
        from server import SearchFailure
        load.side_effect = SearchFailure("parse_IndexError")
        _, data = await mcp.call_tool("search_flights", args)
        self.assertEqual(data["flights"], [{"price": 100}])
        self.assertNotIn("warning", data)

    def test_cards(self):
        from cards import cards
        direct = "From 100 euros. Nonstop flight with A. Leaves B. Total duration 2 hr. Select flight"
        other = direct.replace("Nonstop", "1 stop")
        self.assertEqual(len(cards([direct, direct, other], True, 3)), 1)
        self.assertEqual(len(cards([other, direct], False, 2)), 2)
        self.assertEqual(cards(["From somewhere"], False, 1), [])
