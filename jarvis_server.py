"""
WebSocket server that bridges Jarvis and the browser UI
"""
from circle_wallet import get_balance, send_usdc, get_tx_status
import asyncio
import websockets
import json
import threading
import webbrowser
import os
import time

clients = set()
loop = None

async def handle_command(user_input):
    """Process commands and return response."""
    text = user_input.lower().strip()

    if "wallet balance" in text:
        data = get_balance()
        tokens = data.get("data", {}).get("tokenBalances", [])
        if tokens:
            reply = "💰 Jarvis Wallet:\n" + "\n".join(
                [f"  {t['token']['symbol']}: {t['amount']}" for t in tokens]
            )
        else:
            reply = "No token balances found."
        return reply

    if "send usdc" in text:
        try:
            parts = text.split()
            usdc_idx = parts.index("usdc")
            amount = parts[usdc_idx - 1]
            address = parts[-1]
            result = send_usdc(address, amount)
            tx_id = result.get("data", {}).get("id", "unknown")
            return f"✅ Transaction submitted! TX ID: {tx_id}"
        except Exception as e:
            return f"❌ Send failed: {str(e)}"

    return None  # Not a wallet command, let Jarvis handle normally

async def handler(websocket):
    clients.add(websocket)
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                user_input = data.get("message", "")
                text = user_input.lower().strip()

                if "wallet balance" in text:
                    bal = get_balance()
                    tokens = bal.get("data", {}).get("tokenBalances", [])
                    reply = "💰 Jarvis Wallet:\n" + "\n".join(
                        [f"  {t['token']['symbol']}: {t['amount']}" for t in tokens]
                    )
                    await websocket.send(json.dumps({"type": "response", "message": reply}))

                elif "send usdc" in text:
                    parts = text.split()
                    idx = parts.index("usdc")
                    amount = parts[idx - 1]
                    address = parts[-1]
                    result = send_usdc(address, amount)
                    tx_id = result.get("data", {}).get("id", "unknown")
                    await websocket.send(json.dumps({"type": "response", "message": f"✅ Sent! TX: {tx_id}"}))

                else:
                    # your existing Jarvis logic here
                    await websocket.send(json.dumps({"type": "response", "message": f"Jarvis: {user_input}"}))

            except Exception as e:
                await websocket.send(json.dumps({"type": "error", "message": str(e)}))
    finally:
        clients.discard(websocket)
async def start_server():
    async with websockets.serve(handler, "localhost", 8765):
        await asyncio.Future()

def run_server():
    global loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(start_server())
    except Exception as e:
        print(f"Server Error: {e}")

def broadcast(data: dict):
    if not clients or loop is None:
        return
    message = json.dumps(data)
    for client in list(clients):
        try:
            asyncio.run_coroutine_threadsafe(client.send(message), loop)
        except Exception:
            pass

def start_ui_server():
    """Start server and open browser."""
    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1)
    file_path = os.path.abspath("jarvis_dashboard.html")
    if os.path.exists(file_path):
        print(f"🚀 Launching UI: {file_path}")
        webbrowser.open(f"file://{file_path}")
    else:
        print("❌ ERROR: jarvis_dashboard.html not found!")
        