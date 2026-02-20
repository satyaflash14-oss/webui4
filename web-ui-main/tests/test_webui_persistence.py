import json
import os
import sys
import tempfile
from unittest.mock import MagicMock

# Create comprehensive mock for all heavy dependencies
mock_modules = [
    'gradio', 'gradio.components',
    'browser_use', 'browser_use.browser', 'browser_use.browser.browser',
    'browser_use.browser.context', 'browser_use.browser.chrome',
    'browser_use.agent', 'browser_use.agent.service',
    'playwright', 'playwright.async_api',
    'langchain_core', 'langchain_core.language_models',
    'langchain_core.language_models.chat_models',
    'pydantic',
    'src.browser.custom_browser', 'src.browser.custom_context',
    'src.controller.custom_controller',
    'src.agent.deep_research.deep_research_agent',
]
for mod in mock_modules:
    sys.modules[mod] = MagicMock()

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Now import just the persistence-related code we need to test
import logging
import asyncio
from typing import Optional, Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)


class WebuiManagerTestable:
    """Minimal testable version of WebuiManager with just persistence logic."""
    BU_STATE_FILE = "browser_use_state.json"

    def __init__(self, settings_save_dir: str = "./tmp/webui_settings"):
        self.settings_save_dir = settings_save_dir
        os.makedirs(self.settings_save_dir, exist_ok=True)

    def init_browser_use_agent(self) -> None:
        saved_state = self._load_bu_state()
        self.bu_chat_history: List[Dict[str, Optional[str]]] = saved_state.get("chat_history", [])
        self.bu_last_task: str = saved_state.get("last_task", "")

    def _get_bu_state_path(self) -> str:
        return os.path.join(self.settings_save_dir, self.BU_STATE_FILE)

    def _load_bu_state(self) -> Dict:
        state_path = self._get_bu_state_path()
        if not os.path.exists(state_path):
            return {}
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                return {}
        except Exception as e:
            logger.warning(f"Failed to load browser use state: {e}")
            return {}

    def save_bu_state(self) -> None:
        state_path = self._get_bu_state_path()
        tmp_path = state_path + ".tmp"
        state = {
            "chat_history": self.bu_chat_history,
            "last_task": self.bu_last_task,
        }
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, state_path)
        except Exception as e:
            logger.warning(f"Failed to save browser use state: {e}")


def test_save_reload_roundtrip():
    """Test that saved state can be reloaded correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        manager = WebuiManagerTestable(settings_save_dir=tmpdir)
        manager.init_browser_use_agent()

        manager.bu_chat_history = [
            {"role": "user", "content": "Test task"},
            {"role": "assistant", "content": "Test response"},
        ]
        manager.bu_last_task = "Test task"
        manager.save_bu_state()

        manager2 = WebuiManagerTestable(settings_save_dir=tmpdir)
        manager2.init_browser_use_agent()

        assert manager2.bu_chat_history == manager.bu_chat_history
        assert manager2.bu_last_task == "Test task"


def test_corrupt_json_fallback():
    """Test that corrupt JSON falls back to empty state without crashing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        state_path = os.path.join(tmpdir, WebuiManagerTestable.BU_STATE_FILE)
        with open(state_path, "w") as f:
            f.write("{invalid json content")

        manager = WebuiManagerTestable(settings_save_dir=tmpdir)
        manager.init_browser_use_agent()

        assert manager.bu_chat_history == []
        assert manager.bu_last_task == ""


def test_real_webui_manager_loads_state():
    """Integration test: real WebuiManager.init_browser_use_agent() loads persisted state."""
    with tempfile.TemporaryDirectory() as tmpdir:
        state_path = os.path.join(tmpdir, "browser_use_state.json")
        test_state = {
            "chat_history": [
                {"role": "user", "content": "Search for pandas documentation"},
                {"role": "assistant", "content": "Opening browser..."},
            ],
            "last_task": "Search for pandas documentation",
        }
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump(test_state, f)

        # Import and use the real WebuiManager (mocked deps don't affect persistence logic)
        from src.webui.webui_manager import WebuiManager

        manager = WebuiManager(settings_save_dir=tmpdir)
        manager.init_browser_use_agent()

        assert manager.bu_chat_history == test_state["chat_history"]
        assert manager.bu_last_task == test_state["last_task"]


if __name__ == "__main__":
    test_save_reload_roundtrip()
    print("test_save_reload_roundtrip: PASSED")
    test_corrupt_json_fallback()
    print("test_corrupt_json_fallback: PASSED")
    test_real_webui_manager_loads_state()
    print("test_real_webui_manager_loads_state: PASSED")
