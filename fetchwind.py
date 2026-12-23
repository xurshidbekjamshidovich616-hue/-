"""Open-Meteo'дан уч модел маълумотини олиб, wind.json ёзади."""
import json, math, statistics, time
import requests

MODELS = ["ecmwf_ifs025", "gfs_seamless", "icon_seamless"]
# index.html'даги G тўри билан бир хил бўлиши шарт
S, W, STEP, NY, NX = 36.5, 55.5, 0.25, 41, 73
FRAMES = 33   # 4 кун: саҳифа жорий вақтдан бошлаб 3 кунни кўрсатади
BATCH = 100
PARTS = 4      # юклаш 4 қисмга бўлинади, орада танаффус

def get(params):
    for attempt in range(5):
        try:
            r = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=60)
            if r.status_code == 200:
                return r.json()
            print("HTTP", r.status_code, r.text[:200])
        except requests.RequestException as e:
            print(e)
        time.sleep(65)
    raise SystemExit("Маълумот олинмади")

def med(a):
    return round(statistics.median(a), 2) if a else None

def main():
    pts = [(S + y * STEP, W + x * STEP) for y in range(NY) for x in range(NX)]
    res = []
    size = math.ceil(len(pts) / PARTS)
    for part in range(PARTS):
        chunk = pts[part * size:(part + 1) * size]
        for i in range(0, len(chunk), BATCH):
            p = chunk[i:i + BATCH]
            j = get({
                "latitude": ",".join(str(a) for a, _ in p),
                "longitude": ",".join(str(b) for _, b in p),
                "hourly": "wind_speed_10m,wind_direction_10m,wind_gusts_10m",
                "models": ",".join(MODELS), "wind_speed_unit": "ms",
                "timeformat": "unixtime", "past_days": 1, "forecast_days": 6,
            })
            res += j if isinstance(j, list) else [j]
            time.sleep(15)   # дақиқалик лимитга сиғиш учун
        print(f"Қисм {part + 1}/{PARTS}: {len(res)} нуқта")
        if part < PARTS - 1:
            time.sleep(60)

    all_t = res[0]["hourly"]["time"]
    i0 = all_t.index(int(time.time()) // 10800 * 10800)
    times = [all_t[i0 + n * 3] for n in range(FRAMES)]
    frames = []
    for n in range(FRAMES):
        i, frame = i0 + n * 3, []
        for r in res:
            h, u, v, g = r["hourly"], [], [], []
            for m in MODELS:
                s, d = h[f"wind_speed_10m_{m}"][i], h[f"wind_direction_10m_{m}"][i]
                if s is not None and d is not None:
                    u.append(-s * math.sin(math.radians(d)))
                    v.append(-s * math.cos(math.radians(d)))
                gs = [x for x in h.get(f"wind_gusts_10m_{m}", [])[i - 2:i + 1] if x is not None]
                if gs:
                    g.append(max(gs))
            U, V = med(u), med(v)
            frame.append({"u": U, "v": V,
                          "s": None if U is None else round(math.hypot(U, V), 2),
                          "gmax": max(g) if g else None, "gmed": med(g)})
        frames.append(frame)

    if all(c["s"] is None for c in frames[0]):
        raise SystemExit("Бўш маълумот")
    with open("wind.json", "w") as f:
        json.dump({"at": int(time.time() * 1000), "times": times, "frames": frames}, f, separators=(",", ":"))
    print("Тайёр:", len(pts), "нуқта")

if __name__ == "__main__":
    main()
