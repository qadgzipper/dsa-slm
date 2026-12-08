# Running DSA Tutor in GitHub Codespaces

1. The first start takes about 5-10 minutes: it installs Ollama, downloads the model from
   Hugging Face and builds the notes index. Watch progress in the "Creation log".
2. When it's done, open the **Ports** tab, right-click port **8000 (DSA Tutor app)** →
   **Port Visibility → Public**. Then copy its address (`https://...-8000.app.github.dev`).
   That link works for anyone.
3. The codespace stops after it sits idle (GitHub settings → Codespaces → Default idle timeout,
   up to 240 minutes). Visits to the app link do not count as activity, so keep this tab open
   while people use it. To restart: github.com/codespaces → your codespace → Open. The app
   starts by itself; the link stays the same.

Restart the app by hand: `pkill -f app/server.py; bash .devcontainer/start.sh`
Logs: `tail -f /tmp/dsa-tutor.log` and `/tmp/ollama.log`
