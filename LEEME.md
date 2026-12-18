# Orochimaru · Edo Tensei — PC (.exe) y Android (.apk)

`main.py` es tu juego con **controles táctiles** añadidos (se activan solos en Android o al tocar la pantalla;
en PC también con `--tactil`). El teclado/ratón siguen funcionando igual.

## Controles táctiles
- Joystick flotante: pon el pulgar en la mitad izquierda y arrastra (mover).
- ATK (mantener = ataque continuo) · ESQ (esquivar) · Z / X / C (ataques de aliados/héroe) · F (cambiar personaje) · E (transformar) · T (IA aliados) · II (pausa).
- Barra de abajo: toca un jutsu (1–6, 7, 8, 9, 0, V) o, con un héroe, sus 3 ataques.
- Tocar un Hokage lo selecciona/ordena; tocar otro punto del mapa ataca hacia allí.
- Botón "atrás" de Android = pausa/volver.

## Generar el .exe
En Windows: doble clic a `build_windows.bat` → `dist\Orochimaru.exe`.

## Generar el .exe y el APK sin instalar nada (GitHub)
1. Crea un repositorio en GitHub y sube todo el contenido de esta carpeta (incluida `.github`).
2. Pestaña **Actions** → "Build EXE + APK" → al terminar, descarga los dos archivos en *Artifacts*.
3. Instala el APK en el móvil (permitir "orígenes desconocidos").

Nota: el APK usa buildozer + python-for-android con pygame; la primera compilación tarda ~20-40 min.
Si falla, revisa el log de la acción: el recipe de pygame es la parte que más suele necesitar ajustes.
