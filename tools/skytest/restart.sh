cd "$(dirname "$0")"; python rcon.py stop >/dev/null 2>&1; sleep 7
cp /c/Users/Admin/Documents/minecraftplugins/SkyboxEngine/build/libs/SkyboxEngine-1.3.jar skysrv/plugins/; rm -f skysrv/run.log
(bash srv.sh > /dev/null 2>&1 &); for i in $(seq 1 30); do sleep 2; grep -q "Done (" skysrv/run.log 2>/dev/null && break; done; grep -E "Done \(|ERROR" skysrv/run.log | cut -c1-200
