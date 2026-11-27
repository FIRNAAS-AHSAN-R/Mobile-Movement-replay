import subprocess
import re
import time
import sys
import shutil
from datetime import datetime

# Ensure UTF-8 output on Windows consoles
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

SWIPE_THRESHOLD = 60 

def get_touch_device(device_arg=None):
    if device_arg:
        print(f"☑️  Using device '{device_arg}'")
        return device_arg
    
    print("⚙️  Auto-detecting touch device...")
    
    # Check if ADB is actually accessible to Python
    adb_path = shutil.which("adb")
    if not adb_path:
        print("⚠️  CRITICAL ERROR: Python cannot find 'adb.exe'.")
        print("    -> Solution: Copy adb.exe, AdbWinApi.dll, and AdbWinUsbApi.dll to this folder.")
        return None
    else:
        print(f"    -> ADB found at: {adb_path}")

    try:
        # Run the command and capture output
        print("    -> Running 'adb shell getevent -lp'...")
        output = subprocess.check_output(['adb', 'shell', 'getevent', '-lp'], text=True, timeout=10)
        
        # DEBUG: Print the first few lines to see if phone is responding
        if not output:
            print("⚠️  ADB returned empty output. Is the phone unauthorized?")
            return None
        
        # Search for the touch panel
        for line in output.splitlines():
            # Most phones use ABS_MT_POSITION_X, some use ABS_X for single touch
            if "ABS_MT_POSITION_X" in line or "ABS_X" in line:
                match = re.search(r'(/dev/input/event\d+)', line)
                if match:
                    print(f"✅ Found Touch Device: {match.group(1)}")
                    return match.group(1)
        
        print("⚠️  Could not find 'ABS_MT_POSITION_X' in device list.")
        print("    -> Your phone might name it differently. Here is the raw output:")
        print(output[:500]) # Print first 500 chars for debugging

    except subprocess.CalledProcessError as e:
        print(f"❌ ADB Command Failed (Exit Code {e.returncode})")
    except subprocess.TimeoutExpired:
        print("❌ ADB Timed out (Phone didn't respond in 10s).")
    except Exception as e:
        print(f"❌ Unexpected Error: {e}")
        
    return None

def record_events(touch_device, filename):
    print("-" * 30)
    print(f"🔴 RECORDER ACTIVE on '{touch_device}'.")
    print(f"💾 Saving to: {filename}")
    print("   Press Ctrl+C to stop.")
    print("-" * 30)
    
    # Force full buffering handling for Windows
    process = subprocess.Popen(
        ['adb', 'shell', 'getevent', '-lt', touch_device], 
        stdout=subprocess.PIPE, 
        stderr=subprocess.PIPE, 
        text=True, 
        encoding='utf-8', 
        errors='ignore',
        bufsize=1
    )

    start_time, start_x, start_y, last_x, last_y, last_action_end_time = 0, None, None, 0, 0, None
    try:
        with open(filename, 'w', encoding='utf-8', newline='') as f:
            f.write("Timestamp,Gesture,StartX,StartY,EndX,EndY,Duration(s),DelaySinceLast(s)\n")
            # Use readline loop to prevent buffering issues
            while True:
                line = process.stdout.readline()
                if not line: break # Stream ended
                
                if 'BTN_TOUCH' in line:
                    if 'DOWN' in line:
                        delay = time.time() - last_action_end_time if last_action_end_time else 0.0
                        start_time = time.time()
                    elif 'UP' in line and start_x is not None:
                        end_time = time.time()
                        duration = end_time - start_time
                        # Safe distance calc
                        if last_x and start_x and last_y and start_y:
                            distance = ((last_x - start_x)**2 + (last_y - start_y)**2)**0.5
                        else:
                            distance = 0
                            
                        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                        dur_s, del_s = f"{duration:.3f}", f"{delay:.3f}"
                        
                        if distance >= SWIPE_THRESHOLD:
                            g, line_out = "↔️ Swipe", f"[SWIPE] {start_x},{start_y} -> {last_x},{last_y}"
                            f.write(f"{ts},{g},{start_x},{start_y},{last_x},{last_y},{dur_s},{del_s}\n")
                        else:
                            g, line_out = "👆 Tap", f"[TAP] {start_x},{start_y}"
                            f.write(f"{ts},{g},{start_x},{start_y},,,{dur_s},{del_s}\n")
                        f.flush()
                        
                        print(f"{line_out}")
                        last_action_end_time = end_time
                        start_x, start_y = None, None
                        
                elif 'ABS_MT_POSITION_X' in line:
                    try: 
                        parts = line.split()
                        last_x = int(parts[-1], 16)
                    except: continue
                    if start_x is None: start_x = last_x
                elif 'ABS_MT_POSITION_Y' in line:
                    try: 
                        parts = line.split()
                        last_y = int(parts[-1], 16)
                    except: continue
                    if start_y is None: start_y = last_y
                    
    except KeyboardInterrupt: 
        print("\n🟡 Recording stopped.")
    finally:
        process.terminate()
        print(f"🔌 Log saved to '{filename}'.")

if __name__ == "__main__":
    device, filename = None, None
    
    # Improved Argument Logic:
    # 1. Look for .csv -> that's the filename
    # 2. Look for /dev/input -> that's the device
    for arg in sys.argv[1:]:
        if arg.endswith(".csv"):
            filename = arg
        elif arg.startswith("/dev/input/"):
            device = arg
    
    # Auto-detect if device missing
    if not device: 
        device = get_touch_device()
    
    if device:
        output_file = filename or f"sim_log_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.csv"
        record_events(device, output_file)
    else: 
        print("\n❌ FAILURE: Could not detect device.")
        print("   If you saw 'CRITICAL ERROR' above, your Python cannot see ADB.")
        print("   Run 'where.exe adb' in terminal to find where it is.")