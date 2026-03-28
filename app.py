import concurrent.futures
import json
import os
import re
import time

import requests
from flask import Flask, jsonify, request
from flask_cors import CORS
from openai import OpenAI

# --- CONFIGURATION ---
HISTORY_FILE = "model_history.json"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", os.getenv("API_KEY", ""))

app = Flask(__name__)
CORS(app)

# --- PERSISTENT MODEL HISTORY ---
if os.path.exists(HISTORY_FILE):
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        model_history = json.load(f)
else:
    model_history = {}

user_credits = 100


def save_model_history():
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(model_history, f, indent=2)


def get_all_models():
    try:
        response = requests.get("https://openrouter.ai/api/v1/models", timeout=10)
        response.raise_for_status()
        return response.json().get("data", [])
    except Exception:
        return []


# ================= 🧠 INTELLIGENCE LAYER =================
def classify_prompt(prompt):
    prompt = (prompt or "").lower()
    wc = len(prompt.split())

    if any(k in prompt for k in ["code", "def", "sql", "algorithm", "dp", "java", "python"]):
        return "complex"

    if any(k in prompt for k in ["in detail", "elaborate", "deep explanation"]):
        return "complex"

    match = re.search(r"(\d+)\s*words", prompt)
    if match:
        num = int(match.group(1))
        if num >= 200:
            return "complex"
        if num >= 50:
            return "medium"
        return "simple"

    if wc > 150:
        return "medium"

    return "simple"


def estimate_quality(text):
    length = len((text or "").split())
    if length > 200:
        return 1.0
    if length > 100:
        return 0.7
    return 0.4


# ================= ROUTING ENGINE =================
def get_detailed_candidates(prompt, models):
    complexity = classify_prompt(prompt)
    scored_models = []

    for m in models:
        m_id = m.get("id")
        if not m_id or "preview" in m_id:
            continue

        context = m.get("context_length", 0)
        pricing = m.get("pricing", {})
        inp_price = float(pricing.get("prompt", 0)) * 1000000
        out_price = float(pricing.get("completion", 0)) * 1000000

        score = 0

        if inp_price == 0:
            score += 50

        if complexity == "simple":
            score += 30 if inp_price == 0 else 10
        elif complexity == "medium":
            if context > 8000:
                score += 20
        elif complexity == "complex":
            if any(k in m_id.lower() for k in ["coder", "deepseek", "gemini"]):
                score += 50

        if "120b" in m_id or "405b" in m_id:
            score -= 25

        hist = model_history.get(m_id)
        if hist:
            success_rate = hist.get("success", 0) / max(1, hist.get("calls", 1))
            fail_rate = hist.get("fail", 0) / max(1, hist.get("calls", 1))
            score += success_rate * 50
            if hist.get("avg_latency", 5000) < 2000:
                score += 20
            score -= fail_rate * 30

        scored_models.append(
            {
                "Model ID": m_id,
                "Score": score,
                "Context": context,
                "Input $/1M": round(inp_price, 4),
                "Output $/1M": round(out_price, 4),
                "Raw_Score": score,
                "Raw_Cost": inp_price,
            }
        )

    return sorted(scored_models, key=lambda x: (-x["Raw_Score"], x["Raw_Cost"]))[:5]


