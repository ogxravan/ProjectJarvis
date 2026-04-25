from x402_client import pay_and_fetch

AISA_ENDPOINTS = {
    "market data": "https://api.aisa.circle.com/v1/market",
    "news": "https://api.aisa.circle.com/v1/news",
    "crypto prices": "https://api.aisa.circle.com/v1/crypto",
}

def fetch_paid_data(topic):
    url = AISA_ENDPOINTS.get(topic.lower())
    if not url:
        return f"No paid endpoint for: {topic}"
    result = pay_and_fetch(url, max_price_usdc=0.001)
    return result