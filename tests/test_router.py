from model_router import benchmark_all_models


results = benchmark_all_models()

print("\nRESULTS")
print("-" * 60)

for result in results:
    print(result)
