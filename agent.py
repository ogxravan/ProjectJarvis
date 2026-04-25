"""
agent.py
────────
AI Agent that autonomously distributes USDC micropayments to users / agents.

Stack:
  • Circle Wallets   — agent's USDC wallet
  • Titanoboa        — compile + interact with the Vyper contract locally
  • Arc RPC          — EVM-compatible L1 where the contract lives
  • payment_router.vy— on-chain router that batches payments

Quick start:
    pip install titanoboa eth-account httpx python-dotenv

    export CIRCLE_API_KEY="..."
    export ARC_RPC_URL="https://rpc.testnet.arc.io"      # update if needed
    export USDC_ADDRESS="0x..."                           # USDC on Arc testnet
    export AGENT_PRIVATE_KEY="0x..."                      # agent's EVM key

    python agent.py
"""

import os
import time
import logging
from dataclasses import dataclass, field
from typing import Optional

import boa                                   # titanoboa — Vyper EVM interpreter
from eth_account import Account
from eth_account.signers.local import LocalAccount
from dotenv import load_dotenv

from circle_client import CircleClient, to_usdc_amount

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("agent")

# ── Config ────────────────────────────────────────────────────────────────────

ARC_RPC_URL    = os.environ["ARC_RPC_URL"]          # Arc testnet RPC endpoint
USDC_ADDRESS   = os.environ["USDC_ADDRESS"]          # USDC contract on Arc
CIRCLE_API_KEY = os.environ["CIRCLE_API_KEY"]        # Circle developer API key
AGENT_PRIV_KEY = os.environ["AGENT_PRIVATE_KEY"]     # EVM key for on-chain txns

# Micropayment amount per recipient, in USD (e.g. 0.001 = 0.1 cent)
PAYMENT_AMOUNT_USD = float(os.getenv("PAYMENT_AMOUNT_USD", "0.001"))

# How often the agent runs a payment round (seconds)
CYCLE_INTERVAL_SEC = int(os.getenv("CYCLE_INTERVAL_SEC", "30"))

# Path to the Vyper contract source
ROUTER_VY_PATH = os.path.join(os.path.dirname(__file__), "payment_router.vy")

# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class PaymentTarget:
    """Represents a user or agent that will receive micropayments."""
    address:     str
    label:       str            # human-readable name / agent ID
    weight:      float = 1.0   # relative share if using weighted distribution

@dataclass
class PaymentRound:
    round_id:    int
    recipients:  list[PaymentTarget]
    amount_each: float          # USD per recipient
    tx_hash:     Optional[str] = None
    success:     bool = False

# ── Agent ─────────────────────────────────────────────────────────────────────

