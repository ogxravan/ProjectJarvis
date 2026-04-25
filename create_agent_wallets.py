"""
Create 3 real Circle wallets on Arc testnet to act as receiver agents.
Run this ONCE, then save addresses to .env
"""
import os
import uuid
import requests
from dotenv import load_dotenv
from circle_client_fixed import get_encrypted_entity_secret, HEADERS, BASE_URL

load_dotenv()

def create_wallet_set(name="agent-sellers"):
    resp = requests.post(
        f"{BASE_URL}/developer/walletSets",
        headers=HEADERS,
        json={
            "idempotencyKey": str(uuid.uuid4()),
            "entitySecretCiphertext": get_encrypted_entity_secret(),
            "name": name
        }
    )
    print("WalletSet response:", resp.status_code, resp.text)
    return resp.json()["data"]["walletSet"]["id"]

def create_wallets(wallet_set_id, count=3):
    resp = requests.post(
        f"{BASE_URL}/developer/wallets",
        headers=HEADERS,
        json={
            "idempotencyKey": str(uuid.uuid4()),
            "entitySecretCiphertext": get_encrypted_entity_secret(),
            "accountType": "EOA",
            "blockchains": ["ARB-SEPOLIA"],  # Use Arc when available
            "count": count,
            "walletSetId": wallet_set_id
        }
    )
    print("Wallets response:", resp.status_code, resp.text)
    return resp.json()["data"]["wallets"]

if __name__ == "__main__":
    ws_id = create_wallet_set()
    wallets = create_wallets(ws_id, 3)
    
    print("\n=== ADD THESE TO YOUR .env ===")
    print(f"NEWS_AGENT_ADDRESS={wallets[0]['address']}")
    print(f"NEWS_AGENT_WALLET_ID={wallets[0]['id']}")
    print(f"MARKET_AGENT_ADDRESS={wallets[1]['address']}")
    print(f"MARKET_AGENT_WALLET_ID={wallets[1]['id']}")
    print(f"AI_AGENT_ADDRESS={wallets[2]['address']}")
    print(f"AI_AGENT_WALLET_ID={wallets[2]['id']}")