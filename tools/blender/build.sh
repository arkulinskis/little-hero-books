#!/usr/bin/env bash
# Build one 3D kit: Blender model script -> out/<kit>.glb -> compressed theme/assets/lh3d-<kit>.glb
#   bash tools/blender/build.sh hero | world | things
set -e
cd "$(dirname "$0")/../.."
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P "tools/blender/$1.py" 2>&1 | grep -vE "^(Blender|Read|INFO|[0-9:]+ \| INFO|Info:|$)" || true
node tools/3d/node_modules/@gltf-transform/cli/bin/cli.js meshopt "tools/blender/out/$1.glb" "theme/assets/lh3d-$1.glb" --level high --quantize-position 12 | tail -2
ls -la "theme/assets/lh3d-$1.glb"