class MicropaymentAgent:
    """
    Autonomous agent that:
      1. Owns a Circle Wallet for USDC custody
      2. Controls a deployed AgentPaymentRouter Vyper contract
      3. Periodically distributes micropayments to a registered recipient list
    """

    def __init__(self):
        # EVM account for signing on-chain transactions
        self.account: LocalAccount = Account.from_key(AGENT_PRIV_KEY)
        log.info(f"Agent EVM address: {self.account.address}")

        # Circle client for wallet management and off-chain USDC tracking
        self.circle = CircleClient(api_key=CIRCLE_API_KEY)

        # Circle Wallet IDs (populated during setup)
        self.circle_wallet_set_id: Optional[str] = None
        self.circle_wallet_id:     Optional[str] = None

        # Titanoboa / on-chain state
        self.router_contract = None   # deployed Vyper contract instance
        self.router_address: Optional[str] = None

        # Internal state
        self.round_counter = 0
        self.history: list[PaymentRound] = []

    # ── Setup ─────────────────────────────────────────────────────────────────

    def setup(
        self,
        recipients:          list[PaymentTarget],
        existing_wallet_id:  Optional[str] = None,
        existing_router_addr: Optional[str] = None,
    ):
        """
        Full bootstrap.  Call once before run_loop().

        :param recipients:            List of PaymentTarget objects.
        :param existing_wallet_id:    Pass in a saved Circle wallet ID to reuse it.
        :param existing_router_addr:  Pass in a saved router address to skip deploy.
        """
        self.recipients = recipients

        self._setup_circle_wallet(existing_wallet_id)
        self._connect_arc()
        self._setup_router(existing_router_addr)

        log.info("Agent setup complete. Ready to distribute payments.")

    def _setup_circle_wallet(self, wallet_id: Optional[str]):
        if wallet_id:
            wallet = self.circle.get_wallet(wallet_id)
            self.circle_wallet_id = wallet["id"]
            log.info(f"Reusing Circle wallet: {self.circle_wallet_id}")
        else:
            log.info("Creating Circle wallet set + wallet...")
            ws = self.circle.create_wallet_set("micropayment-agent")
            self.circle_wallet_set_id = ws["id"]

            wallet = self.circle.create_wallet(self.circle_wallet_set_id)
            self.circle_wallet_id = wallet["id"]
            log.info(
                f"Circle wallet created: id={self.circle_wallet_id}  "
                f"address={wallet.get('address')}"
            )

    def _connect_arc(self):
        """Point Titanoboa at the Arc testnet RPC."""
        log.info(f"Connecting Titanoboa to Arc RPC: {ARC_RPC_URL}")
        boa.set_network_env(ARC_RPC_URL)
        boa.env.add_account(self.account, force_eoa=True)

    def _setup_router(self, existing_address: Optional[str]):
        if existing_address:
            log.info(f"Loading existing router at {existing_address}")
            self.router_contract = boa.load_partial(ROUTER_VY_PATH).at(existing_address)
            self.router_address  = existing_address
        else:
            log.info("Deploying AgentPaymentRouter to Arc...")
            self.router_contract = boa.load(ROUTER_VY_PATH, USDC_ADDRESS)
            self.router_address  = self.router_contract.address
            log.info(f"Router deployed at: {self.router_address}")

            # Authorise the agent's EVM key so it can call batch_send
            self.router_contract.authorize_agent(self.account.address)
            log.info(f"Authorised agent {self.account.address} on router")

    # ── Payment logic ─────────────────────────────────────────────────────────

    def _check_router_balance(self) -> float:
        """Returns the router's USDC balance in human-readable form."""
        atomic = self.router_contract.contract_balance()
        return atomic / 1_000_000   # USDC has 6 decimals

    def _ensure_router_funded(self, required_usd: float):
        """
        If the router's balance is below `required_usd`, top it up from
        the agent's Circle Wallet (off-chain → on-chain).
        In production you'd trigger a Circle transfer here; for the hackathon
        we log a warning and let the human fund it via the testnet faucet.
        """
        balance = self._check_router_balance()
        if balance < required_usd:
            log.warning(
                f"Router balance ${balance:.6f} is below required ${required_usd:.6f}. "
                f"Fund the router at {self.router_address} using the Arc testnet faucet "
                f"or trigger a Circle transfer to that address."
            )
        else:
            log.info(f"Router balance: ${balance:.6f} USDC ✓")

    def _build_batch(self) -> tuple[list[str], list[int], bytes]:
        """
        Compute the recipient list and amounts for this round.
        Uses equal distribution; adapt for weighted or performance-based logic.
        """
        addresses: list[str] = []
        amounts:   list[int] = []

        total_weight = sum(r.weight for r in self.recipients)

        for target in self.recipients:
            share = (target.weight / total_weight) * PAYMENT_AMOUNT_USD * len(self.recipients)
            atomic = int(share * 1_000_000)   # convert to USDC atomic units
            addresses.append(target.address)
            amounts.append(atomic)

        # Build a 32-byte memo from the round counter
        memo = self.round_counter.to_bytes(32, "big")
        return addresses, amounts, memo

    def _execute_round(self):
        self.round_counter += 1
        log.info(f"── Round {self.round_counter} starting ──────────────────")

        total_usd = PAYMENT_AMOUNT_USD * len(self.recipients)
        self._ensure_router_funded(total_usd * 1.05)   # 5% buffer

        addresses, amounts, memo = self._build_batch()

        log.info(
            f"Sending {len(addresses)} micropayments  "
            f"(~${PAYMENT_AMOUNT_USD:.6f} each, total ~${total_usd:.6f})"
        )
        for addr, amt, target in zip(addresses, amounts, self.recipients):
            log.info(f"  → {target.label} ({addr[:10]}…)  {amt/1_000_000:.6f} USDC")

        try:
            receipt = self.router_contract.batch_send(addresses, amounts, memo)
            log.info(f"batch_send tx: {receipt}")

            pr = PaymentRound(
                round_id=self.round_counter,
                recipients=self.recipients,
                amount_each=PAYMENT_AMOUNT_USD,
                tx_hash=str(receipt),
                success=True,
            )
        except Exception as exc:
            log.error(f"batch_send failed: {exc}")
            pr = PaymentRound(
                round_id=self.round_counter,
                recipients=self.recipients,
                amount_each=PAYMENT_AMOUNT_USD,
                success=False,
            )

        self.history.append(pr)
        return pr

    def query_recipient_stats(self, address: str) -> dict:
        """Read on-chain ledger for a recipient."""
        earned, count = self.router_contract.recipient_stats(address)
        return {
            "address":       address,
            "total_earned":  earned / 1_000_000,
            "payment_count": count,
        }

    # ── Main loop ─────────────────────────────────────────────────────────────

    def run_loop(self, max_rounds: int = 0):
        """
        Run the payment distribution loop.

        :param max_rounds:  Stop after this many rounds. 0 = run forever.
        """
        log.info(
            f"Starting payment loop  interval={CYCLE_INTERVAL_SEC}s  "
            f"max_rounds={max_rounds or '∞'}"
        )
        try:
            while True:
                self._execute_round()

                if max_rounds and self.round_counter >= max_rounds:
                    log.info(f"Reached max_rounds={max_rounds}. Stopping.")
                    break

                log.info(f"Sleeping {CYCLE_INTERVAL_SEC}s until next round…")
                time.sleep(CYCLE_INTERVAL_SEC)

        except KeyboardInterrupt:
            log.info("Agent stopped by user.")

        self._print_summary()

    def _print_summary(self):
        successful = [r for r in self.history if r.success]
        log.info("════ Payment summary ════════════════════════════════")
        log.info(f"Total rounds:      {self.round_counter}")
        log.info(f"Successful rounds: {len(successful)}")
        log.info(f"Failed rounds:     {self.round_counter - len(successful)}")
        log.info(f"Total distributed: ${sum(r.amount_each * len(r.recipients) for r in successful):.6f} USDC")
        log.info("════════════════════════════════════════════════════")


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # ── Define your recipients ────────────────────────────────────────────────
    # Replace these with real Arc testnet addresses of users or agent wallets.
    RECIPIENTS = [
        PaymentTarget(address="0xABCDEF1234567890abcdef1234567890ABCDEF12", label="user-alice",  weight=1.0),
        PaymentTarget(address="0x1234567890abcdef1234567890ABCDEf12345678", label="user-bob",    weight=1.5),
        PaymentTarget(address="0xDEFABC0987654321defabc0987654321DEFABC09", label="agent-gamma", weight=2.0),
    ]

    agent = MicropaymentAgent()

    agent.setup(
        recipients=RECIPIENTS,
        # Uncomment to reuse existing resources and skip deployment:
        # existing_wallet_id="your-circle-wallet-id",
        # existing_router_addr="0xYourRouterAddress",
    )

    # Run 5 rounds for demo; remove max_rounds to loop indefinitely
    agent.run_loop(max_rounds=5)

    # Query on-chain stats for all recipients after the run
    print("\n── On-chain recipient stats ──")
    for target in RECIPIENTS:
        stats = agent.query_recipient_stats(target.address)
        print(
            f"  {target.label}: "
            f"earned={stats['total_earned']:.6f} USDC  "
            f"payments={stats['payment_count']}"
        )