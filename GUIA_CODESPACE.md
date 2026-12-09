# Iniciar MOSTO para la presentación

Abre el Codespace existente desde GitHub y espera a que aparezca la terminal. La primera vez, desde la rama main, descarga el comando:

    cd /workspaces/mosto
    git pull --ff-only origin main

Cada vez que vuelvas a abrir ese Codespace, ejecuta:

    bash /workspaces/mosto/iniciar-codespace.sh

Espera a que aparezcan la respuesta de disponibilidad de Supabase y los cuatro servicios en estado running. Si Docker perdió capas durante la suspensión, el arranque puede tardar varios minutos. El script intenta recuperar los servicios existentes, conserva los contenedores que fallan al arrancar y reutiliza los datos de .traslado-local. Está preparado para la instalación de presentación, con la bodega 10 y el puerto 8000.

## Verificar las lecturas

    docker logs --since 10m --tail 10 mosto-esp32
    docker logs --since 10m --tail 1 mosto-flota
    docker logs --since 3m --tail 2 mosto-watchdog

Abre la web de Vercel y revisa la hora de la última lectura de una cuba en fermentación. El ESP32 fijo toma muestras cada cinco minutos. Comprueba en Puertos que el puerto 8000 esté público para acceder desde Vercel.

## Si el arranque se detiene

Lee el primer error. Si faltan archivos de la flota, recupera la copia privada en la carpeta de la aplicación. Si se perdieron los contenedores de donde se obtiene la configuración, proporciona DATABASE_URL y JWT_SECRET_KEY como secretos del Codespace. Conserva esas claves fuera del repositorio y los emisores locales apagados mientras la flota remota está activa.

Para cerrar el ensayo, usa Stop codespace en GitHub. La API y los sensores se reanudarán la próxima vez que ejecutes el comando de inicio.
