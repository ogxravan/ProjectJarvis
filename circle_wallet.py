KNOWN_WALLETS = {
    "my second wallet": "0x33b9d656757f4241f9482bf5a76dea517863ae6d",
    "wallet two": "0x33b9d656757f4241f9482bf5a76dea517863ae6d",
    "backup wallet": "0x33b9d656757f4241f9482bf5a76dea517863ae6d",
    # add more as needed
}
import os, requests
from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("CIRCLE_API_KEY")
WALLET_ID = os.getenv("CIRCLE_WALLET_ID")
BASE = "https://api.circle.com/v1/w3s"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

def get_balance():
    r = requests.get(
        f"{BASE}/wallets/{WALLET_ID}/balances",
        headers=HEADERS
    )
    return r.json()

def send_usdc(to_address, amount):
    import uuid
    from cryptography.hazmat.primitives.asymmetric.padding import OAEP, MGF1
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.backends import default_backend
    import base64

    # Get entity public key to encrypt entity secret
    key_resp = requests.get(
        f"{BASE}/config/entity/publicKey",
        headers=HEADERS
    ).json()
    public_key_pem = key_resp["data"]["publicKey"]

    # Encrypt entity secret
    entity_secret_bytes = bytes.fromhex(os.getenv("CIRCLE_ENTITY_SECRET"))
    public_key = serialization.load_pem_public_key(
        public_key_pem.encode(), backend=default_backend()
    )
    encrypted = public_key.encrypt(
        entity_secret_bytes,
        OAEP(mgf=MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    )
    ciphertext = base64.b64encode(encrypted).decode()

    # ARC-TESTNET USDC token ID
    USDC_TOKEN_ID = "15dc2b5d-0994-58b0-bf8c-3a0501148ee8"

    r = requests.post(
        f"{BASE}/developer/transactions/transfer",
        headers=HEADERS,
        json={
            "idempotencyKey": str(uuid.uuid4()),
            "entitySecretCiphertext": ciphertext,
            "walletId": WALLET_ID,
            "tokenId": USDC_TOKEN_ID,
            "destinationAddress": to_address,
            "amounts": [str(amount)],
            "feeLevel": "MEDIUM"
        }
    )
    return r.json()

def get_tx_status(tx_id):
    r = requests.get(
        f"{BASE}/transactions/{tx_id}",
        headers=HEADERS
    )
    return r.json()

if __name__ == "__main__":
    print(get_balance()) 