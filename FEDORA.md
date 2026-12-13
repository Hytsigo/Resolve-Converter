# DaVinci Resolve en Fedora: desde el instalador hasta el primer vídeo

Guía comunitaria para Fedora 43 x86_64 y Resolve Free 21.2.1. Las secciones de Radeon integrada y Mesa Rusticl son opcionales. Fedora no es la distribución de referencia de Blackmagic. Comprueba los requisitos de tu versión en el [centro de soporte oficial](https://www.blackmagicdesign.com/support/family/davinci-resolve-and-fusion). El rendimiento de una GPU integrada depende de la memoria disponible y del controlador.

## 1. Comprobar la aceleración antes de instalar

```bash
sudo dnf install glx-utils clinfo unzip
glxinfo -B
clinfo -l
```

Busca el modelo físico en `OpenGL renderer` y, para OpenCL, un dispositivo de GPU. `llvmpipe` indica renderizado por CPU. En Wayland, si no tienes servidor X disponible, instala `xorg-x11-server-Xwayland` y comprueba que tu compositor lo permite. Si usas NVIDIA con CUDA, sigue las indicaciones del fabricante y omite los pasos de Radeon.

## 2. Instalar el editor en tu cuenta

1. Si estás actualizando, haz una copia de tus bibliotecas de proyectos y exporta los proyectos importantes desde el gestor de Resolve.
2. Descarga la edición Linux que corresponda a tu licencia en [Blackmagic Design](https://www.blackmagicdesign.com/products/davinciresolve). Descomprime el ZIP. Lee `Linux_Installation_Instructions.html` y los términos incluidos.
3. Abre una terminal dentro del directorio extraído. Estos comandos usan el nombre exacto del instalador Free probado. Para otra versión ajusta `RUN` y `DR` y comprueba que `--help` ofrece `-n` y `-C`.

```bash
RUN=./DaVinci_Resolve_21.2.1_Linux.run
DR="$HOME/.local/resolve-21.2.1"
chmod u+x "$RUN"
"$RUN" --help
"$RUN" -i -n -C "$DR"
```

`-i` usa el instalador de terminal, `-n` evita la instalación como administrador y `-C` especifica la carpeta. Si eliges la instalación del sistema, la ruta habitual es `/opt/resolve`. En los pasos siguientes usa el valor de `DR` que te corresponda.

**Si el instalador solo reclama `zlib`:** comprueba `rpm -q --whatprovides 'libz.so.1()(64bit)'`. En el equipo de referencia la proveía `zlib-ng-compat`. Si está presente y has verificado el resto de dependencias, puedes repetir el comando con `SKIP_PACKAGE_CHECK=1 "$RUN" -i -n -C "$DR"`. Esa variable omite todas las comprobaciones del instalador, no instala bibliotecas.

## 3. Abrir el editor y comprobar la GPU

```bash
QT_QPA_PLATFORM=xcb "$DR/bin/resolve"
```

Completa la bienvenida, abre un proyecto vacío, guárdalo y vuelve a abrirlo. En **Preferencias → Sistema → Memoria y GPU**, prueba primero la detección automática. Para la Radeon, si aparece pero no se selecciona, desactiva Auto, elige OpenCL y marca la GPU. Guarda y reinicia. Si no aparece en la lista, revisa `clinfo` antes de cambiar preferencias.

El registro de Resolve ayuda a diferenciar detección, creación del contexto y fallos al entrar en un proyecto:

```bash
LOG="$HOME/.local/share/DaVinciResolve/logs/ResolveDebug.txt"
grep -E 'GPUConfig|Created OpenCL context|MainPlayer|CRASH DUMP|Signal Number|libProResRAW|libRusticl' "$LOG"
```

### Solo AMD Mesa: probar Rusticl sin modificar el OpenCL del sistema

Si la ruta predeterminada no reconoce la GPU o da problemas, prueba un directorio de controladores exclusivo para Resolve:

```bash
sudo dnf install mesa-libOpenCL
mkdir -p "$DR/icd"
printf '%s\n' /usr/lib64/libRusticlOpenCL.so.1 > "$DR/icd/rusticl.icd"
OCL_ICD_VENDORS="$DR/icd" RUSTICL_ENABLE=radeonsi clinfo -l
OCL_ICD_VENDORS="$DR/icd" RUSTICL_ENABLE=radeonsi QT_QPA_PLATFORM=xcb "$DR/bin/resolve"
```

Debe aparecer la plataforma `rusticl` y la Radeon. Si aparecen errores de símbolos de GLib, Pango o GIO, prueba las bibliotecas de Fedora **solo para este proceso**:

```bash
GLIB=/usr/lib64/libglib-2.0.so.0:/usr/lib64/libgio-2.0.so.0:/usr/lib64/libgmodule-2.0.so.0
LD_PRELOAD="$GLIB" OCL_ICD_VENDORS="$DR/icd" RUSTICL_ENABLE=radeonsi QT_QPA_PLATFORM=xcb "$DR/bin/resolve"
```

### Caso específico: cierre al abrir proyectos con ProRes RAW y Rusticl

En el equipo de referencia, el programa mostró el gestor de proyectos pero terminó con señal 11. En la misma traza aparecían `libRusticlOpenCL.so`, `libProResRAW.so` y funciones de `std::filesystem` como `_M_split_cmpts` o `has_root_directory`. Si tu traza no coincide, omite esta sección.

El archivo [rusticl-local.c](rusticl-local.c) es un ajuste experimental para esa combinación. Redirige cuatro funciones de C++ según la biblioteca que las invoque. Depende de la ABI y las versiones exactas; actualizar Resolve o las bibliotecas puede invalidarlo. **El conversor no lo instala.** Desde la carpeta del repositorio, con `DR` y `GLIB` definidos como arriba:

```bash
sudo dnf install gcc
gcc -shared -fPIC -o "$DR/rusticl-local.so" rusticl-local.c -ldl
LD_PRELOAD="$DR/rusticl-local.so:$GLIB" OCL_ICD_VENDORS="$DR/icd" RUSTICL_ENABLE=radeonsi QT_QPA_PLATFORM=xcb "$DR/bin/resolve"
```

En la configuración probada abrió proyectos y permitió usar una copia DNxHR. Para revertir, inicia Resolve sin esa precarga. No añadas `LD_PRELOAD` al perfil del escritorio ni a `/etc/ld.so.preload`.

## 4. Guardar el arranque en el menú de aplicaciones

Si el acceso que genera el instalador ya funciona, consérvalo. Si solo arranca con ajustes, crea `~/.local/bin/launch-resolve` con el siguiente contenido. Ajusta la ruta y activa únicamente las líneas que comprobaste arriba:

```bash
#!/usr/bin/env bash
DR="$HOME/.local/resolve-21.2.1"
export QT_QPA_PLATFORM=xcb
# export OCL_ICD_VENDORS="$DR/icd" RUSTICL_ENABLE=radeonsi
# export LD_PRELOAD=/usr/lib64/libglib-2.0.so.0:/usr/lib64/libgio-2.0.so.0:/usr/lib64/libgmodule-2.0.so.0
# export LD_PRELOAD="$DR/rusticl-local.so${LD_PRELOAD:+:$LD_PRELOAD}"
exec "$DR/bin/resolve" "$@"
```

Ejecuta `chmod u+x ~/.local/bin/launch-resolve`. En `~/.local/share/applications/com.blackmagicdesign.resolve.desktop`, cambia `Exec=` a `Exec=/home/TU_USUARIO/.local/bin/launch-resolve %u` sustituyendo la ruta por la real. Si solo existe la entrada del sistema, copia primero `/usr/share/applications/com.blackmagicdesign.resolve.desktop` a ese directorio local. El mismo nombre de archivo evita otra entrada para el editor. Busca DaVinci Resolve en Actividades (GNOME) o en el menú de aplicaciones de KDE Plasma. Si usas otro escritorio, puedes ejecutar directamente `~/.local/bin/launch-resolve`.

## 5. Comprobar un clip antes de convertir toda la tarjeta

```bash
ffprobe -v error -show_entries stream=codec_name,width,height,pix_fmt,avg_frame_rate,channels -of compact 'clip.MOV'
```

MOV y MP4 son contenedores. En este caso, los originales contenían HEVC o H.264 con AAC y no se podían editar directamente en Resolve Free para Linux. Los códecs dependen de la edición, la plataforma y el hardware; consulta la lista de formatos de tu versión en el soporte oficial. Instalar FFmpeg permite crear copias, pero no cambia los decodificadores internos del editor.

1. [Instala Resolve Converter](README.md#instalar-el-conversor) y prueba un clip SDR con el perfil SQ.
2. Crea un proyecto de prueba en Resolve y selecciona la frecuencia de la línea de tiempo antes de editar. Importa el MOV de `Listos`.
3. Comprueba que se vea imagen, que aparezca la forma de onda y que el audio esté sincronizado al principio y al final. Si el teléfono grabó en vertical, revisa la orientación y la resolución de la línea de tiempo.
4. Haz un corte y un ajuste de color. En **Entrega**, exporta unos segundos a QuickTime con DNxHR y audio PCM. Convierte ese máster a H.264 + AAC mediante **Compartir** en el conversor.
5. Reproduce el MP4 fuera de Resolve. Una vez comprobado el flujo, selecciona la carpeta completa.

Si se cierra incluso con un proyecto vacío o con DNxHR, vuelve al paso 3. Si solo falla el original, compara las pistas de ambos con `ffprobe`. Un error de audio aislado en el registro no demuestra la causa de un cierre.

Referencias: [soporte de Blackmagic Design](https://www.blackmagicdesign.com/support/family/davinci-resolve-and-fusion), [Mesa Rusticl](https://docs.mesa3d.org/rusticl.html), [ArchWiki: diagnóstico comunitario de Resolve](https://wiki.archlinux.org/title/DaVinci_Resolve), [FFmpeg](https://ffmpeg.org/ffmpeg.html).
