"""
Deterministic context pruning and prompt compilation.
Ensures KV-cache prefix alignment and aggressive token reduction.
"""
from typing import List, Dict, Any
import json

from ..orchestration.state_engine import MechanicsEngine


class DeterministicPruner:
    """
    Compiles prompts using the 'Anchor & Delta' pattern.
    1. Anchor: Byte-for-byte consistent state (triggers native KV-cache sharing).
    2. Delta: Only the immediate, unpruned history (max 2 turns).
    3. Drift Hooks: Deterministically re-injects forgotten constraints.
    """
    
    def __init__(self, max_delta_turns: int = 2):
        self.max_delta_turns = max_delta_turns

    def compile_prompt(
        self, 
        engine: MechanicsEngine, 
        system_prompt: str, 
        input_data: Dict[str, Any], 
        output_contract: str,
        recent_history: List[Dict[str, str]] = None
    ) -> str:
        """
        Compiles a resource-optimized, drift-resistant prompt.
        """
        if recent_history is None:
            recent_history = []

        # 1. THE ANCHOR (Byte-for-byte consistent for KV-cache sharing)
        prompt = "[SYSTEM]\n"
        prompt += f"{system_prompt}\n\n"
        prompt += engine.serialize_anchor()
        prompt += "\n"

        # 2. THE DELTA (Immediate context only, aggressively pruned)
        if recent_history:
            prompt += "[IMMEDIATE CONTEXT]\n"
            # Keep only the last N turns to prevent VRAM bloat
            delta_turns = recent_history[-self.max_delta_turns:]
            for turn in delta_turns:
                role = turn.get("role", "unknown").upper()
                content = turn.get("content", "")
                
                # Aggressive pruning rule: Truncate massive stdout blocks
                if len(content) > 500:
                    content = content[:200] + "\n... [TRUNCATED: 500+ chars pruned by harness] ...\n" + content[-200:]
                
                prompt += f"{role}: {content}\n"
            prompt += "\n"

        # 3. DRIFT DETECTION HOOK
        # Check if critical constraints have been mentioned recently
        constraints_channel = engine.get_channel("constraints")
        if constraints_channel and constraints_channel.drift_detection:
            constraints = constraints_channel.value
            recent_text = " ".join(t.get("content", "").lower() for t in recent_history[-3:])
            
            for constraint in constraints:
                if constraint.lower() not in recent_text:
                    prompt += f"⚠️ CRITICAL DRIFT WARNING: You MUST {constraint.lower()}\n"

        # 4. THE CONTRACT (Strict formatting instruction)
        prompt += f"[OUTPUT CONTRACT]\n"
        prompt += f"You MUST output ONLY valid JSON matching this exact schema, with no markdown formatting or conversational text:\n"
        prompt += f"{output_contract}\n"
        
        # 5. THE INPUT
        prompt += f"\n[INPUT DATA]\n"
        prompt += json.dumps(input_data, indent=2)

        return prompt