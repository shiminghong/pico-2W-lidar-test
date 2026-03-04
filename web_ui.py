HTML_PAGE = """<!DOCTYPE html>
<html>
    <head>
        <title>Pico 2 W 雙網遙測儀表板</title>
        <meta charset="utf-8">
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #1e1e1e; color: #eee; text-align: center; padding: 20px; }
            .card { background: #2d2d2d; padding: 20px; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.5); display: inline-block; text-align: left; line-height: 1.8; margin: 10px; min-width: 320px; vertical-align: top; }
            h1 { color: #4da6ff; } h2 { color: #ccc; border-bottom: 2px solid #444; padding-bottom: 5px; margin-top: 0; }
            .value { font-weight: bold; color: #4da6ff; }
            .ip-list { color: #ff6666; font-family: monospace; }
            
            .radar-zones { display: flex; justify-content: center; gap: 15px; margin-top: 15px; }
            .zone { display: flex; flex-direction: column; align-items: center; background: #1a1a1a; padding: 10px; border-radius: 8px; border: 1px solid #333; }
            .zone-title { font-size: 0.9em; margin-bottom: 8px; font-weight: bold; color: #bbb; }
            
            .traffic-light { width: 16px; height: 16px; border-radius: 50%; background-color: #555; margin-bottom: 8px; transition: 0.3s; }
            .dist-text { font-size: 0.85em; margin-top: 5px; min-height: 1.2em; font-weight: bold; }
            
            .radar-grid { display: grid; gap: 2px; }
            .grid-left { grid-template-columns: repeat(3, 1fr); width: 60px; height: 160px; }
            .grid-center { grid-template-columns: repeat(4, 1fr); width: 80px; height: 160px; }
            .grid-right { grid-template-columns: repeat(3, 1fr); width: 60px; height: 160px; }
            .radar-cell { background-color: #333; border-radius: 2px; transition: background-color 0.1s; }
        </style>
    </head>
    <body>
        <h1>Pico 2 W 遙測儀表板</h1>
        
        <div class="card" style="display: block; max-width: 500px; margin: 10px auto; text-align: center;">
            <h2>👀 深度避障雷達 (VL53L5CX)</h2>
            <p>感測器狀態： <span id="tof_status">讀取中...</span></p>
            
            <div class="radar-zones">
                <div class="zone">
                    <div class="zone-title">左前 (3x8)</div>
                    <div class="traffic-light" id="light-left"></div>
                    <div class="radar-grid grid-left" id="grid-left"></div>
                    <div class="dist-text" id="dist-left">--</div>
                </div>
                <div class="zone">
                    <div class="zone-title">前方 (4x8)</div>
                    <div class="traffic-light" id="light-center"></div>
                    <div class="radar-grid grid-center" id="grid-center"></div>
                    <div class="dist-text" id="dist-center">--</div>
                </div>
                <div class="zone">
                    <div class="zone-title">右前 (3x8)</div>
                    <div class="traffic-light" id="light-right"></div>
                    <div class="radar-grid grid-right" id="grid-right"></div>
                    <div class="dist-text" id="dist-right">--</div>
                </div>
            </div>
        </div>

        <div class="card">
            <h2>🚁 飛控 MAVLink 狀態</h2>
            <p>連線狀態： <span id="mav_status">讀取中...</span></p>
            <p>心跳頻率： <span class="value" id="mav_freq">--</span></p>
        </div>

        <div class="card">
            <h2>⚙️ Pico 2 W 網路與系統狀態</h2>
            <p>🏠 路由器 IP： <span class="value" id="sta_ip">讀取中...</span></p>
            <p>📡 基地台 IP： <span class="value" id="ap_ip">讀取中...</span></p>
            <hr style="border-color:#444;">
            <p>⏱️ 啟動時間： <span class="value" id="uptime">讀取中...</span></p>
            <p>🌡️ 晶片溫度： <span class="value" id="temp">--</span></p>
            <p>🧠 記憶體： <span class="value" id="mem">--</span></p>
            <p>📶 路由器訊號： <span class="value" id="rssi">--</span></p>
            <p>🌐 線上訪客 IP： <span class="value ip-list" id="clients">讀取中...</span></p> 
        </div>
        
        <script>
            // 1. 初始化畫布
            const gridL = document.getElementById('grid-left');
            const gridC = document.getElementById('grid-center');
            const gridR = document.getElementById('grid-right');
            const cellsL = [], cellsC = [], cellsR = [];

            function createCells(gridElem, count, arr) {
                for(let i=0; i<count; i++) { 
                    let c = document.createElement('div'); 
                    c.className = 'radar-cell'; 
                    gridElem.appendChild(c); 
                    arr.push(c); 
                }
            }
            createCells(gridL, 24, cellsL); 
            createCells(gridC, 32, cellsC); 
            createCells(gridR, 24, cellsR); 

            // 2. 計算色彩的共用函數 (剛剛可能不小心刪到這個)
            function getDistanceColor(distVal) {
                let hue = (distVal - 1000) * 0.06;
                hue = Math.max(0, Math.min(120, hue));
                return `hsl(${hue}, 100%, 45%)`;
            }

            // 3. 效能優化版的遞迴要資料功能
            function requestData() {
                fetch('/data')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('mav_status').innerHTML = data.mav_status;
                    document.getElementById('mav_freq').innerText = data.mav_freq;
                    document.getElementById('tof_status').innerHTML = data.tof_status; 
                    document.getElementById('sta_ip').innerText = data.sta_ip;
                    document.getElementById('ap_ip').innerText = data.ap_ip;
                    document.getElementById('uptime').innerText = data.uptime;
                    document.getElementById('temp').innerHTML = data.temp + ' &deg;C';
                    document.getElementById('mem').innerText = data.mem;
                    document.getElementById('rssi').innerText = data.rssi;
                    document.getElementById('clients').innerText = data.clients;
                    
                    if (data.tof_matrix && data.tof_matrix.length === 64) {
                        let l_idx = 0, c_idx = 0, r_idx = 0;
                        for(let r=0; r<8; r++) {
                            for(let c=0; c<8; c++) {
                                let dist = data.tof_matrix[r*8 + c];
                                let bgColor = '#444'; 
                                if (dist >= 200 && dist <= 3900) {
                                    bgColor = getDistanceColor(dist);
                                }
                                if (c >= 0 && c <= 2) { cellsL[l_idx++].style.backgroundColor = bgColor; }
                                if (c >= 2 && c <= 5) { cellsC[c_idx++].style.backgroundColor = bgColor; }
                                if (c >= 5 && c <= 7) { cellsR[r_idx++].style.backgroundColor = bgColor; }
                            }
                        }
                    }

                    if (data.obstacles) {
                        const updateZone = (zoneName, distVal) => {
                            const light = document.getElementById('light-' + zoneName);
                            const text = document.getElementById('dist-' + zoneName);
                            if (distVal === null) {
                                light.style.backgroundColor = '#28a745';
                                light.style.boxShadow = '0 0 12px #28a745';
                                text.innerText = '安全';
                                text.style.color = '#28a745';
                            } else {
                                let colorStr = getDistanceColor(distVal);
                                light.style.backgroundColor = colorStr;
                                light.style.boxShadow = `0 0 15px ${colorStr}`;
                                text.innerText = Math.round(distVal) + ' mm';
                                text.style.color = colorStr;
                            }
                        };
                        updateZone('left', data.obstacles.left);
                        updateZone('center', data.obstacles.center);
                        updateZone('right', data.obstacles.right);
                    }
                })
                .catch(e => console.log('網路延遲，重新嘗試中...', e))
                .finally(() => {
                    setTimeout(requestData, 1000); 
                });
            }

            // 網頁載入後，啟動第一次請求
            setTimeout(requestData, 1000); 
        </script>
    </body>
</html>
"""