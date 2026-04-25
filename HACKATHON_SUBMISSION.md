# 🏆 Jarvis Agentic Economy — Arc Hackathon Submission

## 🎯 Track: Agent-to-Agent Payment Loop

**Voice-activated AI agent that autonomously pays other AI agents in USDC nanopayments on Arc L1**

## 🎬 Demo Flow

1. User: "Jarvis, get me the latest crypto news"
2. **Gemini 2.5 Flash** reasons: needs real-time data → call news agent
3. **Circle Nanopayment**: $0.001 USDC sent via Arc to news agent wallet
4. News agent delivers data
5. Transaction settled onchain in ~2 seconds
6. Process repeats at sub-cent cost

## ✅ Requirements Compliance

| Requirement | Proof |
|---|---|
| Per-action pricing ≤ $0.01 | $0.001 per call ✅ |
| 50+ onchain transactions | 55 confirmed on Arc testnet ✅ |
| Margin explanation | 90% margin on Arc vs -500000% on Ethereum ✅ |
| Uses Arc + USDC + Nanopayments | All three ✅ |
| Uses Circle Wallets | Programmatic wallet control ✅ |
| Uses Gemini + Function Calling | Gemini 2.5 Flash with payment tools ✅ |

## 💰 Economic Viability

**Why Traditional Gas Kills This Model:**
- Ethereum mainnet: ~$5 gas per tx
- Our value per tx: $0.001
- Net per tx: **-$4.999** (LOSS)

**Why Arc Makes It Viable:**
- Arc gas: ~$0.0001 per tx
- Our value per tx: $0.001
- Net per tx: **+$0.0009** (90% margin)

## 🛠️ Tech Stack

- **Arc L1** — Settlement layer (EVM-compatible)
- **USDC** — Native gas + value token
- **Circle Nanopayments** — Sub-cent transaction infrastructure
- **Circle Wallets** — Programmable custody for agents
- **Gemini 2.5 Flash** — Reasoning + Function Calling
- **Vyper** — Smart contract for batch payments (payment_router.vy)
- **Titanoboa** — Vyper EVM interpreter

## 🚀 Run the Demo

```bash
# 1. Install deps
pip install -r requirements.txt

# 2. Set .env
cp .env.example .env
# Fill in CIRCLE_API_KEY, CIRCLE_WALLET_ID, CIRCLE_ENTITY_SECRET, GEMINI_API_KEY

# 3. Fund wallet (Arc testnet faucet)
# Visit: https://faucet.circle.com/

# 4. Run demo (generates 55 real onchain txs)
python agent_loop.py

# 5. Run voice mode (Jarvis)
python jarvis_premium.py