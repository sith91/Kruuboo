import os
import sys
import asyncio

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from plugins.browser_agent import BrowserAgent
from plugins.desktop_agent import DesktopAgent
from agents.intent_parser import IntentParser

def test_desktop_agent():
    print("\n--- 1. Testing DesktopAgent ---")
    agent = DesktopAgent()
    
    # 1. List active windows
    windows_res = agent.execute("list_open_windows", {})
    print(f"Windows Output:\n{windows_res}\n")
    assert "Active Applications" in windows_res or "Running processes" in windows_res

    # 2. Test directory organize simulation
    test_src = "workspace/test_downloads"
    test_dst = "workspace/test_organized"
    os.makedirs(test_src, exist_ok=True)
    with open(os.path.join(test_src, "test_file.txt"), "w") as f:
        f.write("test content")
        
    org_res = agent.execute("organize_directory", {
        "source_dir": test_src,
        "target_dir": test_dst,
        "pattern": "*.txt"
    })
    print(f"Organize Output: {org_res}")
    assert "Successfully moved" in org_res
    
    # Clean up test directories
    import shutil
    shutil.rmtree(test_src, ignore_errors=True)
    shutil.rmtree(test_dst, ignore_errors=True)
    print("✅ DesktopAgent test passed!")

def test_intent_parsing():
    print("\n--- 2. Testing Intent Parser for Browser & Desktop ---")
    queries = [
        ("book a hotel in Kandy on booking.com", "book_hotel", "Kandy"),
        ("find hotel in Paris", "book_hotel", "Paris"),
        ("list open windows", "list_open_windows", ""),
        ("focus window Safari", "focus_window", "Safari"),
        ("press hotkey command s", "send_hotkey", "command s")
    ]
    for q, exp_intent, exp_target in queries:
        intent, target = IntentParser.parse(q)
        print(f"Query: [{q}] -> Intent: {intent}, Target: {target}")
        assert intent == exp_intent, f"Expected {exp_intent}, got {intent}"
    print("✅ Intent parsing test passed!")

async def test_browser_agent_async():
    print("\n--- 3. Testing BrowserAgent (Headless Mode) ---")
    agent = BrowserAgent(headless=True)
    try:
        nav_res = await agent.navigate("https://example.com")
        print(f"Navigate Output: {nav_res}")
        assert "Example Domain" in nav_res
        
        content_res = await agent.extract_page_content()
        print(f"Content Output:\n{content_res}\n")
        assert "Example Domain" in content_res
        
        close_res = await agent.close()
        print(f"Close Output: {close_res}")
        print("✅ BrowserAgent test passed!")
    except Exception as e:
        await agent.close()
        raise e

if __name__ == "__main__":
    test_desktop_agent()
    test_intent_parsing()
    asyncio.run(test_browser_agent_async())
    print("\n🎉 ALL BROWSER & DESKTOP AGENT TESTS PASSED!")
