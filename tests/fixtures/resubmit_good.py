def place_with_retry(client, market, size):
    try:
        return client.place_order(market, size)
    except TimeoutError:
        existing = client.fetch_order(market)
        if existing and existing.status == "OPEN":
            return existing
        return client.place_order(market, size)
