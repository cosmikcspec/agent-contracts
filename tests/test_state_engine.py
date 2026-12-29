"""
Tests for Pillar B: MechanicsEngine (Shared State Management).
"""
import pytest
from agent_contracts import MechanicsEngine


class TestChannelManagement:
    """Test channel creation, updates, and retrieval."""

    def test_set_and_get_channel(self, state_engine):
        """Setting a channel should make it retrievable."""
        state_engine.set_channel("task", {"id": "123", "objective": "test"})
        
        channel = state_engine.get_channel("task")
        assert channel is not None
        assert channel.value["id"] == "123"

    def test_update_existing_channel(self, state_engine):
        """Updating an existing channel should preserve the name and update the value."""
        state_engine.set_channel("counter", 1)
        state_engine.set_channel("counter", 2)
        
        channel = state_engine.get_channel("counter")
        assert channel.value == 2

    def test_get_nonexistent_channel_returns_none(self, state_engine):
        """Getting a channel that doesn't exist should return None."""
        assert state_engine.get_channel("nonexistent") is None


class TestTTLInvalidation:
    """Test that channels with TTL are auto-invalidated."""

    def test_channel_without_ttl_persists(self, state_engine):
        """A channel without TTL should survive step increments."""
        state_engine.set_channel("persistent", "value")
        
        state_engine.increment_step()
        state_engine.increment_step()
        state_engine.increment_step()
        
        assert state_engine.get_channel("persistent") is not None

    def test_channel_with_ttl_expires(self, state_engine):
        """A channel with TTL should expire after the specified number of steps."""
        state_engine.set_channel("ephemeral", "value", ttl_steps=2)
        
        # Created at step 1, TTL=2, so should expire at step 3
        state_engine.increment_step()  # step 2
        assert state_engine.get_channel("ephemeral") is not None
        
        state_engine.increment_step()  # step 3 - should expire
        assert state_engine.get_channel("ephemeral") is None


class TestAnchorSerialization:
    """Test deterministic serialization for KV-cache sharing."""

    def test_anchor_is_deterministic(self, state_engine):
        """The same state should always produce the same anchor string."""
        state_engine.set_channel("task", "test")
        state_engine.set_channel("data", [1, 2, 3])
        
        anchor1 = state_engine.serialize_anchor()
        anchor2 = state_engine.serialize_anchor()
        
        assert anchor1 == anchor2

    def test_anchor_channels_are_sorted(self, state_engine):
        """Channels should be sorted alphabetically for deterministic output."""
        state_engine.set_channel("zebra", "z")
        state_engine.set_channel("alpha", "a")
        state_engine.set_channel("middle", "m")
        
        anchor = state_engine.serialize_anchor()
        
        # 'alpha' should appear before 'middle', which should appear before 'zebra'
        assert anchor.index("alpha") < anchor.index("middle")
        assert anchor.index("middle") < anchor.index("zebra")

    def test_anchor_contains_system_header(self, state_engine):
        """The anchor should include the system header marker."""
        anchor = state_engine.serialize_anchor()
        assert "SYSTEM ANCHOR" in anchor


class TestDriftDetection:
    """Test drift warning generation."""

    def test_drift_warning_when_constraint_not_mentioned(self, state_engine):
        """A drift-sensitive channel should trigger a warning if not in recent text."""
        state_engine.set_channel(
            "constraints",
            ["Output must be JSON"],
            drift_detection=True
        )
        
        warnings = state_engine.get_drift_warnings("some unrelated text")
        assert len(warnings) > 0

    def test_no_drift_warning_when_constraint_mentioned(self, state_engine):
        """No warning should be generated if the constraint appears in recent text."""
        state_engine.set_channel(
            "constraints",
            ["Output must be JSON"],
            drift_detection=True
        )
        
        warnings = state_engine.get_drift_warnings("remember: output must be JSON please")
        assert len(warnings) == 0