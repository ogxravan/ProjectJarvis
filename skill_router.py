"""
Skill Router - Routes LLM output to appropriate skill modules
"""
import json
import importlib
import logging
from typing import Any, Dict, Optional

# Setup logging
log = logging.getLogger("SkillRouter")
log.setLevel(logging.INFO)

if not log.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    log.addHandler(handler)


class SkillRouter:
    """Routes LLM output to skill modules or returns chat responses."""
    
    def __init__(self, skills_pkg: str = "skills"):
        self.skills_pkg = skills_pkg
        self._module_cache: Dict[str, Any] = {}
    
    def route(self, llm_output: str) -> Dict[str, Any]:
        """
        Decide whether we are in "talking" mode or must invoke a skill.
        Returns a SkillResult dict.
        """
        # Try to interpret as structured skill call
        payload = self._extract_json(llm_output)
        
        if payload and isinstance(payload, dict) and payload.get("type") == "skill":
            return self._dispatch_skill(payload)
        
        # Fallback – treat as normal chat
        return {
            "type": "chat",
            "content": llm_output.strip(),
            "skill": None,
            "action": None,
            "payload": None,
            "error": None,
        }
    
    def _extract_json(self, llm_output: str) -> Optional[Dict[str, Any]]:
        """Extract JSON from LLM output safely."""
        text = llm_output.strip()
        
        # If the model emitted a code-block, strip it.
        if text.startswith("```json"):
            text = text.removeprefix("```json").removesuffix("```").strip()
        elif text.startswith("```"):
            text = text.removeprefix("```").removesuffix("```").strip()
        
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            log.debug("Failed JSON parse: %s | Error: %s", text[:100], e)
            return None
    
    def _dispatch_skill(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Load skill module and execute requested function."""
        skill_name = payload.get("skill")
        action = payload.get("action")
        params = payload.get("params", {})
        
        if not skill_name or not action:
            return self._error_result(
                "I'm not sure what you asked me to do.",
                skill_name, action, params,
                "Missing skill or action fields"
            )
        
        try:
            module = self._load_skill_module(skill_name)
        except ModuleNotFoundError as e:
            log.error("Skill module not found: %s", skill_name)
            return self._error_result(
                f"Skill '{skill_name}' not found.",
                skill_name, action, params,
                str(e)
            )
        except Exception as e:
            log.exception("Failed loading skill: %s", skill_name)
            return self._error_result(
                f"Failed loading skill '{skill_name}': {e}",
                skill_name, action, params,
                str(e)
            )
        
        # Resolve function
        func = getattr(module, action, None) or getattr(module, f"run_{action}", None)
        
        if not callable(func):
            return self._error_result(
                f"Skill '{skill_name}' has no callable '{action}'.",
                skill_name, action, params,
                "Function not found"
            )
        
        try:
            skill_response = func(**params) if isinstance(params, dict) else func(params)
            
            if isinstance(skill_response, dict):
                friendly = skill_response.get("message", json.dumps(skill_response))
            else:
                friendly = str(skill_response)
            
            return {
                "type": "skill",
                "content": friendly,
                "skill": skill_name,
                "action": action,
                "payload": params,
                "error": None,
            }
        
        except Exception as e:
            log.exception("Skill execution error: %s.%s", skill_name, action)
            return self._error_result(
                f"Error executing {skill_name}.{action}: {e}",
                skill_name, action, params,
                str(e)
            )
    
    def _load_skill_module(self, name: str) -> Any:
        """Import skills.<name> only once per process."""
        if name in self._module_cache:
            return self._module_cache[name]
        
        full_name = f"{self.skills_pkg}.{name}"
        module = importlib.import_module(full_name)
        self._module_cache[name] = module
        return module
    
    @staticmethod
    def _error_result(msg: str, skill: Optional[str], action: Optional[str], 
                      params: Optional[Dict], error: str) -> Dict[str, Any]:
        """Build a unified error result."""
        return {
            "type": "chat",
            "content": msg,
            "skill": skill,
            "action": action,
            "payload": params,
            "error": error,
        }


# Global instance
router = SkillRouter()
