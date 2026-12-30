"""
State management for multi-agent orchestration.
Provides a channel-based system for tracking shared state across subagents.
"""
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from datetime import datetime
import json


class StateChannel(BaseModel):
    """A typed slot in the shared state with optional lifecycle rules."""
    name: str
    value: Any
    ttl_steps: Optional[int] = None  # Auto-invalidate after N steps
    drift_detection: bool = False  # If True, inject into prompt if not mentioned recently
    protected: bool = False
    created_step: int = Field(default=1)
    last_updated: str = Field(default_factory=lambda: datetime.now().isoformat())

    def should_invalidate(self, current_step: int) -> bool:
        """Check if this channel has exceeded its TTL."""
        if self.ttl_steps is None:
            return False
        return (current_step - self.created_step) >= self.ttl_steps


class MechanicsEngine:
    """
    Core state management engine.
    Handles channel lifecycle, serialization, and drift detection.
    """
    
    def __init__(self):
        self.channels: Dict[str, StateChannel] = {}
        self.current_step: int = 1
    
    def set_channel(
        self, 
        name: str, 
        value: Any, 
        ttl_steps: Optional[int] = None,
        drift_detection: bool = False,
        protected: bool = False
    ):
        """Add or update a channel."""
        if name in self.channels:
            # Update existing channel
            self.channels[name].value = value
            self.channels[name].last_updated = datetime.now().isoformat()
            self.channels[name].protected = protected
        else:
            # Create new channel
            self.channels[name] = StateChannel(
                name=name,
                value=value,
                ttl_steps=ttl_steps,
                drift_detection=drift_detection,
                protected=protected,
                created_step=self.current_step
            )
    
    def get_channel(self, name: str) -> Optional[StateChannel]:
        """Get a channel by name."""
        return self.channels.get(name)
    
    def increment_step(self):
        """Move to the next step and invalidate expired channels."""
        self.current_step += 1
        self._invalidate_expired()
    
    def _invalidate_expired(self):
        """Remove channels that have exceeded their TTL."""
        expired = [
            name for name, channel in self.channels.items()
            if channel.should_invalidate(self.current_step)
        ]
        for name in expired:
            del self.channels[name]
    
    def serialize_anchor(self) -> str:
        """
        Deterministically serialize all channels into a prompt block.
        This is byte-for-byte consistent for KV-cache sharing.
        """
        self._invalidate_expired()
        
        anchor = "[SYSTEM ANCHOR - SINGLE SOURCE OF TRUTH]\n"
        anchor += f"Current Step: {self.current_step}\n\n"
        
        # Sort channels for deterministic ordering (critical for KV-cache)
        for name in sorted(self.channels.keys()):
            channel = self.channels[name]
            value_str = json.dumps(channel.value, indent=2) if isinstance(channel.value, (dict, list)) else str(channel.value)
            anchor += f"{name}: {value_str}\n"
        
        return anchor
    
    def get_drift_warnings(self, recent_text: str) -> List[str]:
        """
        Check if drift-sensitive channels haven't been mentioned recently.
        Returns list of warnings to inject into the prompt.
        """
        warnings = []
        recent_lower = recent_text.lower()
        
        for name, channel in self.channels.items():
            if channel.drift_detection:
                # 1. Check if the channel name appears in recent text
                if name.lower() in recent_lower:
                    continue
                
                # 2. Check if the channel value appears in recent text
                if isinstance(channel.value, list):
                    # For lists, check if ANY item is mentioned in the text
                    if any(str(item).lower() in recent_lower for item in channel.value):
                        continue
                else:
                    # For strings/ints, check direct inclusion
                    if str(channel.value).lower() in recent_lower:
                        continue
                
                # If neither name nor value is found, trigger warning
                warnings.append(f"⚠️ DRIFT WARNING: {name} = {channel.value}")
        
        return warnings