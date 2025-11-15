import pyautogui
import time

# --- Configuration ---
# Your target color in hex
HEX_COLOR = "#FF4136"

# Convert hex to RGB. PyAutoGUI uses RGB.
# #FF4136 -> R=FF, G=41, B=36 (in hex)
# -> R=255, G=65, B=54 (in decimal)
TARGET_COLOR = (255, 65, 54) # <-- I fixed this for you

# Delays
INITIAL_WAIT = 3.0  # The first wait time
REPEAT_WAIT = 0.5   # The repeat wait time
POLL_RATE = 0.1     # How often to check the color (in seconds)
STARTUP_DELAY = 10  # The new 10-second wait
# ---------------------

# --- New Startup Sequence ---
print(f"Script configured for color {TARGET_COLOR} ({HEX_COLOR}).")
input("Press Enter to begin the 10-second startup countdown...")

print(f"Starting in {STARTUP_DELAY} seconds. Move your mouse to position...")

# Countdown loop
for i in range(STARTUP_DELAY, 0, -1):
    print(f"{i}...", end=" ")
    time.sleep(1)

print("\nScript started. Press Ctrl+C in your terminal to stop.")
print("Waiting for target color under the mouse...")
# ---------------------------

try:
    while True:
        # Get current mouse position
        x, y = pyautogui.position()
        
        # Get the color of the pixel at that position
        current_color = pyautogui.pixel(x, y)
        
        # Check if the color matches
        if current_color == TARGET_COLOR:
            print(f"Color {TARGET_COLOR} detected at ({x}, {y}). Starting sequence...")
            
            # 1. Initial 3-second wait
            time.sleep(INITIAL_WAIT)
            
            # 2. Re-check: Did the color change during the wait?
            #    Or did the user move the mouse?
            x, y = pyautogui.position()
            if pyautogui.pixel(x, y) != TARGET_COLOR:
                print("Color changed during initial wait. Resetting.")
                continue # Go back to the start of the main 'while' loop
            
            # 3. First click
            pyautogui.click(x, y)
            print("First click.")
            
            # 4. Enter the repeat-click loop
            while True:
                time.sleep(REPEAT_WAIT)
                
                # Check *again* if the color is still matching
                x, y = pyautogui.position()
                if pyautogui.pixel(x, y) != TARGET_COLOR:
                    print("Color changed. Stopping click loop.")
                    break # Exit this inner loop and go back to monitoring
                
                # Color is still good, so click again
                pyautogui.click(x, y)
                print("Repeat click.")

        # Wait a short time before checking again to avoid using 100% CPU
        time.sleep(POLL_RATE)

except KeyboardInterrupt:
    print("\nScript stopped by user.")
except Exception as e:
    print(f"\nAn error occurred: {e}")