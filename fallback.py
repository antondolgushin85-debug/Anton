"""Read valid itineraries when optional Google metadata is missing."""
import json
from selectolax.lexbor import LexborHTMLParser
from fast_flights.model import Airport, Flights, SimpleDatetime, SingleFlight


def timestamp(day, clock):
    if len(day) != 3 or not all(isinstance(x, int) for x in day):
        raise ValueError
    hour, minute = [*(clock or []), 0, 0][:2]
    return SimpleDatetime(tuple(day), (hour or 0, minute or 0))


def extract(html):
    for node in LexborHTMLParser(html).css("script"):
        text = node.text()
        if "AF_initDataCallback" not in text or "data:" not in text:
            continue
        try:
            payload, _ = json.JSONDecoder().raw_decode(text.split("data:", 1)[1].lstrip())
        except ValueError:
            continue
        if not isinstance(payload, list):
            continue
        options = []
        for section in payload[2:4]:
            if not isinstance(section, list) or not section or not isinstance(section[0], list):
                continue
            for row in section[0]:
                try:
                    flight, price = row[0], row[1][0][1]
                    if type(price) is not int or price <= 0 or not isinstance(flight[1], list):
                        continue
                    segments = []
                    for leg in flight[2]:
                        if not all(isinstance(leg[i], str) and len(leg[i]) == 3 for i in (3,6)):
                            raise ValueError
                        segments.append(SingleFlight(
                            Airport(name=leg[4], code=leg[3]), Airport(name=leg[5], code=leg[6]),
                            timestamp(leg[20], leg[8]), timestamp(leg[21], leg[10]),
                            leg[11], leg[17]))
                    if segments:
                        options.append(Flights(flight[0], price, flight[1], segments, None))
                except (ValueError, TypeError, KeyError, IndexError):
                    continue
        if options:
            return options
    return []


def search_alternate(origin, destination, departure, return_date, adults, currency, cabin, nonstop, limit):
    from fli.models import (Airport as Code, PassengerInfo, SeatType, MaxStops,
                            SortBy, FlightSearchFilters, FlightSegment, TripType)
    from fli.search import SearchFlights

    def segment(a, b, day):
        return FlightSegment(departure_airport=[[Code[a], 0]], arrival_airport=[[Code[b], 0]],
                             travel_date=day.isoformat())

    routes = [segment(origin, destination, departure)]
    if return_date:
        routes.append(segment(destination, origin, return_date))
    filters = FlightSearchFilters(
        trip_type=TripType.ROUND_TRIP if return_date else TripType.ONE_WAY,
        passenger_info=PassengerInfo(adults=adults), flight_segments=routes,
        seat_type=SeatType["PREMIUM_ECONOMY" if cabin == "premium" else cabin.upper()],
        stops=MaxStops.NON_STOP if nonstop else MaxStops.ANY, sort_by=SortBy.CHEAPEST)
    rows = SearchFlights().search(filters, currency=currency, language="en", top_n=min(3, limit))
    results = []
    for row in rows or []:
        parts = row if isinstance(row, tuple) else (row,)
        if nonstop and any(p.stops for p in parts):
            continue
        last = parts[-1]
        if last.currency and last.currency.upper() != currency:
            continue
        results.append(dict(price=last.price, airlines=list(dict.fromkeys(
            leg.airline.value for leg in parts[0].legs)), stops=parts[0].stops,
            segments=[leg.model_dump(mode="json", include={"flight_number", "departure_datetime",
                "arrival_datetime", "duration", "aircraft"}) | dict(
                origin=leg.departure_airport.name, destination=leg.arrival_airport.name,
                airline=leg.airline.name) for leg in parts[0].legs]))
        if len(results) >= limit:
            break
    return results
