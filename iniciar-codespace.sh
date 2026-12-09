#!/usr/bin/env bash
# Inicio de la instalación de presentación en el Codespace existente.
set -euo pipefail
cd "$(dirname "$0")/Fase 3/Evidencias Proyecto/Evidencias de sistema/Aplicacion"
dir="$PWD/.traslado-local"
for f in supabase-ca.crt "$dir/fleet/fleet.json" "$dir/fleet/device-keys.env" "$dir/emitter/emitter.sqlite"; do
  [[ -s "$f" ]] || { echo "Falta $f. Restaura la copia de la flota antes de continuar."; exit 1; }
done
[[ -n "$(find "$dir/assigned" -name device.key -print -quit)" ]] || { echo "Faltan las claves de los ESP32."; exit 1; }
for i in {1..30}; do docker info >/dev/null 2>&1 && break; sleep 2; done
docker info >/dev/null
umask 077
cfg=$(mktemp)
trap 'rm -f "$cfg"' EXIT
# Preferir los secretos del Codespace; recuperar los existentes al migrar.
if [[ -n "${DATABASE_URL:-}" && -n "${JWT_SECRET_KEY:-}" ]]; then
  printf 'DATABASE_URL=%s\nJWT_SECRET_KEY=%s\n' "$DATABASE_URL" "$JWT_SECRET_KEY" > "$cfg"
else
  for old in mosto-api mosto-api-anterior mosto-watchdog mosto-esp32; do
    if docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$old" 2>/dev/null |
      grep -E '^(DATABASE_URL|JWT_SECRET_KEY)=.+' > "$cfg" && [[ $(wc -l < "$cfg") -eq 2 ]]; then break; fi
  done
fi
for key in DATABASE_URL JWT_SECRET_KEY; do
  grep -q "^$key=." "$cfg" || { echo "Configura $key como secreto del Codespace y reanúdalo."; exit 1; }
done
printf 'MOSTO_ENV=production\nPGSSLROOTCERT=/run/mosto/ca.crt\n' >> "$cfg"
docker network inspect mosto-red >/dev/null 2>&1 || docker network create mosto-red
image=''
ensure_image() {
  [[ -z "$image" ]] || return 0
  for tag in recuperado presentacion; do
    if docker run --rm --pull=never --network none "mosto-backend:$tag" python -V; then image="mosto-backend:$tag"; return; fi
  done
  image=mosto-backend:recuperado
  docker buildx inspect mosto-builder >/dev/null 2>&1 || docker buildx create --name mosto-builder --driver docker-container
  docker buildx build --builder mosto-builder --load -t "$image" ./backend
  docker run --rm --pull=never --network none "$image" python -V
}
service() {
  local name=$1
  shift
  local options=()
  while [[ "$1" != -- ]]; do options+=("$1"); shift; done
  shift
  if docker container inspect "$name" >/dev/null 2>&1; then
    if [[ "$(docker inspect -f '{{.State.Running}}' "$name")" == true ]]; then return; fi
    if docker start "$name"; then return; fi
    ensure_image
    docker rename "$name" "$name-anterior-$(date +%s)"
  fi
  ensure_image
  docker run -d --name "$name" --restart unless-stopped --network mosto-red "${options[@]}" "$image" "$@"
}
db=(--env-file "$cfg" -v "$PWD/supabase-ca.crt:/run/mosto/ca.crt:ro")
fleet=(-v "$dir/fleet:/fleet:ro")
service mosto-api --network-alias backend -p 127.0.0.1:8000:8000 "${db[@]}" --
if [[ -z "$(docker inspect -f '{{with index .NetworkSettings.Networks "mosto-red"}}{{.NetworkID}}{{end}}' mosto-api)" ]]; then
  docker network connect --alias backend mosto-red mosto-api
fi
ready=false
for i in {1..30}; do
  if curl -fsS --max-time 5 http://127.0.0.1:8000/api/ready 2>/dev/null; then ready=true; break; fi
  sleep 2
done
echo
$ready || { echo "La API no está lista. Consulta: docker logs --tail 30 mosto-api"; exit 1; }
service mosto-esp32 "${db[@]}" "${fleet[@]}" -v "$dir/assigned:/state" -- python -u -m scripts.simulate_assigned --bodega 10 --manifest /fleet/fleet.json --state /state
service mosto-flota "${fleet[@]}" -v "$dir/emitter:/state" -- python -u -m scripts.simulate_v2 --manifest /fleet/fleet.json --env-file /fleet/device-keys.env --state /state/emitter.sqlite --batch 100 --recover-history
service mosto-watchdog "${db[@]}" -- python -u -m scripts.watchdog --interval-seconds 60
for name in mosto-api mosto-esp32 mosto-flota mosto-watchdog; do
  state=$(docker inspect -f '{{.State.Status}}' "$name")
  echo "$name: $state"
  [[ "$state" == running ]] || { echo "Consulta: docker logs --tail 30 $name"; exit 1; }
done
