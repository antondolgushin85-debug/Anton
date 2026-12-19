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
