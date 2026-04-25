"""
Gemini-powered reasoning agent with Function Calling.
"""
import os
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

PAYMENT_FUNCTIONS = [
    {
        "name": "pay_agent_for_data",
        "description": "Pay an AI agent in USDC nanopayment on Arc to get premium data.",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_type": {
                    "type": "string",
                    "enum": ["news", "market_data", "crypto_prices", "ai_compute"],
                    "description": "Type of data service needed"
                },
                "query": {
                    "type": "string",
                    "description": "Specific query or topic"
                }
            },
            "required": ["agent_type", "query"]
        }
    },
    {
        "name": "check_wallet_balance",
        "description": "Check Jarvis's USDC balance on Arc",
        "parameters": {"type": "object", "properties": {}}
    },
]


class GeminiAgent:
    def __init__(self):
        if not client:
            raise ValueError("GEMINI_API_KEY not configured")
        self.model = "gemini-2.0-flash-exp"
        self.system_instruction = (
            "You are Jarvis, an autonomous AI agent with a Circle wallet on Arc L1. "
            "You can pay other AI agents $0.001 USDC nanopayments for premium data. "
            "When users ask for real-time info, use pay_agent_for_data. "
            "Be concise - respond in 1-2 sentences."
        )

    def reason_and_act(self, user_input: str, execute_fn) -> dict:
        tools = [types.Tool(function_declarations=PAYMENT_FUNCTIONS)]
        config = types.GenerateContentConfig(
            system_instruction=self.system_instruction,
            tools=tools,
            temperature=0.7,
        )
        
        try:
            response = client.models.generate_content(
                model=self.model,
                contents=user_input,
                config=config,
            )
        except Exception as e:
            return {"reply": f"Gemini error: {e}", "actions": []}
        
        actions_taken = []
        final_text = ""
        
        candidate = response.candidates[0]
        parts = candidate.content.parts if candidate.content else []
        
        for part in parts:
            if hasattr(part, "function_call") and part.function_call:
                fn_name = part.function_call.name
                fn_args = dict(part.function_call.args) if part.function_call.args else {}
                
                result = execute_fn(fn_name, fn_args)
                actions_taken.append({
                    "function": fn_name,
                    "args": fn_args,
                    "result_summary": (
                        result.get("status") if isinstance(result, dict) else "done"
                    ),
                })
                
                # Follow-up call for natural language response
                try:
                    followup = client.models.generate_content(
                        model=self.model,
                        contents=[
                            types.Content(
                                role="user",
                                parts=[types.Part.from_text(text=user_input)]
                            ),
                            candidate.content,
                            types.Content(
                                role="user",
                                parts=[types.Part.from_function_response(
                                    name=fn_name,
                                    response={"result": str(result)[:500]}
                                )]
                            ),
                        ],
                        config=config,
                    )
                    final_text = followup.text or "Done."
                except Exception:
                    final_text = "Payment executed successfully."
            
            elif hasattr(part, "text") and part.text:
                final_text = part.text
        
        return {
            "reply": final_text or "Acknowledged.",
            "actions": actions_taken,
        }