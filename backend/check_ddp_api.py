import time, requests
url = "http://localhost:8000/api/ddp/recommendations"
start = time.time()
r = requests.get(url, timeout=20)
print("status:", r.status_code)
print("time:", round(time.time() - start, 2))
print("len:", len(r.text))
print(r.text[:400])
