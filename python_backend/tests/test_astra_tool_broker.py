import os
import sys
import asyncio
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agents.astra_realtime_client import AstraRealtimeClient
from tools.spatial_grounding import SpatialGroundingEngine

class TestAstraToolBroker(unittest.TestCase):

    def setUp(self):
        self.client = AstraRealtimeClient()

    def test_tool_definitions_schema(self):
        tools = self.client.get_tool_definitions()
        self.assertIsInstance(tools, list)
        self.assertGreaterEqual(len(tools), 6)
        
        tool_names = [t["name"] for t in tools]
        self.assertIn("conduct_app_activity", tool_names)
        self.assertIn("send_message", tool_names)
        self.assertIn("spatial_click", tool_names)
        self.assertIn("spatial_type", tool_names)
        self.assertIn("desktop_os_action", tool_names)
        self.assertIn("browser_automation", tool_names)

    def test_spatial_grounding_coordinates(self):
        # 1. Test center screen
        px, py = SpatialGroundingEngine.normalized_to_pixel(500, 500)
        w, h = SpatialGroundingEngine.get_screen_resolution()
        self.assertEqual(px, w // 2)
        self.assertEqual(py, h // 2)

        # 2. Test bounds clamping
        px_min, py_min = SpatialGroundingEngine.normalized_to_pixel(-50, -100)
        self.assertEqual(px_min, 0)
        self.assertEqual(py_min, 0)

        px_max, py_max = SpatialGroundingEngine.normalized_to_pixel(1500, 2000)
        self.assertEqual(px_max, w)
        self.assertEqual(py_max, h)

    def test_execute_tools_async(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def run_tool_tests():
            # Test 1: Messaging tool execution
            res_msg = await self.client.execute_tool("send_message", {
                "platform": "whatsapp",
                "recipient": "Nish",
                "message": "hello from astra test"
            })
            self.assertTrue("WhatsApp" in res_msg or "sent" in res_msg.lower() or "opening" in res_msg.lower())

            # Test 2: App activity with installed app (Safari)
            res_app = await self.client.execute_tool("conduct_app_activity", {
                "app_name": "safari",
                "action": "search",
                "details": "quantum computing"
            })
            self.assertTrue("Safari" in res_app)

            # Test 3: App activity with uninstalled app (web fallback)
            res_missing = await self.client.execute_tool("conduct_app_activity", {
                "app_name": "UninstalledTestApp999",
                "action": "open",
                "details": "pricing"
            })
            self.assertTrue("not installed" in res_missing.lower() and "searching the web" in res_missing.lower())

            # Test 4: Spatial click simulation
            res_click = await self.client.execute_tool("spatial_click", {
                "norm_x": 500,
                "norm_y": 500
            })
            self.assertTrue("clicked" in res_click.lower() or "dispatched" in res_click.lower())

        loop.run_until_complete(run_tool_tests())
        loop.close()

if __name__ == "__main__":
    unittest.main()
