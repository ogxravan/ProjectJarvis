"""
Production-grade Circle API client for Arc testnet.
Fixes: entity secret refresh, proper error handling, tx hash extraction.
"""
import os
import uuid
import base64
import time
import json
import requests
from cryptography.hazmat.primitives.asymmetric.padding import OAEP, MGF1
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from dotenv import load_dotenv

load_dotenv()

CIRCLE_API_KEY = os.getenv("CIRCLE_API_KEY")
WALLET_ID = os.getenv("CIRCLE_WALLET_ID")
ENTITY_SECRET = os.getenv("CIRCLE_ENTITY_SECRET")
BASE_URL = "https://api.circle.com/v1/w3s"
ARC_USDC_TOKEN_ID = os.getenv("ARC_USDC_TOKEN_ID", "15dc2b5d-0994-58b0-bf8c-3a0501148ee8")

HEADERS = {
    "Authorization": f"Bearer {CIRCLE_API_KEY}",
    "Content-Type": "application/json"
}

# Cache the public key (it doesn't change often)
_PUBLIC_KEY_CACHE = None


def _get_public_key():
    global _PUBLIC_KEY_CACHE
    if _PUBLIC_KEY_CACHE:
        return _PUBLIC_KEY_CACHE
    resp = requests.get(f"{BASE_URL}/config/entity/publicKey", headers=HEADERS)
    resp.raise_for_status()
    pem = resp.json()["data"]["publicKey"]
    _PUBLIC_KEY_CACHE = serialization.load_pem_public_key(
        pem.encode(), backend=default_backend()
    )
    return _PUBLIC_KEY_CACHE


def get_encrypted_entity_secret():
    """
    MUST generate fresh ciphertext for EACH call.
    Circle rejects reused ciphertexts.
    """
    if not ENTITY_SECRET:
        raise ValueError("CIRCLE_ENTITY_SECRET not set in .env")
    
    public_key = _get_public_key()
    entity_secret_bytes = bytes.fromhex(ENTITY_SECRET)
    
    encrypted = public_key.encrypt(
        entity_secret_bytes,
        OAEP(
            mgf=MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    return base64.b64encode(encrypted).decode()


def send_usdc_real(to_address: str, amount: str, wallet_id: str = None) -> dict:
    """
    REAL USDC transfer on Arc testnet.
    Returns Circle tx object including id.
    """
    wallet_id = wallet_id or WALLET_ID
    
    if not wallet_id:
        raise ValueError("No wallet_id provided and CIRCLE_WALLET_ID not set")
    
    payload = {
        "idempotencyKey": str(uuid.uuid4()),
        "entitySecretCiphertext": get_encrypted_entity_secret(),
        "walletId": wallet_id,
        "tokenId": ARC_USDC_TOKEN_ID,
        "destinationAddress": to_address,
        "amounts": [str(amount)],
        "feeLevel": "LOW"
    }
    
    resp = requests.post(
        f"{BASE_URL}/developer/transactions/transfer",
        headers=HEADERS,
        json=payload,
        timeout=30
    )
    
    if resp.status_code not in [200, 201, 202]:
        error_detail = resp.text
        try:
            error_json = resp.json()
            error_detail = json.dumps(error_json, indent=2)
        except:
            pass
        raise Exception(
            f"Circle API {resp.status_code}:\n{error_detail}\n"
            f"Payload (minus secret): {{'to': {to_address}, 'amount': {amount}}}"
        )
    
    return resp.json()


def wait_for_confirmation(tx_id: str, max_wait: int = 90) -> dict:
    """Poll until tx is confirmed onchain. Returns tx hash."""
    start = time.time()
    last_state = None
    
    while time.time() - start < max_wait:
        resp = requests.get(
            f"{BASE_URL}/transactions/{tx_id}",
            headers=HEADERS
        )
        
        if resp.status_code != 200:
            time.sleep(2)
            continue
        
        data = resp.json().get("data", {}).get("transaction", {})
        state = data.get("state")
        
        if state != last_state:
            print(f"   [{tx_id[:8]}...] state: {state}")
            last_state = state
        
        if state == "COMPLETE":
            return {
                "status": "confirmed",
                "tx_hash": data.get("txHash"),
                "block_height": data.get("blockHeight"),
                "network_fee": data.get("networkFee"),
                "data": data
            }
        
        if state in ["FAILED", "CANCELLED", "DENIED"]:
            return {
                "status": "failed",
                "error_reason": data.get("errorReason"),
                "data": data
            }
        
        time.sleep(3)
    
    return {"status": "pending", "tx_id": tx_id}


def get_wallet_balance(wallet_id: str = None) -> dict:
    wallet_id = wallet_id or WALLET_ID
    resp = requests.get(
        f"{BASE_URL}/wallets/{wallet_id}/balances",
        headers=HEADERS
    )
    return resp.json()


def get_wallet_info(wallet_id: str = None) -> dict:
    wallet_id = wallet_id or WALLET_ID
    resp = requests.get(
        f"{BASE_URL}/wallets/{wallet_id}",
        headers=HEADERS
    )
    return resp.json()