# copies the baked sky files + plugin jar into the local sky server and a loose resource pack for the test client
SP="$(cd "$(dirname "$0")" && pwd)"; R="/c/Users/Admin/Desktop/Minecraft Mods/GIT SERVER/DepartedServer-release/server/plugins"
D="$SP/cli/resourcepacks/dev"; rm -rf "$D"; mkdir -p "$D/assets/skyboxengine"
echo '{"pack":{"description":"sky","min_format":75,"max_format":999,"pack_format":75}}' > "$D/pack.mcmeta"
for k in textures/item models/item items; do mkdir -p "$D/assets/skyboxengine/$k/baked"; cp -r "$R/DepartedPacks/assets/assets/skyboxengine/$k/baked/." "$D/assets/skyboxengine/$k/baked/"; done
cp "$R"/SkyboxEngine/baked/*.yml "$SP/skysrv/plugins/SkyboxEngine/baked/"
cp /c/Users/Admin/Documents/minecraftplugins/SkyboxEngine/build/libs/SkyboxEngine-1.3.jar "$SP/skysrv/plugins/" 2>/dev/null