# ================= EXECUTION ENGINE =================
def execute_with_observability(model_data, prompt):
    global user_credits

    if not OPENROUTER_API_KEY:
        return {
            "id": model_data["Model ID"],
            "status": "❌ Missing API Key",
            "text": "Set OPENROUTER_API_KEY in environment.",
            "tps": 0.0,
            "lat": "N/A",
            "tokens": 0,
            "cost": "$0.000000",
            "quality": 0,
        }

    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY)
    start_time = time.time()
    m_id = model_data["Model ID"]

    if m_id not in model_history:
        model_history[m_id] = {"success": 0, "fail": 0, "avg_latency": 0, "calls": 0}

    try:
        completion = client.chat.completions.create(
            model=m_id,
            messages=[{"role": "user", "content": f"Answer concisely. Respect prompt length. {prompt}"}],
            timeout=9.0,
        )

        lat_ms = (time.time() - start_time) * 1000
        out_tokens = completion.usage.completion_tokens
        tps = out_tokens / (lat_ms / 1000) if lat_ms > 0 else 0

        total_cost = (completion.usage.prompt_tokens / 1000000 * model_data["Input $/1M"]) + (
            out_tokens / 1000000 * model_data["Output $/1M"]
        )

        text = completion.choices[0].message.content

        h = model_history[m_id]
        h["calls"] += 1
        h["success"] += 1
        h["avg_latency"] = (h["avg_latency"] * (h["calls"] - 1) + lat_ms) / h["calls"]

        quality = estimate_quality(text)
        if total_cost < 0.001:
            user_credits += 5
        else:
            user_credits -= 2

        save_model_history()

        return {
            "id": m_id,
            "lat": f"{lat_ms:.0f} ms",
            "tokens": completion.usage.total_tokens,
            "tps": round(tps, 2),
            "cost": f"${total_cost:.6f}",
            "text": text,
            "quality": quality,
            "status": "✅ ACTIVE",
        }

    except Exception as e:
        h = model_history[m_id]
        h["calls"] += 1
        h["fail"] += 1
        h["avg_latency"] = (h["avg_latency"] * (h["calls"] - 1) + 5000) / h["calls"]
        save_model_history()

        err = str(e).lower()
        if "429" in err:
            status = "❌ Rate Limited"
        elif "timeout" in err:
            status = "❌ Latency Spike"
        else:
            status = "❌ Provider Offline"

        return {
            "id": m_id,
            "status": status,
            "text": "Failover Triggered",
            "tps": 0.0,
            "lat": "N/A",
            "tokens": 0,
            "cost": "$0.000000",
            "quality": 0,
        }


def get_cost_distribution(models):
    cost_buckets = {
        "Free (0)": 0,
        "Low (<1)": 0,
        "Medium (1-5)": 0,
        "High (>5)": 0,
    }
    for m in models:
        pricing = m.get("pricing", {})
        inp_price = float(pricing.get("prompt", 0)) * 1000000
        if inp_price == 0:
            cost_buckets["Free (0)"] += 1
        elif inp_price < 1:
            cost_buckets["Low (<1)"] += 1
        elif inp_price <= 5:
            cost_buckets["Medium (1-5)"] += 1
        else:
            cost_buckets["High (>5)"] += 1
    return cost_buckets


@app.get("/api/health")
def health():
    return jsonify({"ok": True})


@app.get("/api/overview")
def overview():
    models = get_all_models()
    return jsonify(
        {
            "cost_distribution": get_cost_distribution(models),
            "total_models": len(models),
            "user_credits": user_credits,
        }
    )


@app.post("/api/candidates")
def candidates():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    models = get_all_models()
    top = get_detailed_candidates(prompt, models)
    return jsonify({"complexity": classify_prompt(prompt), "candidates": top})


@app.post("/api/failover")
def failover():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    models = get_all_models()
    candidates_data = get_detailed_candidates(prompt, models)

    attempts = []
    final_result = None
    for model in candidates_data:
        res = execute_with_observability(model, prompt)
        attempts.append({"model": model["Model ID"], "status": res["status"]})
        if "✅" in res["status"]:
            final_result = res
            break

    return jsonify(
        {
            "complexity": classify_prompt(prompt),
            "candidates": candidates_data,
            "attempts": attempts,
            "result": final_result,
            "user_credits": user_credits,
        }
    )


@app.post("/api/battle")
def battle():
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "")
    models = get_all_models()
    candidates_data = get_detailed_candidates(prompt, models)

    with concurrent.futures.ThreadPoolExecutor() as executor:
        results = list(executor.map(lambda m: execute_with_observability(m, prompt), candidates_data))

    leaderboard = [
        {
            "Model": r["id"].split("/")[-1],
            "Status": r["status"],
            "Latency": r["lat"],
            "TPS": r["tps"],
            "Cost": r["cost"],
        }
        for r in results
    ]

    return jsonify(
        {
            "complexity": classify_prompt(prompt),
            "candidates": candidates_data,
            "results": results,
            "leaderboard": leaderboard,
            "user_credits": user_credits,
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
