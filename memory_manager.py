"""
Jarvis Premium - Memory Management
"""
import json
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

# Try to import config, fallback to defaults
try:
    from config import Config
    MEMORY_FILE = Config.Memory.FILE_PATH
    MEMORY_ENABLED = Config.Memory.ENABLED
    MAX_ENTRIES = Config.Memory.MAX_ENTRIES
except:
    MEMORY_FILE = "data/jarvis_memory.json"
    MEMORY_ENABLED = True
    MAX_ENTRIES = 100

# Try to import logger, fallback to print
try:
    from logger import info, error
except:
    def info(msg):
        print(f"[INFO] {msg}")
    def error(msg):
        print(f"[ERROR] {msg}")

class MemoryManager:
    """Persistent conversation memory"""
    
    def __init__(self):
        self.file_path = Path(MEMORY_FILE)
        self.entries: List[Dict[str, Any]] = []
        self.max_entries = MAX_ENTRIES
        self.enabled = MEMORY_ENABLED
        self._load()
    
    def _load(self):
        """Load memory from file"""
        if not self.enabled:
            return
        
        try:
            self.file_path.parent.mkdir(exist_ok=True, parents=True)
            if self.file_path.exists():
                with open(self.file_path, 'r', encoding='utf-8') as f:
                    self.entries = json.load(f)
                info(f"📂 Loaded {len(self.entries)} memory entries")
            else:
                info("📂 Created new memory file")
        except Exception as e:
            error(f"Failed to load memory: {e}")
            self.entries = []
    
    def _save(self):
        """Save memory to file"""
        if not self.enabled:
            return
        
        try:
            self.file_path.parent.mkdir(exist_ok=True, parents=True)
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(self.entries, f, indent=2, ensure_ascii=False)
        except Exception as e:
            error(f"Failed to save memory: {e}")
    
    def add_user(self, text: str):
        """Add user message to memory"""
        if not self.enabled:
            return
        
        self.entries.append({
            "role": "user",
            "content": text,
            "timestamp": datetime.now().isoformat()
        })
        self._trim()
        self._save()
    
    def add_assistant(self, text: str, skill: str = None, action: str = None):
        """Add assistant response to memory"""
        if not self.enabled:
            return
        
        entry = {
            "role": "assistant",
            "content": text,
            "timestamp": datetime.now().isoformat()
        }
        if skill:
            entry["skill"] = skill
        if action:
            entry["action"] = action
        self.entries.append(entry)
        self._trim()
        self._save()
    
    def _trim(self):
        """Keep only recent entries"""
        if len(self.entries) > self.max_entries:
            self.entries = self.entries[-self.max_entries:]
    
    def get_recent(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent conversation entries"""
        return self.entries[-limit:]
    
    def get_stats(self) -> Dict[str, int]:
        """Get memory statistics"""
        return {
            "total_entries": len(self.entries),
            "user_messages": sum(1 for e in self.entries if e["role"] == "user"),
            "assistant_messages": sum(1 for e in self.entries if e["role"] == "assistant"),
            "skills_used": sum(1 for e in self.entries if e.get("skill"))
        }
    
    def clear(self):
        """Clear all memory"""
        self.entries = []
        self._save()
        info("🗑️ Memory cleared")
    
    def shutdown(self):
        """Final save before shutdown"""
        self._save()
        info("💾 Memory saved")

# Global instance
memory = MemoryManager()
