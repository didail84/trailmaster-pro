# Installateur Windows fabriqué sans GitHub (depuis Linux)

Secours quand GitHub Actions ne peut pas tourner. Pas de PyInstaller : on livre un
Python Windows complet (python-build-standalone 3.12) + les modules Windows de PyPI +
le code, et un petit lanceur `TrailMaster Pro.exe` (MinGW) qui démarre `pythonw.exe app\main.py`.

1. `stage/python` : archive `cpython-3.12.x-x86_64-pc-windows-msvc-install_only` ; modules par
   `pip install --target stage/python/Lib/site-packages --platform win_amd64 --python-version 3.12
   --implementation cp --abi cp312 --only-binary=:all: -r requirements.txt pillow-heif`
   (fitparse : roue construite avant avec `pip wheel fitparse`), puis allègement de PySide6
   (outils Qt, QML, Quick3D, traductions sauf fr, ressources de débogage).
2. `stage/app` : `git archive HEAD` sans tests ni page Claude.
3. Lanceur : `x86_64-w64-mingw32-windres ressources.rc -O coff -o ressources.o` puis
   `x86_64-w64-mingw32-gcc -O2 -municode -mwindows -static lanceur.c ressources.o -o "stage/TrailMaster Pro.exe"`.
4. `makensis installateur.nsi` → `dist/TrailMasterPro-<version>-windows-x64.exe`.

Les données restent dans %APPDATA%\TrailMaster Pro (comme l'installateur GitHub) ; une ancienne
installation Inno Setup est retirée d'abord sans toucher aux données.
