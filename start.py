import os
import subprocess
import threading
import time
import http.server
import socketserver
import sys

PORT = 7860

# 1. 啟動並初始化所有後端依賴服務 (MySQL + Redis)
def setup_services():
    print("📦 [診斷] 開始配置本地 MariaDB 資料庫...")
    os.makedirs("/app/mysql_data", exist_ok=True)
    
    if os.path.exists("/app/mysql_data/mysql.pid"):
        try: os.remove("/app/mysql_data/mysql.pid")
        except: pass

    # 執行資料庫系統表初始化
    print("📦 [診斷] 正在執行 mysql_install_db 初始化系統表...")
    subprocess.run([
        "mysql_install_db",
        "--no-defaults",
        "--user=root",
        "--datadir=/app/mysql_data",
        "--auth-root-authentication-method=normal"
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
    print("⚡ [診斷] 正在後台啟動 mysqld 核心服務...")
    mysql_process = subprocess.Popen([
        "mysqld",
        "--no-defaults",
        "--user=root",
        "--datadir=/app/mysql_data",
        "--port=3306",
        "--bind-address=127.0.0.1",
        "--pid-file=/app/mysql_data/mysql.pid",
        "--socket=/app/mysql_data/mysql.sock"
    ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    
    def stream_mysql_logs():
        for line in mysql_process.stdout:
            print(f"🛢️ [MySQL 内核] {line.strip()}")
    threading.Thread(target=stream_mysql_logs, daemon=True).start()
    
    # 2. 依照作者文檔要求，額外嘗試在後台喚醒 Redis 服務
    print("🎒 [診斷] 正在嘗試在後台啟動 redis-server 快取服務...")
    try:
        subprocess.Popen([
            "redis-server",
            "--port", "6379",
            "--bind", "127.0.0.1",
            "--protected-mode", "no"
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"⚠️ 啟動 redis-server 異常（若系統未安裝可忽略，若程式閃退則需在Dockerfile補上安裝）: {e}")

    # 留足 6 秒鐘讓服務折騰完畢
    time.sleep(6)
    
    print("🗄️ [診斷] 正在創建機器人所需的官方資料庫 `telegram_dice_bot`...")
    subprocess.run([
        "mysql", 
        "--no-defaults",
        "-h", "127.0.0.1",
        "-P", "3306",
        "-u", "root", 
        "-e", "CREATE DATABASE IF NOT EXISTS telegram_dice_bot;"
    ])
    print("✅ [診斷] 本地數據庫與快取服務自動化配置完畢！")

# 2. 精確配置變數並執行 Go 機器人
def run_go_bot():
    try:
        setup_services()
    except Exception as e:
        print(f"❌ 後端服務啟動腳本異常: {e}")
    
    print("🚀 [環境變量] 正在精確注入 GitHub 作者文檔要求的連接字串...")
    # 完美匹配作者源碼的精確環境變量
    os.environ["MYSQL_DSN"] = "root@tcp(127.0.0.1:3306)/telegram_dice_bot?charset=utf8mb4&parseTime=True&loc=Local"
    os.environ["REDIS_CONN_STRING"] = "redis://127.0.0.1:6379"
    
    # 檢查防呆提示
    if not os.environ.get("TELEGRAM_API_TOKEN"):
        print("⚠️ [絕對關鍵警告] 未在 Hugging Face Secrets 中檢測到 TELEGRAM_API_TOKEN！")
        print("⚠️ 請務必前往 Settings -> Secrets 頁面添加，否則機器人絕對無法連線 Telegram！")

    print("🚀 正在喚醒 Go 語言 Telegram 機器人...")
    process = subprocess.Popen(["./bot"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in process.stdout:
        print(line, end="")
        sys.stdout.flush()

threading.Thread(target=run_go_bot, daemon=True).start()

# 3. 網頁守衛 (防止 Hugging Face 判定超時休眠)
class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<h1>\xe2\x9c\x85 Go Bot & Database Guard Ready!</h1>")

print(f"🌍 網頁守衛已就位，正在監聽端口: {PORT}")
with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()
