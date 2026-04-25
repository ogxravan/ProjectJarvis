# payment_router.vy
# ─────────────────────────────────────────────────────────────────────────────
# AgentPaymentRouter — Autonomous micropayment distribution on Arc
# 
# Features:
#   • Holds USDC for distribution
#   • Authorizes specific agents to trigger payments
#   • Batch sends up to 200 payments in one transaction
#   • Tracks on-chain ledger per recipient
# ─────────────────────────────────────────────────────────────────────────────

# USDC interface (6 decimals)
interface USDC:
    def transfer(to: address, amount: uint256) -> bool: view
    def balanceOf(owner: address) -> uint256: view
    def transferFrom(_from: address, _to: address, _value: uint256) -> bool: view

# ── State Variables ───────────────────────────────────────────────────────────

usdc_token: public(USDC)
owner: public(address)
authorized_agent: public(address)

# Recipient ledger: address → (total_earned, payment_count)
recipient_ledger: HashMap[address, (uint256, uint256)]

# Round tracking
round_counter: public(uint256)
total_distributed: public(uint256)

# ── Events ───────────────────────────────────────────────────────────────────

event PaymentDistributed:
    round_id: uint256
    recipient: address
    amount: uint256
    memo: bytes32

event AgentAuthorized:
    agent: address
    authorized_by: address

event RouterFunded:
    from: address
    amount: uint256

# ── Constructor ───────────────────────────────────────────────────────────────

@deploy
def __init__(usdc_address: address):
    """
    Deploy the router with USDC token address.
    Owner is msg.sender (the deploying agent).
    """
    self.usdc_token = USDC(usdc_address)
    self.owner = msg.sender
    self.authorized_agent = msg.sender  # Agent authorizes itself by default
    self.round_counter = 0
    self.total_distributed = 0

# ── Admin Functions ───────────────────────────────────────────────────────────

@external
def authorize_agent(agent: address):
    """Authorize an agent address to call batch_send."""
    assert msg.sender == self.owner, "Only owner can authorize"
    self.authorized_agent = agent
    log AgentAuthorized(agent, msg.sender)

@external
def withdraw_usdc(amount: uint256, to: address):
    """Emergency withdrawal for owner."""
    assert msg.sender == self.owner, "Only owner can withdraw"
    balance: uint256 = self.usdc_token.balanceOf(self)
    assert amount <= balance, "Insufficient balance"
    self.usdc_token.transfer(to, amount)
    log RouterFunded(msg.sender, amount)

# ── Payment Functions ─────────────────────────────────────────────────────────

@external
def deposit(amount: uint256):
    """
    Fund the router with USDC.
    Caller must approve router first, then call deposit.
    """
    assert amount > 0, "Amount must be positive"
    success: bool = self.usdc_token.transferFrom(msg.sender, self, amount)
    assert success, "Transfer failed"
    log RouterFunded(msg.sender, amount)

@external
def batch_send(recipients: address[200], amounts: uint256[200], memo: bytes32):
    """
    Distribute micropayments to up to 200 recipients in one transaction.
    Can only be called by authorized agent.
    """
    assert msg.sender == self.authorized_agent, "Unauthorized agent"
    assert len(recipients) == len(amounts), "Array length mismatch"
    assert len(recipients) > 0, "No recipients"
    assert len(recipients) <= 200, "Too many recipients"

    self.round_counter += 1
    round_id: uint256 = self.round_counter

    total_required: uint256 = 0
    for i in range(len(amounts)):
        total_required += amounts[i]

    router_balance: uint256 = self.usdc_token.balanceOf(self)
    assert router_balance >= total_required, "Insufficient router balance"

    # Execute payments
    for i in range(len(recipients)):
        recipient: address = recipients[i]
        amount: uint256 = amounts[i]
        
        if amount > 0:
            # Transfer USDC
            success: bool = self.usdc_token.transfer(recipient, amount)
            assert success, "Transfer failed"
            
            # Update ledger
            earned, count = self.recipient_ledger[recipient]
            self.recipient_ledger[recipient] = (earned + amount, count + 1)
            
            self.total_distributed += amount
            
            # Emit event
            log PaymentDistributed(round_id, recipient, amount, memo)

# ── View Functions ────────────────────────────────────────────────────────────

@external
@view
def contract_balance() -> uint256:
    """Returns router's USDC balance."""
    return self.usdc_token.balanceOf(self)

@external
@view
def recipient_stats(recipient: address) -> (uint256, uint256):
    """Returns (total_earned, payment_count) for a recipient."""
    return self.recipient_ledger[recipient]

@external
@view
def get_round_counter() -> uint256:
    """Returns current round counter."""
    return self.round_counter

@external
@view
def get_total_distributed() -> uint256:
    """Returns total USDC distributed (atomic units)."""
    return self.total_distributed
