import subprocess
import sys
import csv
import time
import math

# ==========================================
# 🔧 CALIBRATION SETTINGS
# ==========================================
SCREEN_WIDTH_PIXELS = 1080
SCREEN_HEIGHT_PIXELS = 2340
RAW_MAX_X = 4095
RAW_MAX_Y = 4095

PLAYBACK_SPEED = 0.85
STABILIZATION_DELAY = 0.1

# ⚡ DYNAMIC SWIPE LOGIC ⚡
# instead of a fixed time, we calculate based on pixel distance.
MIN_SWIPE_TIME = 165  # Your discovered sweet spot!
SWIPE_SPEED_FACTOR = 0.4  # Lower = Faster swipes
# ==========================================

def scale_x(raw_x):
    if not raw_x: return 0
    return int((int(raw_x) / RAW_MAX_X) * SCREEN_WIDTH_PIXELS)

def scale_y(raw_y):
    if not raw_y: return 0
    return int((int(raw_y) / RAW_MAX_Y) * SCREEN_HEIGHT_PIXELS)

def calculate_duration(x1, y1, x2, y2, recorded_duration):
    """
    Permanently solves swipe issues by checking DISTANCE.
    - Short flicks get the fast 165ms time.
    - Long drags get more time so they don't break.
    """
    # 1. Calculate how far we are moving (in pixels)
    distance = math.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    # 2. Calculate ideal time: Distance * Factor
    # e.g. 500px * 0.4 = 200ms
    calculated_time = int(distance * SWIPE_SPEED_FACTOR)
    
    # 3. Apply limits
    # Never go faster than 165ms (your sweet spot)
    # Never go slower than the original recording (unless it was crazy fast)
    final_duration = max(MIN_SWIPE_TIME, calculated_time)
    
    # If the original recording was actually SLOWER (a slow drag), respect that!
    recorded_ms = int(recorded_duration * 1000)
    if recorded_ms > final_duration:
        return int(recorded_ms * PLAYBACK_SPEED)
        
    return final_duration

def replay_actions(filename):
    try:
        with open(filename, 'r', encoding='utf-8') as file:
            actions = list(csv.DictReader(file))
    except FileNotFoundError:
        print(f"❌ Error: File '{filename}' not found.")
        return

    print(f"\n▶️  Replaying {len(actions)} actions.")
    print(f"   Mode: Dynamic Speed (Base: {MIN_SWIPE_TIME}ms)")
    
    for i in range(3, 0, -1): print(f"   Starting in {i}...", end='\r'); time.sleep(1)
    print("\n🚀 Replay started!")

    for i, action in enumerate(actions):
        try:
            if i > 0:
                delay = float(action['DelaySinceLast(s)']) * PLAYBACK_SPEED
                if delay > 0.05: time.sleep(delay)
            
            gesture_parts = action['Gesture'].split(' ')
            gesture_type = gesture_parts[1] if len(gesture_parts) > 1 else gesture_parts[0]

            if 'Tap' in gesture_type:
                screen_x = scale_x(action['StartX'])
                screen_y = scale_y(action['StartY'])
                print(f"   [{i+1}] Tap: {screen_x}, {screen_y}")
                subprocess.run(['adb', 'shell', 'input', 'tap', str(screen_x), str(screen_y)], check=True)

            elif 'Swipe' in gesture_type:
                start_x = scale_x(action['StartX'])
                start_y = scale_y(action['StartY'])
                end_x = scale_x(action['EndX'])
                end_y = scale_y(action['EndY'])
                
                # 🧠 SMART DURATION CALCULATION
                duration_ms = calculate_duration(
                    start_x, start_y, end_x, end_y, float(action['Duration(s)'])
                )

                print(f"   [{i+1}] Swipe: {distance(start_x,start_y,end_x,end_y):.0f}px in {duration_ms}ms")
                subprocess.run([
                    'adb', 'shell', 'input', 'swipe', 
                    str(start_x), str(start_y), 
                    str(end_x), str(end_y), 
                    str(duration_ms)
                ], check=True)

            if STABILIZATION_DELAY > 0: time.sleep(STABILIZATION_DELAY)

        except KeyboardInterrupt:
            print("\n🛑 Stopped."); break
        except Exception as e:
            print(f"❌ Error: {e}")

def distance(x1, y1, x2, y2):
    return math.sqrt((x2 - x1)**2 + (y2 - y1)**2)

if __name__ == "__main__":
    if len(sys.argv) < 2: print("Usage: python replay_final.py <file.csv>"); sys.exit(1)
    replay_actions(sys.argv[1])