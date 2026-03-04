import machine
import time
import config
import random

i2c = machine.I2C(0, scl=machine.Pin(config.PIN_I2C_SCL), sda=machine.Pin(config.PIN_I2C_SDA), freq=1_000_000)
lpn = machine.Pin(config.PIN_TOF_LPN, machine.Pin.OUT, value=1)
tof_device = None
is_active = False
prev_obstacles = {"left": None, "center": None, "right": None}

# --- 【新增】牆壁模擬專用變數 ---
sim_wall_dist = 4000  # 起始距離 4 公尺
sim_step = -100       # 每秒靠近 100mm (10公分)

def init_sensor():
    global tof_device, is_active
    time.sleep(0.1)
    try:
        from vl53l5cx.mp import VL53L5CXMP
        devices = i2c.scan()
        if 0x29 in devices:
            print("✅ 找到 VL53L5CX！正在載入韌體...")
            tof_device = VL53L5CXMP(i2c, lpn=lpn)
            tof_device.start_ranging()
            is_active = True
            return True, "🟢 運作中 (真實數據)"
        return False, "🔴 未連接 (顯示模擬數據)"
    except Exception as e:
        return False, f"❌ 錯誤 ({e})"

# 在 sensor_ctrl.py 的最上方新增一個時間追蹤變數
last_sim_tick = time.ticks_ms()

def get_matrix():
    global sim_wall_dist, sim_step, last_sim_tick
    
    if is_active and tof_device.check_data_ready():
        data = tof_device.get_ranging_data()
        return list(data.distance_mm)
        
    elif not is_active:
        # --- 修正版：時間鎖定模擬邏輯 ---
        now = time.ticks_ms()
        
        # 只有距離上次移動超過 100 毫秒，才更新牆壁位置
        if time.ticks_diff(now, last_sim_tick) > 100:
            sim_wall_dist += sim_step
            last_sim_tick = now
            
            # 如果牆壁太近了 (小於150mm)，重置回 4公尺遠
            if sim_wall_dist < 150:
                sim_wall_dist = 4000
                print("🔄 牆壁重置")
        
        # 產生數據 (這裡不需要放在 if 裡面，確保網頁每次來要資料都有東西拿)
        return [sim_wall_dist + random.randint(-10, 10) for _ in range(64)]
        
    return None

def process_obstacles(matrix_64):
    global prev_obstacles
    zones = {"left": (0, 2), "center": (2, 5), "right": (5, 7)}
    confirmed = {"left": None, "center": None, "right": None}

    if not matrix_64: return confirmed

    for zone, (c_start, c_end) in zones.items():
        min_dist = 99999
        # 這裡會掃描該區塊的所有 2x2 組合
        for r in range(7):
            for c in range(c_start, c_end):
                d1, d2 = matrix_64[r*8 + c], matrix_64[r*8 + c + 1]
                d3, d4 = matrix_64[(r+1)*8 + c], matrix_64[(r+1)*8 + c + 1]
                
                # 【你的嚴格過濾邏輯】
                if (200 <= d1 <= 3900) and (200 <= d2 <= 3900) and (200 <= d3 <= 3900) and (200 <= d4 <= 3900):
                    avg = (d1 + d2 + d3 + d4) / 4.0
                    if avg < min_dist: min_dist = avg
        
        # 判斷是否低於安全閾值 (你在 config.py 設的是 3000mm)
        current_sees = (min_dist < config.SAFE_DISTANCE_MM)
        
        if current_sees:
            # 時間濾波：如果前一幀也看到了，才回傳確定的距離
            if prev_obstacles[zone] is not None:
                confirmed[zone] = min(min_dist, prev_obstacles[zone])
            prev_obstacles[zone] = min_dist
        else:
            prev_obstacles[zone] = None
            
    return confirmed