import os, requests
from dotenv import load_dotenv
load_dotenv()

WALLET_ADDRESS = os.getenv("CIRCLE_WALLET_ADDRESS")
ENTITY_SECRET = os.getenv("CIRCLE_ENTITY_SECRET")
API_KEY = os.getenv("CIRCLE_API_KEY")

FACILITATOR_URL = "https://x402.org/facilitator"

def pay_and_fetch(url, max_price_usdc=0.01):
    """
    Fetch a URL that requires x402 payment.
    Automatically handles the payment handshake.
    """
    # Step 1: hit the endpoint — expect 402 response
    r = requests.get(url)
    if r.status_code != 402:
        return r.json()

    # Step 2: get payment requirements from headers
    payment_info = r.headers.get("X-Payment-Required")
    print(f"Payment required: {payment_info}")

    # Step 3: submit payment via facilitator
    pay = requests.post(
        f"{FACILITATOR_URL}/pay",
        json={
            "paymentInfo": payment_info,
            "walletAddress": WALLET_ADDRESS,
            "maxPrice": str(max_price_usdc)
        }
    )
    token = pay.json().get("paymentToken")

    # Step 4: retry with payment token
    r2 = requests.get(url, headers={"X-Payment": token})
    return r2.json()

if __name__ == "__main__":
    # Test with a public x402 endpoint
    result = pay_and_fetch("https://api.aisa.circle.com/v1/test")
    print(result)