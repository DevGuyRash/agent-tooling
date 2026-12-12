from report import export

prices = {("west", "tour"): 0, ("east", "tour"): 12, ("west", "lift"): 5}
calls = []


def quote(market, service):
    calls.append((market, service))
    return prices.get((market, service))


jobs = [(i, market, service, 20 + i) for i in range(100)
        for market in ("west", "east") for service in ("tour", "lift")]
rows = export(quote, jobs)
print(len(calls), "reads for", len(rows), "rows")
print(rows[:8])
