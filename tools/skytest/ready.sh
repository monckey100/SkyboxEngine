# waits until the client is in game (not only: has been once)
cd "$(dirname "$0")"; for i in $(seq 1 80); do sleep 2; python rcon.py list 2>/dev/null | grep -q SkyTest && break; done; sleep 6; python rcon.py "skyboxengine skystyle SkyTest baked" > /dev/null; sleep 4
