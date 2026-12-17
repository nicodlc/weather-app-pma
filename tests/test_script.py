import httpx
import os
import time
import json

url = "http://localhost:8080"
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(here + "/downloads", exist_ok=True)

c = httpx.Client(timeout=60)

print("Testing a weather call")
r = c.get(url + "/api/weather/conditions?location=austin,tx&from=2025-06-01&to=2025-06-02&interval_hours=12")
print(r.status_code)
print(r.text[:200])
if r.status_code != 200:
    print("weather broke :[")

print("Testing a search then save to db")
r = c.post(url + "/api/searches", json={"location": "austin,tx", "start_date": "2025-06-01", "end_date": "2025-06-02", "interval_hours": 12})
print(r.status_code, r.json()["cached"])
sid = r.json()["id"]
r = c.post(url + "/api/searches/" + sid + "/save", json={"note": "first note"})
print(r.status_code)
qid = r.json()["id"]
print("saved", qid)

print("Testing an update")
r = c.patch(url + "/api/queries/" + qid, json={"note": "updated note"})
print(r.status_code)
print(r.json()["note"])
r = c.get(url + "/api/queries/saved/" + qid)
print(r.status_code)
if r.json()["note"] == "updated note":
    print("update worked")
else:
    print("update DID NOT work")

print("Testing a delete from db")
r = c.delete(url + "/api/queries/" + qid)
print(r.status_code)
r = c.get(url + "/api/queries/saved/" + qid)
print(r.status_code)
if r.status_code == 404:
    print("its gone")
r = c.delete(url + "/api/queries/" + qid)
print(r.status_code)

print("Testing 2 other queries or data that is saved on db")
time.sleep(1)
r = c.post(url + "/api/queries", json={"location": "seattle,wa", "start_date": "2025-06-01", "end_date": "2025-06-02", "interval_hours": 24, "note": "seattle"})
print(r.status_code)
a = r.json()["id"]
time.sleep(1)
r = c.post(url + "/api/queries", json={"location": "miami,fl", "start_date": "2025-06-01", "end_date": "2025-06-01", "interval_hours": 6, "note": "miami"})
print(r.status_code)
b = r.json()["id"]
print(a, b)

print("Getting the saved files from db")
r = c.get(url + "/api/queries/saved")
print(r.status_code)
x = r.json()
print(len(x), "saved")
for i in x:
    print(i["search_text"], i["note"], i["reading_count"])
r = c.get(url + "/api/queries/saved/" + a)
print(r.status_code, r.json()["place"]["name"], len(r.json()["readings"]))
r = c.get(url + "/api/queries/saved/" + b)
print(r.status_code, r.json()["place"]["name"], len(r.json()["readings"]))

print("Finally testing exports, downloading to /tests")
r = c.get(url + "/api/queries/export?format=csv")
print(r.status_code)
f = open(here + "/downloads/export.csv", "w")
f.write(r.text)
f.close()
print(len(r.text.split("\n")), "csv lines")

r = c.get(url + "/api/queries/export?format=json")
print(r.status_code)
f = open(here + "/downloads/export.json", "w")
f.write(r.text)
f.close()
print(len(json.loads(r.text)["data"]), "json items")

r = c.get(url + "/api/queries/export?format=xml")
print(r.status_code)
print(r.text)

print("Cleanup just in case")
c.delete(url + "/api/queries/" + a)
c.delete(url + "/api/queries/" + b)

print("done")
