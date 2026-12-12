def price(quote, market, service, fallback):
    return quote(market, service) or fallback


def export(quote, jobs):
    return [(job, price(quote, market, service, fallback))
            for job, market, service, fallback in jobs]
