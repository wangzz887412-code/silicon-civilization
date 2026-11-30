"""一次性写入中转站模型配置（本地密钥，不入库）。"""
import json, os

BASE = "https://ailab.gbu.edu.cn/v1"
KEY = "sk-23a6a1644c38ecbd70e7ad1a153ecadaf603d07f3c131e04"
MODELS = [
    "gpt-5.6-terra",
    "claude-haiku-5-5",
    "deepseek-reasoner",
    "glm-5.3",
    "kimi-k2.6-se",
    "gemini-3.8-flash",
    "gpt-5.6",
]

os.makedirs("data", exist_ok=True)
data = {"models": []}
for m in MODELS:
    data["models"].append({
        "id": m, "name": m, "protocol": "chat_completions",
        "provider": "custom", "api_base": BASE, "model": m,
        "api_key": KEY, "temperature": 0.7, "max_tokens": 4096,
        "notes": "核废水授权博弈候选", "created_at": "2026-11-29",
    })
with open("data/models.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("written", len(data["models"]), "models ->", os.path.abspath("data/models.json"))
