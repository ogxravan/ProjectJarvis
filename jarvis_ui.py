"""
Jarvis Premium - Visual Dashboard
Animated UI like the demo reels
"""

import tkinter as tk
from tkinter import ttk
import threading
import queue
import numpy as np
from datetime import datetime
from typing import Optional

class JarvisUI:
    """Premium visual dashboard with animated waveform"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🤖 Jarvis AI Assistant")
        self.root.geometry("500x400")
        self.root.configure(bg='#0a0a0a')
        self.root.resizable(False, False)
        
        # State
        self.status = "ready"
        self.current_text = "Say 'Jarvis' to wake"
        self.message_queue = queue.Queue()
        self.wave_phase = 0
        
        # Colors
        self.colors = {
            "bg": "#0a0a0a",
            "primary": "#00ff88",
            "secondary": "#00cc66",
            "text": "#ffffff",
            "muted": "#666666",
            "error": "#ff4444",
            "success": "#00ff88"
        }
        
        self._setup_ui()
        self._start_animation()
    
    def _setup_ui(self):
        """Setup UI components"""
        # Title
        title = tk.Label(
            self.root,
            text="JARVIS",
            font=("Arial", 24, "bold"),
            bg=self.colors["bg"],
            fg=self.colors["primary"]
        )
        title.pack(pady=15)
        
        # Status indicator
        self.status_frame = tk.Frame(self.root, bg=self.colors["bg"], width=100, height=100)
        self.status_frame.pack(pady=10)
        self.status_frame.pack_propagate(False)
        
        self.status_circle = tk.Canvas(
            self.status_frame, width=100, height=100,
            bg=self.colors["bg"], highlightthickness=0
        )
        self.status_circle.pack()
        self._draw_status_circle("ready")
        
        # Waveform canvas
        self.wave_canvas = tk.Canvas(
            self.root, width=400, height=120,
            bg="#1a1a1a", highlightthickness=0
        )
        self.wave_canvas.pack(pady=20)
        
        # Status text
        self.status_var = tk.StringVar(value="🟢 Ready")
        status_label = tk.Label(
            self.root, textvariable=self.status_var,
            font=("Arial", 14), bg=self.colors["bg"],
            fg=self.colors["text"]
        )
        status_label.pack(pady=5)
        
        # Conversation text
        self.text_var = tk.StringVar(value=self.current_text)
        self.text_label = tk.Label(
            self.root, textvariable=self.text_var,
            font=("Arial", 12), bg=self.colors["bg"],
            fg=self.colors["text"], wraplength=450, justify="center"
        )
        self.text_label.pack(pady=20, padx=20)
        
        # Metrics
        self.metrics_var = tk.StringVar(value="")
        metrics_label = tk.Label(
            self.root, textvariable=self.metrics_var,
            font=("Arial", 10), bg=self.colors["bg"],
            fg=self.colors["muted"]
        )
        metrics_label.pack(pady=10)
        
        # Process queue periodically
        self.root.after(100, self._process_queue)
    
    def _draw_status_circle(self, status: str):
        """Draw status indicator circle"""
        self.status_circle.delete("all")
        
        colors = {
            "ready": "#00ff88",
            "listening": "#0088ff",
            "speaking": "#ff8800",
            "processing": "#8800ff",
            "error": "#ff4444"
        }
        
        color = colors.get(status, "#ffffff")
        
        for i in range(3):
            size = 50 - (i * 12)
            self.status_circle.create_oval(
                25 - size/2, 25 - size/2,
                25 + size/2, 25 + size/2,
                fill=color
            )
    
    def _start_animation(self):
        """Start waveform animation"""
        self._animate_waveform()
    
    def _animate_waveform(self):
        """Animate waveform based on status"""
        self.wave_canvas.delete("all")
        
        width = 400
        height = 120
        center_y = height / 2
        
        if self.status == "speaking":
            amplitude = 30
            frequency = 0.3
        elif self.status == "listening":
            amplitude = 15
            frequency = 0.2
        else:
            amplitude = 5
            frequency = 0.1
        
        points = []
        for x in range(0, width, 5):
            y = center_y + np.sin(x * frequency + self.wave_phase) * amplitude
            y += np.sin(x * frequency * 2 + self.wave_phase) * (amplitude / 2)
            points.extend([x, y])
        
        self.wave_canvas.create_line(points, fill=self.colors["primary"], width=2, smooth=True)
        
        self.wave_phase += 0.15
        self.root.after(50, self._animate_waveform)
    
    def _process_queue(self):
        """Process UI updates from queue"""
        try:
            while True:
                msg_type, data = self.message_queue.get_nowait()
                
                if msg_type == "status":
                    self.status = data
                    icons = {"ready": "🟢", "listening": "🔵", "speaking": "🟠", "processing": "🟣"}
                    self.status_var.set(f"{icons.get(data, '⚪')} {data.title()}")
                    self._draw_status_circle(data)
                
                elif msg_type == "text":
                    self.text_var.set(data)
                
                elif msg_type == "metrics":
                    self.metrics_var.set(data)
                
        except queue.Empty:
            pass
        
        self.root.after(100, self._process_queue)
    
    def set_status(self, status: str):
        """Thread-safe status update"""
        self.message_queue.put(("status", status))
    
    def set_text(self, text: str):
        """Thread-safe text update"""
        self.message_queue.put(("text", text))
    
    def set_metrics(self, metrics: str):
        """Thread-safe metrics update"""
        self.message_queue.put(("metrics", metrics))
    
    def run(self):
        """Start UI main loop"""
        self.root.mainloop()
    
    def shutdown(self):
        """Graceful UI shutdown"""
        self.root.quit()
        self.root.destroy()

# =============================================================================
# UI INTEGRATION
# =============================================================================
class UIIntegration:
    """Integrates UI with Jarvis main system"""
    
    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self.ui: Optional[JarvisUI] = None
        self.ui_thread: Optional[threading.Thread] = None
    
    def start(self):
        """Start UI in separate thread"""
        if not self.enabled:
            return
        
        self.ui = JarvisUI()
        self.ui_thread = threading.Thread(target=self.ui.run, daemon=True)
        self.ui_thread.start()
    
    def set_status(self, status: str):
        if self.enabled and self.ui:
            self.ui.set_status(status)
    
    def set_text(self, text: str):
        if self.enabled and self.ui:
            self.ui.set_text(text)
    
    def set_metrics(self, metrics: str):
        if self.enabled and self.ui:
            self.ui.set_metrics(metrics)
    
    def shutdown(self):
        if self.enabled and self.ui:
            self.ui.shutdown()

# Global UI instance
ui = UIIntegration()
