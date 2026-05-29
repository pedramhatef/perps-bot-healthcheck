def place_with_retry(client, market, size):
    try:
        return client.place_order(market, size)
    except TimeoutError:
        # blind resubmit: never checks whether the first order landed
        return client.place_order(market, size)
