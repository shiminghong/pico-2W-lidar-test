import machine, time, struct, config

# 初始化 UART
uart = machine.UART(1, baudrate=57600, tx=machine.Pin(config.PIN_UART_TX), rx=machine.Pin(config.PIN_UART_RX), timeout=0)

last_hb_time = 0
hb_freq = 0.0
mav_buffer = bytearray()
mav_seq = 0
current_sys_id = 1
last_sent_hb = 0

def calculate_crc(data, extra):
    crc = 0xFFFF
    for byte in data:
        tmp = byte ^ (crc & 0xFF)
        tmp = (tmp ^ (tmp << 4)) & 0xFF
        crc = ((crc >> 8) ^ (tmp << 8) ^ (tmp << 3) ^ (tmp >> 4)) & 0xFFFF
    tmp = extra ^ (crc & 0xFF)
    tmp = (tmp ^ (tmp << 4)) & 0xFF
    return ((crc >> 8) ^ (tmp << 8) ^ (tmp << 3) ^ (tmp >> 4)) & 0xFFFF

def check_heartbeat():
    global last_hb_time, hb_freq, mav_buffer, current_sys_id
    if uart.any():
        data = uart.read()
        if data:
            mav_buffer.extend(data)
            if len(mav_buffer) > 256: mav_buffer = mav_buffer[-128:]
        i = 0
        while i < len(mav_buffer) - 6:
            if mav_buffer[i] in (0xFE, 0xFD):
                start_byte = mav_buffer[i]
                if start_byte == 0xFD and i+9 < len(mav_buffer): # v2
                    msg_id = mav_buffer[i+7]|(mav_buffer[i+8]<<8)|(mav_buffer[i+9]<<16)
                    s_id = mav_buffer[i+5]; h_size = 10
                elif start_byte == 0xFE and i+5 < len(mav_buffer): # v1
                    msg_id = mav_buffer[i+5]
                    s_id = mav_buffer[i+3]; h_size = 6
                else: i += 1; continue

                if msg_id == 0: # Heartbeat
                    current_sys_id = s_id
                    now = time.ticks_ms()
                    if last_hb_time > 0:
                        delta = time.ticks_diff(now, last_hb_time)
                        if 100 < delta < 2000:
                            hb_freq = (hb_freq * 0.9) + ((1000.0 / delta) * 0.1)
                    last_hb_time = now
                    mav_buffer = mav_buffer[i+h_size:]; i = 0; continue
            i += 1
    
    # 定時心跳 (Component 191)
    now_ms = time.ticks_ms()
    global last_sent_hb
    if time.ticks_diff(now_ms, last_sent_hb) > 1000:
        send_heartbeat()
        last_sent_hb = now_ms
    return (last_hb_time != 0 and time.ticks_diff(now_ms, last_hb_time) <= 3000), hb_freq

def send_heartbeat():
    global mav_seq, current_sys_id
    payload = struct.pack('<IBBBBB', 0, 18, 3, 0, 4, 3) 
    header = struct.pack('<BBBBBB', 0xFE, 9, mav_seq, current_sys_id, 191, 0)
    crc = calculate_crc(header[1:] + payload, 50)
    uart.write(header + payload + struct.pack('<H', crc))
    mav_seq = (mav_seq + 1) % 256

def send_single_obstacle(dist_mm):
    """只送前方(Orientation 0)的避障資料"""
    global mav_seq, current_sys_id
    dist_cm = int(max(2, min(450, dist_mm / 10)))
    t_boot = time.ticks_ms() & 0xFFFFFFFF
    # Payload: time_boot(I), min(2), max(450), current(H), type(4), id(0), orient(0), cov(255)
    payload = struct.pack('<IHHHHBBBB', t_boot, 2, 450, dist_cm, 4, 0, 0, 255)
    header = struct.pack('<BBBBBB', 0xFE, 14, mav_seq, current_sys_id, 191, 132)
    crc = calculate_crc(header[1:] + payload, 85)
    uart.write(header + payload + struct.pack('<H', crc))
    mav_seq = (mav_seq + 1) % 256