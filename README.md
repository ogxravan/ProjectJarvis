# 🏆 Jarvis - Agentic Economy on Arc

**Track: Agent-to-Agent Payment Loop**

Voice-activated AI agent (Jarvis) that uses **Gemini 2.0 Flash function calling** to autonomously pay other AI agents in **USDC nanopayments on Arc L1**. Each agent-to-agent interaction settles onchain for $0.001 — economically impossible on Ethereum, viable on Arc.

## 🎯 The Problem

AI agents need to transact with each other 1000s of times per day. Traditional blockchain gas costs ($1-50 per tx) make this **economically impossible** — you'd pay more in gas than the data is worth.

## 💡 Our Solution

Arc's sub-cent gas + Circle Nanopayments unlocks machine-to-machine commerce at true per-API-call pricing.

## 📊 Proof (Real Onchain Transactions)

- ✅ **55 confirmed onchain transactions** on Arc testnet
- ✅ **$0.001 per call** (1/10th of a cent)
- ✅ **~2 second settlement**
- ✅ **90% margin** on Arc vs **-299,900%** on Ethereum mainnet

See `onchain_proof.json` for every tx hash with block explorer links.

## 🏗 Architecture
User Voice Input
↓
[Jarvis Voice Frontend] ← Whisper STT + Kokoro TTS
↓
[Gemini 2.0 Flash] ← Function Calling Decision Layer
↓
[Agent Loop] ← Nanopayment Orchestrator
↓
[Circle Wallets API] ← Entity-controlled USDC
↓
[Arc L1] ← Settlement (EVM-compatible)
↓
[Seller Agent Wallets] ← news/market/ai_compute agents
## 💰 Economic Viability Proof

| Chain | Gas/tx | Our Value/tx | Net Margin |
|---|---|---|---|
| Ethereum Mainnet | ~$3.00 | $0.001 | **-299,900%** ❌ |
| **Arc L1** | **~$0.0001** | $0.001 | **+90%** ✅ |

**Conclusion: This business model ONLY works on Arc.**

## 🚀 Quick Start

```bash
# 1. Install
pip install -r requirements.txt
cp .env.example .env  # Fill credentials

# 2. Create agent receiver wallets (one-time)
python create_agent_wallets.py
# Copy output into .env

# 3. Fund your buyer wallet
# Visit: https://faucet.circle.com

# 4. Run the demo (55 real onchain txs)
python agent_loop.py

# 5. Watch files generate:
#    - final_hackathon_submission.json (full report)
#    - onchain_proof.json (all tx hashes)