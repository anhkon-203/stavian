import requests

# Test Intelligence API
print("=== Testing Intelligence API ===")
try:
    r = requests.get('http://localhost:8000/api/intelligence/status', timeout=10)
    print(f"Intelligence Status: {r.status_code}")
    print(f"Response: {r.text[:500]}")
except Exception as e:
    print(f"Intelligence Status Error: {e}")

print()

# Test Data Lake API
print("=== Testing Data Lake API ===")
try:
    r = requests.get('http://localhost:8000/api/data-lake/summary', timeout=10)
    print(f"Data-lake summary: {r.status_code}")
    print(f"Response: {r.text[:500]}")
except Exception as e:
    print(f"Data-lake summary Error: {e}")

try:
    r = requests.get('http://localhost:8000/api/data-lake/prices', timeout=10)
    print(f"Data-lake prices: {r.status_code}")
    print(f"Response: {r.text[:500]}")
except Exception as e:
    print(f"Data-lake prices Error: {e}")

print()

# Test Alerts API
print("=== Testing Alerts API ===")
try:
    r = requests.get('http://localhost:8000/api/alerts/from-log', timeout=10)
    print(f"Alerts from-log: {r.status_code}")
    print(f"Response: {r.text[:500]}")
except Exception as e:
    print(f"Alerts from-log Error: {e}")

print()

# Check what routes exist
print("=== Testing OpenAPI docs ===")
try:
    r = requests.get('http://localhost:8000/openapi.json', timeout=10)
    if r.status_code == 200:
        data = r.json()
        paths = list(data.get('paths', {}).keys())
        print(f"Available paths (first 20): {paths[:20]}")
        # Filter for intelligence and data-lake paths
        int_paths = [p for p in paths if 'intelligence' in p.lower()]
        dl_paths = [p for p in paths if 'data-lake' in p.lower() or 'data_lake' in p.lower()]
        print(f"Intelligence paths: {int_paths}")
        print(f"Data-lake paths: {dl_paths}")
except Exception as e:
    print(f"OpenAPI Error: {e}")
