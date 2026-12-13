# Resolve Converter para Fedora

**¿Tu vídeo se reproduce en Fedora, pero DaVinci Resolve no lo importa, muestra «Media Offline» o lo abre sin sonido?** Algunos teléfonos y cámaras graban vídeo H.264 o H.265 (HEVC) con audio AAC. Según la edición de Resolve, la plataforma y el hardware, el editor puede no leer alguna de esas pistas. Cambiar la extensión de `.mp4` a `.mov` no cambia los códecs.

Resolve Converter usa FFmpeg para generar una **copia de edición MOV con vídeo DNxHR y audio PCM a 48 kHz**. Trabaja en local, conserva los originales y mantiene las subcarpetas. Después de editar, también convierte tu máster a MP4 para publicar. Puedes cerrar la ventana mientras continúa la cola.

| Si quieres… | Usa… | Resultado |
|---|---|---|
| Probar un vídeo antes de editar | [Elegir vídeos](#primera-prueba) | Un MOV en `Listos` |
| Preparar una grabación entera | [Elegir carpeta](#lotes) | Una copia de la estructura de carpetas |
| Convertir mientras haces otra cosa | [Carpeta automática](#lotes) | Procesamiento en segundo plano al copiar a `Entrada` |
| Publicar la edición terminada | [Compartir](#compartir) | Un MP4 en `Exportados` |

**Si Resolve se cierra incluso con un proyecto vacío o no detecta tu gráfica**, consulta la [guía de instalación y diagnóstico de DaVinci Resolve en Fedora](FEDORA.md). El conversor se instala por separado y funciona incluso si aún no tienes el editor.

## Instalar el conversor

Instrucciones para Fedora con DNF y systemd de usuario (probado en Fedora 43). Usa Python del sistema, GTK ≥ 4.12 y libadwaita ≥ 1.5. Puedes instalar esas bibliotecas en KDE Plasma sin cambiar de escritorio. **No necesitas Wofi ni Rofi.**

### 1. Instala las dependencias

Abre una terminal desde tu sesión gráfica y ejecuta:

```bash
sudo dnf install git python3 python3-gobject gtk4 libadwaita libnotify lsof util-linux-core desktop-file-utils xdg-user-dirs
```

### 2. Comprueba FFmpeg

El siguiente comando debe mostrar una línea por cada uno de los cinco codificadores:

```bash
ffmpeg -hide_banner -encoders | grep -E ' (dnxhd|pcm_s16le|aac|libx264|libx265) '
```

Si falta FFmpeg o alguno de los cinco codificadores, consulta [RPM Fusion: configuración](https://rpmfusion.org/Configuration) y [multimedia](https://rpmfusion.org/Howto/Multimedia). Una vez habilitado el repositorio Free, usa `sudo dnf install ffmpeg` si no tienes FFmpeg, o `sudo dnf swap ffmpeg-free ffmpeg --allowerasing` si tienes la variante `ffmpeg-free`. Revisa la transacción que propone DNF antes de confirmar.

### 3. Descarga e instala

Ejecuta estos comandos **sin sudo**. Si descargaste el ZIP de GitHub, descomprímelo, abre una terminal en la carpeta que contiene `install.sh` y ejecuta solo la última línea.

```bash
git clone https://github.com/Hytsigo/Resolve-Converter.git
cd Resolve-Converter
bash install.sh
```

El instalador copia el programa a `~/.local/share/resolve-converter`, registra un acceso de escritorio estándar y activa la cola y la vigilancia de `Entrada`. Al terminar verás dos líneas `active`.

### 4. Abre Resolve Converter

- **GNOME:** pulsa `Super`, escribe `Resolve Converter` y pulsa `Intro`.
- **KDE Plasma:** abre el menú de aplicaciones o pulsa `Alt + Espacio` y busca `Resolve Converter`.
- **Otros escritorios:** busca el nombre en el menú de aplicaciones. Si el acceso tarda en aparecer, usa el comando directo de abajo. Funciona también sin menú.

```bash
/usr/bin/python3 "$HOME/.local/share/resolve-converter/app.py"
```

## Primera prueba

1. Elige un clip corto de 5 a 10 segundos. DNxHR puede ocupar mucho más espacio que el vídeo comprimido del teléfono.
2. En **Destino**, selecciona **Editar en Resolve · MOV**. En **Perfil**, deja **Equilibrado · DNxHR SQ** y deja **Proyecto** vacío.
3. Pulsa **Elegir vídeos**, selecciona el original y revisa la ruta de salida y el espacio estimado. Pulsa **Convertir**.
4. Espera a que el estado pase de **Convirtiendo** a **Verificando** y después a **Listo**. Pulsa el icono de carpeta del resultado para abrir su ubicación en Archivos, Dolphin o tu gestor predeterminado.
5. En Resolve, abre un proyecto, pulsa `Ctrl + I` e importa **la copia `.mov`** de `Listos`. Reproduce el principio y el final. Comprueba que tienes imagen, sonido y sincronía antes de convertir un lote grande.

## Lotes

### Mantener juntos los clips de una grabación

1. Elige **Editar en Resolve · MOV → Equilibrado**. Deja **Proyecto** vacío.
2. Pulsa **Elegir carpeta** y selecciona `Viaje`. También puedes arrastrar la carpeta a la ventana.
3. Revisa la ruta, los perfiles y el espacio estimado. Pulsa **Convertir**.
4. Cuando veas **Listo**, abre la carpeta desde el historial e importa los MOV en Resolve. Comprueba imagen, sonido y sincronía antes de editar todo el lote.

```text
Carpeta seleccionada             Vídeos/Resolve/Listos/
Viaje/                           └── Viaje/
├── Día 1/                           ├── Día 1/
│   └── IMG_001.MOV                  │   └── IMG_001_SQ.mov
└── Día 2/                           └── Día 2/
    └── IMG_001.MOV                      └── IMG_001_SQ.mov
```

**Modo automático:** copia `Viaje` a `Resolve/Entrada/`. Se obtiene el mismo árbol en `Resolve/Listos/`. El servicio revisa la carpeta cada ocho segundos, espera que el archivo deje de cambiar y comprueba si hay procesos escribiendo. Para transferencias con pausas largas, completa la copia fuera de Entrada y después mueve allí la carpeta. Puedes desactivar la vigilancia en Ajustes.

La carpeta de trabajo está en el directorio de vídeos de XDG (`xdg-user-dir VIDEOS`); se respeta `~/Vídeos/Resolve/Entrada` si ya existe. El botón de carpeta en la cabecera abre la ubicación real.

| Selección | Resultado dentro de `Resolve/` |
|---|---|
| Archivo suelto fuera de Entrada | `Listos/clip_SQ.mov` |
| Carpeta `Viaje`, proyecto vacío | `Listos/Viaje/…` |
| `Entrada/Viaje/Cámara A/clip.mp4` | `Listos/Viaje/Cámara A/clip_SQ.mov` |
| Carpeta `Viaje`, proyecto `Documental` | `Documental/Convertidos/Viaje/…` |
| Compartir una carpeta de másteres | `Exportados/Nombre de carpeta/…` o `Proyecto/Exportados/Nombre de carpeta/…` |

Se crean carpetas con vídeos procesables. Se omiten archivos ocultos en el recorrido y carpetas vacías. Si eliges dos carpetas raíz del mismo nombre se usa el mismo destino: utiliza proyectos distintos para separarlas. Los nombres ocupados reciben sufijos `_2`, `_3`…; no se sobrescriben. La cola detecta repeticiones del mismo original, versión, perfil y carpeta de salida. Las conversiones anteriores conservan su ubicación para mantener los enlaces de los proyectos.

## Qué perfil elegir

| Perfil de edición | Uso |
|---|---|
| LB | Copia ligera, con más compresión. Conserva los originales para el acabado. |
| SQ | Punto de partida para material SDR de 8 bits. Pasa automáticamente a HQX en fuentes detectadas como HDR o de más de 8 bits. |
| HQ | Mayor tasa de datos para material de 8 bits. |
| HQX | Vídeo 4:2:2 de 10 bits. Configura el espacio de color del proyecto en Resolve. |

La conversión normaliza la frecuencia a una tasa constante, lo que puede duplicar o descartar fotogramas en grabaciones variables. La salida de edición es PCM de 16 bits. No se conservan todas las pistas de datos ni los metadatos dinámicos Dolby Vision. No se realiza mapeo automático de HDR a SDR. Para HDR detectado se admite HQX o HEVC.

**Espacio:** como referencia, un minuto de UHD 60 fps en SQ puede ocupar unos 8,7 GB. Se comprueba la estimación por trabajo y se reservan 5 GiB. La papelera libera espacio al vaciarse; si quitas una copia en uso, Resolve puede mostrar «Media Offline».

## Compartir

1. En la página **Entrega** de Resolve, exporta la edición a un archivo QuickTime con DNxHR y audio PCM. Guarda el máster fuera de `Entrada`.
2. En Resolve Converter cambia **Destino** a **Compartir · MP4**. Para máxima compatibilidad usa H.264. También hay H.265, Full HD, YouTube, Instagram, TikTok y WhatsApp. Los perfiles verticales encajan el contenido en 1080 × 1920 sin recortarlo.
3. Pulsa **Elegir vídeos**, selecciona el máster y pulsa **Convertir**. Con **Proyecto** vacío, encontrarás el MP4 con audio AAC en `Exportados`. Reprodúcelo antes de publicarlo.

## Mantenimiento y diagnóstico

```bash
systemctl --user status resolve-entrada.service resolve-converter.service
journalctl --user -u resolve-entrada -u resolve-converter -n 60 --no-pager
```

- **Entrada no reacciona:** revisa el interruptor en Ajustes. Si un archivo produjo un error, pulsa Reintentar en el historial. Una entrada sin cambios no se procesa dos veces automáticamente.
- **Conversión detenida:** revisa el espacio y la información del trabajo. Una pausa en curso conserva el proceso. Después de reiniciar el equipo, el trabajo interrumpido se vuelve a codificar desde el principio.
- **Abrir Resolve no funciona:** el botón busca `com.blackmagicdesign.resolve.desktop`. Si tu instalación tiene otro nombre, abre el editor desde el menú. La conversión funciona independientemente de ese acceso.
- **DNxHR no aparece en Resolve:** revisa que el trabajo esté Listo, que haya pista de vídeo y que Resolve tenga acceso a la ruta. Consulta [diagnóstico de GPU y códecs](FEDORA.md).

### Actualizar

Si instalaste con Git, espera a que termine la cola, cierra la ventana y ejecuta en la carpeta del repositorio:

```bash
git pull --ff-only
bash install.sh
```

### Para contribuir

`app.py` contiene la interfaz; `engine.py` analiza los archivos, organiza rutas, vigila Entrada y ejecuta FFmpeg. Los procesos coordinan los trabajos mediante SQLite en `~/.local/state/resolve-converter/jobs.sqlite`. Cada salida se valida con FFprobe y decodificación antes de publicarse. Usa un disco local con soporte de enlaces duros para las salidas.

```bash
/usr/bin/python3 check.py
```

La prueba genera vídeos sintéticos en un directorio temporal, usa una cola independiente y verifica carpetas, duplicados, controles y los once perfiles. Requiere al menos 5 GiB libres además del espacio de prueba. Para reportar errores incluye versión de Fedora, versión de FFmpeg, perfil y mensaje de error; elimina nombres personales y rutas privadas del registro.

### Desinstalar el conversor

Cierra la ventana y termina la cola. Estos comandos conservan el historial, los originales y los vídeos generados:

```bash
systemctl --user disable --now resolve-entrada.service resolve-converter.service
rm -f ~/.config/systemd/user/{resolve-entrada,resolve-converter}.service
rm -f ~/.local/share/applications/org.resolveconverter.App.desktop
rm -f ~/.local/share/resolve-converter/{app,engine,check}.py
systemctl --user daemon-reload
update-desktop-database ~/.local/share/applications
```

Proyecto comunitario independiente. DaVinci Resolve pertenece a Blackmagic Design. El instalador del editor se descarga por separado desde su sitio oficial.
