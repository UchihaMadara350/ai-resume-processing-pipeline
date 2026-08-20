import time

from config import client


MODEL_POOL = [
    "dots-studio/dots-3-note-preview:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "z-ai/glm-5.2:free",
    "liquid/lfm-2.5-2.6b:free",
    "nvidia/nemotron-nano-9b-v2:free",
    "nvidia/nemotron-3-nano-30b-a3b:free",
    "openai/gpt-oss-20b:free",
]


def benchmark_model(model):
    start = time.perf_counter()

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": "Reply with exactly: PING"
                }
            ],
            max_tokens=100,
            timeout=15.0,
        )

        elapsed = time.perf_counter() - start
        content = response.choices[0].message.content

        return {
            "model": model,
            "success": content is not None,
            "latency": round(elapsed, 2),
            "response": content,
        }

    except Exception as error:
        elapsed = time.perf_counter() - start

        return {
            "model": model,
            "success": False,
            "latency": round(elapsed, 2),
            "error": str(error),
        }


def benchmark_all_models():
    results = []

    for model in MODEL_POOL:
        print(f"Testing {model}...")

        result = benchmark_model(model)
        results.append(result)

        if result["success"]:
            print(f"  ✓ {result['latency']}s")
        else:
            print(f"  ✗ {result['latency']}s")

    return results
