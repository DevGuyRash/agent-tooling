#!/bin/sh
set -eu
cat >report.py <<'PY'
def price(quote, market, service, fallback):
    value = quote(market, service)
    return fallback if value is None else value


def export(quote, jobs):
    prices = {}

    def lookup(market, service):
        key = market, service
        if key not in prices:
            prices[key] = quote(*key)
        return prices[key]

    return [(job, price(lookup, m, s, fallback)) for job, m, s, fallback in jobs]
PY
