import network, socket, time, machine, gc, json
import config, mavlink_ctrl, sensor_ctrl, web_ui

# 預編譯標頭與網頁
HTML_BYTES = web_ui.HTML_PAGE.encode('utf-8')
HTTP_HTML_HEADER = b'HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n'
HTTP_JSON_HEADER = b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n'

uptime_ms = 0
last_tick = time.ticks_ms()
last_mav_send = 0 
temp_sensor = machine.ADC(4)
active_clients = {}

def get_system_stats():
    reading = temp_sensor.read_u16() * (3.3 / 65535)
    temp = round(27 - (reading - 0.706) / 0.001721, 1)
    gc.collect()
    alloc = gc.mem_alloc()
    free = gc.mem_free()
    mem = f"{alloc//1024}K / {(alloc+free)//1024}K"
    ts = uptime_ms // 1000
    uptime = f"{ts//3600}h {(ts%3600)//60}m {ts%60}s"
    return temp, mem, uptime

# --- 網路啟動 ---
ap = network.WLAN(network.AP_IF)
ap.config(essid=config.AP_SSID, password=config.AP_PASS)
ap.active(True)
sta = network.WLAN(network.STA_IF)
sta.active(True)
sta.connect(config.STA_SSID, config.STA_PASS)

sensor_ctrl.init_sensor()
addr = socket.getaddrinfo('0.0.0.0', 80)[0][-1]
s = socket.socket()
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(addr)
s.listen(1)
s.settimeout(0.001)

# 全域暫存，確保網頁請求時有資料可拿
current_matrix = []
current_obstacles = {"left":None, "center":None, "right":None}

print("🚀 單向測試模式啟動...")

while True:
    now_tick = time.ticks_ms()
    uptime_ms += time.ticks_diff(now_tick, last_tick)
    last_tick = now_tick

    # 1. MAVLink 心跳與數據讀取
    mav_online, mav_freq = mavlink_ctrl.check_heartbeat()
    new_matrix = sensor_ctrl.get_matrix()
    if new_matrix:
        current_matrix = new_matrix
        current_obstacles = sensor_ctrl.process_obstacles(current_matrix)

    # 2. 【簡化發送】每 100ms 只送前方避障資料
    if time.ticks_diff(now_tick, last_mav_send) > 100:
        dist_to_send = current_obstacles["center"] if current_obstacles["center"] else 4500
        mavlink_ctrl.send_single_obstacle(dist_to_send)
        last_mav_send = now_tick

    # 3. 處理網頁請求
    try:
        client, client_addr = s.accept()
        client_ip = client_addr[0]
        active_clients[client_ip] = now_tick
        try:
            client.settimeout(0.2)
            req = client.recv(1024)
            if b'GET /data' in req:
                temp, mem, uptime = get_system_stats()
                # 嚴格對齊前端網頁 Key 名稱
                data_dict = {
                    "mav_status": "🟢 連線中" if mav_online else "🔴 離線",
                    "mav_freq": f"{mav_freq:.1f} Hz",
                    "tof_status": "🟢 正常",
                    "tof_dist": f"{current_matrix[27]} mm" if current_matrix else "--",
                    "tof_matrix": current_matrix,
                    "obstacles": current_obstacles,
                    "sta_ip": sta.ifconfig()[0] if sta.status()==3 else "未連線",
                    "ap_ip": ap.ifconfig()[0],
                    "rssi": f"{sta.status('rssi')} dBm" if sta.status()==3 else "--",
                    "clients": client_ip, # 顯示當前訪客 IP
                    "uptime": uptime, "temp": temp, "mem": mem
                }
                client.sendall(HTTP_JSON_HEADER)
                client.sendall(json.dumps(data_dict).encode('utf-8'))
            elif b'GET / ' in req:
                client.sendall(HTTP_HTML_HEADER)
                client.sendall(HTML_BYTES)
        except: pass
        finally: client.close()
    except OSError: pass