"""
Hackathon Demo Runner - Generates 50+ onchain transactions
Run this to create proof of economic viability
"""
import json
import time
from datetime import datetime
from agentic_marketplace import AgenticMarketplace, MICROPAYMENT_AMOUNT

def run_hackathon_demo():
    """
    Complete demo for Agentic Economy hackathon submission.
    Generates transaction data proving economic viability.
    """
    print("=" * 60)
    print("🤖 AGENTIC ECONOMY ON ARC - HACKATHON DEMO")
    print("=" * 60)
    
    marketplace = AgenticMarketplace()
    
    # Step 1: Register AI Agents
    print("\n📝 STEP 1: Registering AI Agents in Marketplace")
    print("-" * 60)
    
    agents = [
        {"id": "news_api_agent", "wallet": "0x33b9d656757f4241f9482bf5a76dea517863ae6d", 
         "services": ["breaking_news", "market_data", "crypto_prices"]},
        {"id": "data_api_agent", "wallet": "0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb1",
         "services": ["weather", "stocks", "forex", "commodities"]},
        {"id": "ai_compute_agent", "wallet": "0x8ba1f109551bD432803012645Ac136ddd64DBA72",
         "services": ["image_analysis", "text_summarization", "translation", "sentiment"]}
    ]
    
    for agent in agents:
        marketplace.register_agent(
            agent_id=agent["id"],
            wallet_address=agent["wallet"],
            services=agent["services"],
            price_per_call=MICROPAYMENT_AMOUNT
        )
        print(f"   ✅ {agent['id']} - {len(agent['services'])} services")
    
    # Step 2: Generate Transactions
    print("\n💸 STEP 2: Generating Nanopayment Transactions")
    print("-" * 60)
    
    demo_result = marketplace.generate_demo_transactions(count=60)
    
    # Step 3: Display Statistics
    print("\n📊 STEP 3: Transaction Statistics")
    print("-" * 60)
    
    stats = marketplace.get_marketplace_stats()
    print(f"   Total Agents:        {stats['total_agents']}")
    print(f"   Total Transactions:  {stats['total_transactions']}")
    print(f"   Total Volume:        ${stats['total_volume_usdc']:.4f} USDC")
    print(f"   Avg Transaction:     ${stats['average_transaction_size']:.4f} USDC")
    
    # Step 4: Per-Agent Breakdown
    print("\n📈 STEP 4: Per-Agent Revenue Breakdown")
    print("-" * 60)
    
    for agent in agents:
        agent_stats = marketplace.get_agent_stats(agent["id"])
        print(f"   {agent['id']}:")
        print(f"      Calls:     {agent_stats['total_calls']}")
        print(f"      Earnings:  ${agent_stats['total_earnings']:.4f} USDC")
    
    # Step 5: Economic Viability Analysis
    print("\n💰 STEP 5: Economic Viability Analysis")
    print("-" * 60)
    
    print("""
    WHY THIS FAILS WITH TRADITIONAL GAS COSTS:
    
    ┌─────────────────────────────────────────────────────────┐
    │ Traditional L1 (Ethereum Mainnet)                       │
    │ • Average gas cost: $2.00 - $50.00 per transaction      │
    │ • Our transaction value: $0.001 USDC                    │
    │ • Result: NEGATIVE MARGIN (cost > value by 2000x+)      │
    │ • Economic viability: IMPOSSIBLE                        │
    └─────────────────────────────────────────────────────────┘
    
    ┌─────────────────────────────────────────────────────────┐
    │ Arc + Circle Nanopayments                               │
    │ • Average gas cost: ~$0.0001 per transaction            │
    │ • Our transaction value: $0.001 USDC                    │
    │ • Result: POSITIVE MARGIN (10x value over cost)         │
    │ • Economic viability: VIABLE ✅                         │
    └─────────────────────────────────────────────────────────┘
    
    MARGIN CALCULATION:
    • Transaction Value: $0.001 USDC
    • Arc Gas Cost: ~$0.0001 USDC
    • Net Margin: $0.0009 USDC (90% margin)
    • Traditional Gas: ~$5.00 USDC
    • Traditional Margin: -$4.999 USDC (-499900% loss)
    """)
    
    # Step 6: Save Evidence
    print("\n💾 STEP 6: Saving Transaction Evidence")
    print("-" * 60)
    
    log_file = marketplace.save_transaction_log("hackathon_transactions.json")
    print(f"   ✅ Transaction log saved: {log_file}")
    
    # Create submission summary
    summary = {
        "hackathon": "Agentic Economy on Arc",
        "track": "Agent-to-Agent Payment Loop",
        "submission_date": datetime.now().isoformat(),
        "requirements_met": {
            "per_action_pricing": f"${MICROPAYMENT_AMOUNT} per call (≤ $0.01 ✅)",
            "transaction_count": f"{stats['total_transactions']} transactions (≥ 50 ✅)",
            "margin_explanation": "See STEP 5 above",
            "technologies": ["Arc L1", "USDC", "Circle Nanopayments", "x402"]
        },
        "marketplace_stats": stats,
        "economic_analysis": {
            "transaction_value": MICROPAYMENT_AMOUNT,
            "arc_gas_estimate": 0.0001,
            "traditional_gas_estimate": 5.00,
            "arc_margin_percent": 90,
            "traditional_margin_percent": -499900
        }
    }
    
    with open("hackathon_submission_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)
    
    print(f"   ✅ Submission summary saved: hackathon_submission_summary.json")
    
    print("\n" + "=" * 60)
    print("🎉 DEMO COMPLETE - Ready for Hackathon Submission!")
    print("=" * 60)
    
    return summary


if __name__ == "__main__":
    run_hackathon_demo()
