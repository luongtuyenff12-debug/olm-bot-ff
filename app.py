from flask import Flask, request, jsonify, render_template_string
import json
import os
import random
import aiohttp
import asyncio

app = Flask(__name__)

TOKENS_FILE = "tokens.json"

def load_tokens():
    if os.path.exists(TOKENS_FILE):
        with open(TOKENS_FILE, "r") as f:
            return json.load(f)
    return []

def save_tokens(tokens):
    with open(TOKENS_FILE, "w") as f:
        json.dump(tokens, f)

async def get_access_token(uid, password):
    url = "https://100067.connect.garena.com/oauth/guest/token/grant"
    headers = {
        "Host": "100067.connect.garena.com",
        "User-Agent": "Mozilla/5.0 (Linux; Android 9; G011A) AppleWebKit/537.36",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "close"
    }
    data = {
        "uid": uid,
        "password": password,
        "response_type": "token",
        "client_type": "2",
        "client_secret": "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
        "client_id": "100067"
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, data=data) as response:
                if response.status != 200:
                    return None, None
                result = await response.json()
                open_id = result.get("open_id")
                access_token = result.get("access_token")
                return (open_id, access_token) if open_id and access_token else (None, None)
    except Exception as e:
        return None, None

HTML_PAGE = """
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FF Token Server</title>
    <style>
        body { font-family: Arial, sans-serif; background: #1a1a2e; color: #eee; max-width: 600px; margin: 40px auto; padding: 20px; }
        h1 { color: #e94560; text-align: center; }
        .card { background: #16213e; border-radius: 10px; padding: 20px; margin: 20px 0; }
        input[type=file] { display: block; margin: 10px 0; color: #eee; }
        button { background: #e94560; color: white; border: none; padding: 10px 20px; border-radius: 5px; cursor: pointer; width: 100%; font-size: 16px; }
        button:hover { background: #c73652; }
        .status { margin-top: 15px; padding: 10px; border-radius: 5px; }
        .success { background: #1a4731; color: #4ade80; }
        .error { background: #4a1a1a; color: #f87171; }
        .info { background: #1a2a4a; color: #60a5fa; }
        .count { font-size: 24px; font-weight: bold; color: #e94560; text-align: center; }
    </style>
</head>
<body>
    <h1>🔑 FF Token Server</h1>

    <div class="card">
        <h3>📊 Trạng thái</h3>
        <div class="count">{{ token_count }} tokens</div>
        <p style="text-align:center">đang có trong server</p>
    </div>

    <div class="card">
        <h3>📁 Upload file .dat</h3>
        <form id="uploadForm">
            <input type="file" id="datFiles" accept=".dat" multiple>
            <button type="button" onclick="uploadFiles()">Upload & Lấy Token</button>
        </form>
        <div id="result"></div>
    </div>

    <div class="card">
        <h3>🔗 API Endpoint</h3>
        <p>Bot fetch token tại:</p>
        <code style="background:#0f3460;padding:8px;border-radius:4px;display:block;word-break:break-all;">
            {{ request.host_url }}ReQuesT?&type=ToKens
        </code>
    </div>

    <script>
        async function uploadFiles() {
            const files = document.getElementById('datFiles').files;
            if (files.length === 0) {
                showResult('Chọn ít nhất 1 file .dat!', 'error');
                return;
            }
            const formData = new FormData();
            for (let f of files) formData.append('files', f);

            showResult('Đang xử lý...', 'info');
            try {
                const res = await fetch('/upload', { method: 'POST', body: formData });
                const data = await res.json();
                if (data.success) {
                    showResult('✅ ' + data.message, 'success');
                    setTimeout(() => location.reload(), 1500);
                } else {
                    showResult('❌ ' + data.message, 'error');
                }
            } catch(e) {
                showResult('❌ Lỗi kết nối!', 'error');
            }
        }

        function showResult(msg, type) {
            document.getElementById('result').innerHTML = `<div class="status ${type}">${msg}</div>`;
        }
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    tokens = load_tokens()
    return render_template_string(HTML_PAGE, token_count=len(tokens))

@app.route("/upload", methods=["POST"])
def upload():
    files = request.files.getlist("files")
    if not files:
        return jsonify({"success": False, "message": "Không có file nào!"})

    tokens = load_tokens()
    added = 0
    failed = 0

    for file in files:
        try:
            content = file.read().decode("utf-8")
            data = json.loads(content)
            info = data.get("guest_account_info", {})
            uid = info.get("com.garena.msdk.guest_uid")
            password = info.get("com.garena.msdk.guest_password")

            if not uid or not password:
                failed += 1
                continue

            # Lấy access token từ Garena
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            open_id, access_token = loop.run_until_complete(get_access_token(uid, password))
            loop.close()

            if access_token:
                if access_token not in tokens:
                    tokens.append(access_token)
                    added += 1
                else:
                    failed += 1
            else:
                failed += 1
        except Exception as e:
            failed += 1

    save_tokens(tokens)
    return jsonify({
        "success": True,
        "message": f"Thêm được {added} token mới, {failed} thất bại. Tổng: {len(tokens)} tokens"
    })

@app.route("/ReQuesT")
def get_token():
    req_type = request.args.get("type", "")
    if req_type == "ToKens":
        tokens = load_tokens()
        if not tokens:
            return "ToKens : []", 200
        token_list = ", ".join([f"'{t}'" for t in tokens])
        return f"ToKens : [{token_list}]", 200
    return "Invalid request", 400

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
