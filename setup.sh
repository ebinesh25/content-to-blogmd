#!/bin/bash
set -e

APP_NAME="leetcode-to-obsidian"
APP_DIR="/home/positron/Documents/Projects/$APP_NAME"
PYTHON_BIN=$(which python3)
PORT=5055
OBSIDIAN_VAULT="/home/positron/Documents/Obsidian Vault/Personal Vault/Learning/DSAing"

echo "🚀 Setting up $APP_NAME..."

# --- Project setup ---
mkdir -p "$APP_DIR"
cd "$APP_DIR"

# --- Python environment ---
$PYTHON_BIN -m venv venv
source venv/bin/activate
pip install flask google-generativeai

# --- app.py creation ---
if [ ! -f "$APP_DIR/app.py" ]; then
  echo "📝 Creating app.py..."
  cat > "$APP_DIR/app.py" <<'EOF'
import os, re, google.generativeai as genai
from flask import Flask, request, render_template_string

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
app = Flask(__name__)

HTML_TEMPLATE = """
<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><title>LeetCode → Obsidian</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css">
</head><body class="container py-4">
<h2 class="mb-4">📘 LeetCode to Obsidian Exporter</h2>
<form method="POST" action="/generate">
<div class="mb-3">
<label class="form-label">LeetCode Question</label>
<textarea name="question" class="form-control" rows="4" required></textarea>
</div>
<div class="mb-3">
<label class="form-label">LeetCode Link</label>
<input type="url" name="link" class="form-control" required>
</div>
<div class="mb-3">
<label class="form-label">Solution Code</label>
<textarea name="code" class="form-control" rows="10" required></textarea>
</div>
<button type="submit" class="btn btn-primary">Generate & Save</button>
</form>
{% if result %}
<hr>
<h4>✅ Saved to Obsidian:</h4>
<p><b>{{ filename }}</b></p>
<pre style="white-space: pre-wrap; background: #f8f9fa; padding: 1em;">{{ result }}</pre>
{% endif %}
</body></html>
"""

def generate_explanation(question_text, question_link, solution_code):
    prompt = f"""
You are given a LeetCode problem, its link, and a solution code.

Problem:
{question_text}

Link: {question_link}

Solution Code:
{solution_code}

The code contains comments like 'Approach 1', 'Approach 2', ... 'Approach n' 
which indicate different methods I tried before finalizing the solution.

Task:
Write a well-structured explanation in first-person perspective
as if I am describing:
- How I approached the problem
- The different approaches I considered
- Why I finally chose the last approach
- Mention that the code is included with comments for clarity.

Output should be clean Markdown with sections:
# Title (Problem name)
## Problem Statement
## My Approach
## Final Solution (with code in fenced block)
"""
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(prompt)
    return response.text

def extract_problem_name(link: str) -> str:
    match = re.search(r"problems/([\w-]+)/", link)
    if match: return match.group(1).replace("-", " ").title()
    return "LeetCode_Solution"

def save_to_obsidian(problem_name, markdown_content):
    safe_filename = problem_name.replace(" ", "_")
    vault_path = os.getenv("OBSIDIAN_VAULT")
    os.makedirs(vault_path, exist_ok=True)
    file_path = os.path.join(vault_path, f"{safe_filename}.md")
    with open(file_path, "w") as f: f.write(markdown_content)
    return file_path

from flask import Flask
@app.route("/", methods=["GET"])
def home(): return render_template_string(HTML_TEMPLATE)
@app.route("/generate", methods=["POST"])
def generate():
    question = request.form["question"]
    link = request.form["link"]
    code = request.form["code"]
    explanation_md = generate_explanation(question, link, code)
    problem_name = extract_problem_name(link)
    saved_file = save_to_obsidian(problem_name, explanation_md)
    return render_template_string(HTML_TEMPLATE, result=explanation_md, filename=saved_file)

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5055))
    app.run(host="127.0.0.1", port=port)
EOF
fi

# --- Environment file ---
mkdir -p "$APP_DIR/.config"
cat > "$APP_DIR/.config/leetcode-to-obsidian.env" <<EOF
GEMINI_API_KEY=$GEMINI_API_KEY
OBSIDIAN_VAULT=$OBSIDIAN_VAULT
PORT=$PORT
EOF

# --- systemd service ---
mkdir -p "$APP_DIR/logs"
LOG_FILE="$APP_DIR/logs/app.log"

SERVICE_FILE="/etc/systemd/system/$APP_NAME.service"
sudo bash -c "cat > $SERVICE_FILE" <<EOF
[Unit]
Description=LeetCode to Obsidian Exporter
After=network.target

[Service]
User=positron
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/python $APP_DIR/app.py
EnvironmentFile=$APP_DIR/.config/leetcode-to-obsidian.env
Restart=always
StandardOutput=append:$LOG_FILE
StandardError=append:$LOG_FILE

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable $APP_NAME
sudo systemctl restart $APP_NAME

# --- Interactive alias / nginx setup ---
echo "How do you want to access the app?"
echo "1) Local alias (http://leetcode-to-obsidian:5055)"
echo "2) NGINX reverse proxy (no port in URL)"
read -p "Choose 1 or 2 [1]: " choice
choice=${choice:-1}

if [ "$choice" == "2" ]; then
    if ! command -v nginx &> /dev/null; then
        read -p "NGINX not found. Install it? [y/N]: " install_nginx
        if [[ "$install_nginx" =~ ^[Yy]$ ]]; then
            sudo apt update && sudo apt install -y nginx
        else
            echo "Falling back to local alias..."
            choice=1
        fi
    fi
fi

if [ "$choice" == "1" ]; then
    echo "127.0.0.1   leetcode-to-obsidian" | sudo tee -a /etc/hosts
    echo "✅ Access your app at http://leetcode-to-obsidian:5055"
else
    # setup nginx reverse proxy
    NGINX_CONF="/etc/nginx/sites-available/$APP_NAME"
    sudo bash -c "cat > $NGINX_CONF" <<EOF
server {
    listen 80;
    server_name leetcode-to-obsidian;

    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
EOF
    sudo ln -sf $NGINX_CONF /etc/nginx/sites-enabled/
    sudo systemctl restart nginx
    echo "127.0.0.1   leetcode-to-obsidian" | sudo tee -a /etc/hosts
    echo "✅ Access your app at http://leetcode-to-obsidian"
fi

echo "Logs available at $LOG_FILE"
echo "Notes saved in $OBSIDIAN_VAULT"
