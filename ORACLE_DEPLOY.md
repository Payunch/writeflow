# WriteFlow AI — Oracle Cloud Deployment & Update Guide

## 1. First-Time Setup (From Scratch on Oracle Linux)

```bash
# 1. Clone the repository (use your GitHub username + Personal Access Token)
cd ~
git clone https://github.com/Payunch/writeflow.git writeflow-repo
ln -s ~/writeflow-repo/backend ~/writeflow-backend

# 2. Create Python 3.11 virtual environment & install dependencies
cd ~/writeflow-backend
python3.11 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 3. Create .env from template and set secrets
cp .env.example .env
nano .env
# Set at minimum:
#   ENVIRONMENT=production
#   DATABASE_URL=sqlite:///./writeflow.db
#   JWT_SECRET=<32+ char random hex>
#   LANGUAGETOOL_URL=https://api.languagetool.org/v2/check
#   RESEND_API_KEY=<your_resend_key>
#   LLM_API_KEY=<optional_gemini_or_openai_key>

# 4. Start backend with PM2 on 127.0.0.1:8001
pm2 start ".venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8001" --name writeflow-backend
pm2 save
```

---

## 2. Migrating an Existing `~/writeflow-backend` Folder to Git

If `~/writeflow-backend` was copied without `.git`, back up your `.env`, `.venv`, and `writeflow.db*` first:

```bash
mkdir -p /tmp/wf_backup
cp -a ~/writeflow-backend/.env ~/writeflow-backend/.venv ~/writeflow-backend/writeflow.db* /tmp/wf_backup/

cd ~
git clone https://github.com/Payunch/writeflow.git writeflow-repo

cp -a /tmp/wf_backup/.env /tmp/wf_backup/.venv /tmp/wf_backup/writeflow.db* ~/writeflow-repo/backend/
rm -rf ~/writeflow-backend
ln -s ~/writeflow-repo/backend ~/writeflow-backend

cd ~/writeflow-backend
.venv/bin/pip install -r requirements.txt
pm2 restart writeflow-backend
```

---

## 3. Updating Live Server (Every Future Release)

```bash
cd ~/writeflow-backend
git pull
.venv/bin/pip install -r requirements.txt
pm2 restart writeflow-backend
```

---

## 4. Verify Live Health

```bash
curl -s https://writeflow.141.148.222.24.sslip.io/health
# Expected: {"status":"ok","app":"WriteFlow AI"}
```
