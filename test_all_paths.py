import requests

print("=== Full OpenAPI paths ===")
r = requests.get('http://localhost:8000/openapi.json', timeout=10)
if r.status_code == 200:
    data = r.json()
    paths = list(data.get('paths', {}).keys())
    print(f"Total paths: {len(paths)}")
    print("\nAll paths:")
    for p in sorted(paths):
        print(f"  {p}")
