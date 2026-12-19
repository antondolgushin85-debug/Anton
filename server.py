import asyncio
from fallback import extract
import logging
from dataclasses import asdict
from fast_flights import FlightQuery, Passengers, create_query
from fast_flights.parser import parse
from datetime import date
from typing import Literal

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import Field
from mcp.types import ToolAnnotations

mcp = FastMCP("Google Flights via Fast-Flights")
logging.getLogger("httpx").setLevel(logging.WARNING)


class SearchFailure(Exception):
    pass


async def load_options(client, query):
    for attempt in range(2):
        try:
            response = await client.get(
                "https://www.google.com/travel/flights" + ("/search" if attempt else ""),
                params=query.params(),
                headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"},
            )
            if response.status_code in (403, 429) or "/sorry/" in response.url.path:
                raise SearchFailure("google_access_limited")
            if response.url.host == "consent.google.com":
                raise SearchFailure("google_consent")
            response.raise_for_status()
            try:
                return parse(response.text)
            except Exception as exc:
                recovered = extract(response.text)
                if recovered:
                    return recovered
                import traceback
                logging.warning("Flight parser line=%s bytes=%s", traceback.extract_tb(exc.__traceback__)[-1].lineno, len(response.content))
                reason = "parse_" + type(exc).__name__
                if "AF_initDataCallback" not in response.text:
                    reason = "missing_flight_data"
        except httpx.HTTPStatusError as exc:
            reason = "http_" + str(exc.response.status_code)
        except httpx.HTTPError as exc:
            reason = type(exc).__name__
        if attempt == 0:
            await asyncio.sleep(1)
    raise SearchFailure(reason)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
async def search_flights(
    *,
    origin: str = Field(pattern="^[A-Za-z]{3}$"),
    destination: str = Field(pattern="^[A-Za-z]{3}$"),
    departure: date,
    return_date: date | None = None,
    adults: int = Field(default=1, ge=1, le=9),
    currency: str = Field(default="USD", pattern="^[A-Za-z]{3}$"),
    cabin: Literal["economy", "premium", "business", "first"] = "economy",
    nonstop: bool = False,
    limit: int = Field(default=10, ge=1, le=30),
) -> dict[str, object]:
    """Google Flights по IATA и датам YYYY-MM-DD. При поиске туда-обратно
    показаны варианты вылета туда с ценой поездки. Обратный рейс выберите по ссылке."""
    origin, destination = origin.upper(), destination.upper()
    if origin == destination or (return_date and return_date < departure):
        raise ValueError("Проверьте аэропорты и порядок дат.")
    routes = [FlightQuery(departure.isoformat(), origin, destination)]
    if return_date:
        routes.append(FlightQuery(return_date.isoformat(), destination, origin))
    query = create_query(flights=routes, passengers=Passengers(adults=adults),
                         trip="round-trip" if return_date else "one-way",
                         currency=currency.upper(), language="en",
                         seat="premium-economy" if cabin == "premium" else cabin,
                         max_stops=0 if nonstop else None)
    result = dict(search_url=query.url(), currency=currency.upper(),
                  round_trip=bool(return_date), flights=[])
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            options = await load_options(client, query)
        for item in options:
            if not item.flights or (nonstop and len(item.flights) != 1):
                continue
            result["flights"].append(dict(price=item.price, airlines=item.airlines,
                stops=len(item.flights)-1, segments=[asdict(s) for s in item.flights]))
            if len(result["flights"]) >= limit:
                break
    except SearchFailure as exc:
        if str(exc).startswith("parse_") or str(exc) == "missing_flight_data":
            try:
                from cards import rendered
                rows, status = await asyncio.wait_for(rendered(query, nonstop, limit), timeout=30)
                logging.info("Flight cards: %s count=%d", status, len(rows))
                if rows:
                    result["flights"] = rows
                    return result
            except Exception as error:
                logging.warning("Flight cards: %s", type(error).__name__)
            from fallback import search_alternate
            try:
                result["flights"] = await asyncio.wait_for(asyncio.to_thread(
                    search_alternate, origin, destination, departure, return_date, adults,
                    currency.upper(), cabin, nonstop, limit), timeout=25)
                if result["flights"]:
                    return result
            except Exception as err:
                logging.warning("Alternate search failed: %s", type(err).__name__)
        result["error_code"] = str(exc)
        result["warning"] = "Не удалось получить или разобрать данные Google. Проверьте поиск по ссылке."
    if not result["flights"]:
        result.setdefault("warning", "Вариантов в ответе нет. Проверьте поиск по ссылке.")
    return result


if __name__ == "__main__":
    mcp.run(transport="stdio")
