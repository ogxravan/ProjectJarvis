"""
circle_client.py
────────────────
Thin, typed wrapper around the Circle Wallets REST API.

Docs: https://developers.circle.com/w3s/reference
"""

import uuid
import httpx
from typing import Optional


# Arc testnet chain identifier used by Circle's API.
# Check Circle docs / Arc docs if this value changes during the hackathon.
ARC_BLOCKCHAIN = "ARC"

# USDC has 6 decimal places: 1 USDC = 1_000_000 atomic units
USDC_DECIMALS = 6


def to_usdc_amount(dollars: float) -> str:
    """Convert a human-readable dollar amount to a USDC string (6 decimals)."""
    return f"{dollars:.6f}"


def from_atomic(atomic: int) -> float:
    """Convert atomic USDC units (int) back to a human-readable float."""
    return atomic / 10 ** USDC_DECIMALS


class CircleClient:
    """
    Wraps the Circle Programmable Wallets API (W3S).

    Usage:
        client = CircleClient(api_key="YOUR_KEY")
        ws = client.create_wallet_set("my-agent")
        wallet = client.create_wallet(ws["id"])
        print(wallet["address"])  # EVM address on Arc
    """

    BASE_URL = "https://api.circle.com/v1/w3s"

    def __init__(self, api_key: str, entity_secret: Optional[str] = None):
        """
        :param api_key:        Circle API key from developer.circle.com
        :param entity_secret:  Your entity secret (needed for server-side wallets).
                               Keep this out of source control — use env vars.
        """
        self.api_key       = api_key
        self.entity_secret = entity_secret
        self._http = httpx.Client(
            base_url=self.BASE_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type":  "application/json",
            },
            timeout=30,
        )

    # ── Internal ──────────────────────────────────────────────────────────────

    def _idempotency_key(self) -> str:
        return str(uuid.uuid4())

    def _raise_for_status(self, resp: httpx.Response) -> dict:
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Circle API error {resp.status_code}: {resp.text}"
            )
        return resp.json()

    # ── Wallet Sets ───────────────────────────────────────────────────────────

    def create_wallet_set(self, name: str) -> dict:
        """
        Create a named wallet set (logical grouping of wallets).
        Returns the full wallet set object including its `id`.
        """
        payload = {
            "idempotencyKey": self._idempotency_key(),
            "name": name,
        }
        resp = self._http.post("/developer/walletSets", json=payload)
        return self._raise_for_status(resp)["data"]["walletSet"]

    def get_wallet_sets(self) -> list[dict]:
        resp = self._http.get("/walletSets")
        return self._raise_for_status(resp)["data"]["walletSets"]

    # ── Wallets ───────────────────────────────────────────────────────────────

    def create_wallet(
        self,
        wallet_set_id: str,
        blockchain: str = ARC_BLOCKCHAIN,
        count: int = 1,
    ) -> dict | list[dict]:
        """
        Create one or more developer-controlled wallets in a wallet set.
        Returns a single wallet dict if count=1, else a list.
        """
        payload = {
            "idempotencyKey": self._idempotency_key(),
            "blockchains":    [blockchain],
            "count":          count,
            "walletSetId":    wallet_set_id,
        }
        resp    = self._http.post("/developer/wallets", json=payload)
        wallets = self._raise_for_status(resp)["data"]["wallets"]
        return wallets[0] if count == 1 else wallets

    def get_wallet(self, wallet_id: str) -> dict:
        resp = self._http.get(f"/wallets/{wallet_id}")
        return self._raise_for_status(resp)["data"]["wallet"]

    def get_wallet_balance(self, wallet_id: str) -> list[dict]:
        """
        Returns a list of token balance objects.
        Filter for `token.symbol == 'USDC'` to get the USDC balance.
        """
        resp = self._http.get(f"/wallets/{wallet_id}/balances")
        return self._raise_for_status(resp)["data"]["tokenBalances"]

    def usdc_balance(self, wallet_id: str) -> float:
        """Convenience: returns the wallet's USDC balance as a float."""
        balances = self.get_wallet_balance(wallet_id)
        for b in balances:
            if b.get("token", {}).get("symbol") == "USDC":
                return float(b["amount"])
        return 0.0

    # ── Transactions ──────────────────────────────────────────────────────────

    def transfer_usdc(
        self,
        wallet_id:        str,
        destination_address: str,
        amount:           str,               # e.g. "0.001000" — 6 decimal places
        blockchain:       str = ARC_BLOCKCHAIN,
        usdc_contract:    Optional[str] = None,
    ) -> dict:
        """
        Initiate a USDC transfer from a developer-controlled wallet.

        :param wallet_id:            Source Circle wallet ID (not address).
        :param destination_address:  EVM address of the recipient.
        :param amount:               String amount with 6 decimal places.
        :param usdc_contract:        USDC token contract address on Arc.
                                     Leave None to let Circle resolve it automatically.
        """
        destination: dict = {
            "type":    "blockchain",
            "address": destination_address,
            "chain":   blockchain,
        }
        amounts = [amount]
        token_address = usdc_contract  # None → Circle uses the chain default

        payload: dict = {
            "idempotencyKey":     self._idempotency_key(),
            "walletId":           wallet_id,
            "destinationAddress": destination_address,
            "blockchain":         blockchain,
            "amounts":            amounts,
            "feeLevel":           "MEDIUM",    # LOW | MEDIUM | HIGH
        }
        if token_address:
            payload["tokenAddress"] = token_address

        resp = self._http.post("/developer/transactions/transfer", json=payload)
        return self._raise_for_status(resp)["data"]["transaction"]

    def get_transaction(self, transaction_id: str) -> dict:
        resp = self._http.get(f"/transactions/{transaction_id}")
        return self._raise_for_status(resp)["data"]["transaction"]

    def wait_for_transaction(
        self,
        transaction_id: str,
        poll_interval:  float = 2.0,
        max_attempts:   int   = 30,
    ) -> dict:
        """
        Poll until the transaction reaches a terminal state.
        Returns the final transaction object.
        """
        import time
        TERMINAL = {"COMPLETE", "FAILED", "CANCELLED", "DENIED"}
        for _ in range(max_attempts):
            tx = self.get_transaction(transaction_id)
            if tx.get("state") in TERMINAL:
                return tx
            time.sleep(poll_interval)
        raise TimeoutError(
            f"Transaction {transaction_id} did not complete in time."
        )

    # ── Utilities ─────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        return f"<CircleClient base_url={self.BASE_URL}>"