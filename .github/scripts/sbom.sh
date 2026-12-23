#!/usr/bin/env bash
# Genera un SBOM CycloneDX completo (NuGet, npm y GitHub Actions) de un checkout del repositorio.
#   uso: sbom.sh <directorio-del-checkout> <fichero-salida.cdx.json> <ruta-a-syft>
set -euo pipefail
src=$1 out=$2 syft=$3

# NuGet: syft lee los packages.lock.json (paquetes directos y transitivos exactos). Se fuerza el
# lockfile por si el checkout es anterior a Directory.Build.props.
dotnet restore "$src/WorkSpaceManager.sln" -p:RestorePackagesWithLockFile=true -v q >/dev/null

# npm: los frontends no versionan package-lock.json; se resuelve sin instalar nada.
for app in WebApp MobileApp; do
  dir="$src/WorkSpaceManager_FullStack/src/$app"
  if [ ! -f "$dir/package-lock.json" ]; then
    (cd "$dir" && npm install --package-lock-only --ignore-scripts --legacy-peer-deps --no-audit --no-fund >/dev/null) \
      || echo "aviso: no se pudieron resolver las dependencias npm de $app"
  fi
done

"$syft" "dir:$src" -o "cyclonedx-json=$out" -q
