#!/usr/bin/env bash
# Cria bibliotecas-stub que permitem rodar o Qt (PySide6) em contêineres Linux
# sem GPU, sem X11 e sem libGL/xkbcommon reais — necessário só para os testes
# automatizados (QT_QPA_PLATFORM=offscreen). NÃO é usado no Windows.
#
# Uso:  bash .dev/qt_headless_stubs.sh [pasta-de-saída]
#       LD_LIBRARY_PATH=<pasta> QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest testes -q
set -euo pipefail
SAIDA="${1:-/tmp/qtstubs}"
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PYSIDE="$RAIZ/.venv/lib/python3.12/site-packages/PySide6"
[ -d "$PYSIDE" ] || PYSIDE="$RAIZ/.venv/lib/python3.11/site-packages/PySide6"
mkdir -p "$SAIDA"
cd "$SAIDA"

cat > _scan.py <<'PY'
import subprocess, glob, json, sys, os
raiz = sys.argv[1]
precisa = {}
for lib in glob.glob(f"{raiz}/**/*.so*", recursive=True):
    for linha in subprocess.run(["objdump","-T",lib], capture_output=True, text=True).stdout.splitlines():
        if "*UND*" not in linha:
            continue
        p = linha.split()
        nome = p[5].split("@")[0] if len(p) >= 6 else (p[4] if len(p) == 5 else "")
        if nome.startswith("_"):
            continue
        versao = p[4].strip("()") if len(p) >= 6 and p[4].startswith("(") else None
        precisa.setdefault(nome, versao)
json.dump(precisa, open("_precisa.json","w"))
PY
python3 _scan.py "$RAIZ/.venv"

cat > _build.py <<'PY'
import json, subprocess, re
from pathlib import Path
precisa = json.load(open("_precisa.json"))
MAPA_V = {"LIBDBUS_1_3":"libdbus-1.so.3","V_0.5.0":"libxkbcommon.so.0",
          "LIBAVUTIL_61":"libavutil.so.59","LIBAVCODEC_63":"libavcodec.so.61",
          "LIBSWRESAMPLE_7":"libswresample.so.5","LIBUDEV_183":"libudev.so.1",
          "PULSE_0":"libpulse.so.0"}
PREF = [("egl","libEGL.so.1"),("glX","libGL.so.1"),("xkb_","libxkbcommon.so.0"),
        ("xcb_xkb","libxcb-xkb.so.1"),("xcb_cursor","libxcb-cursor.so.0"),
        ("xcb_render_util","libxcb-render-util.so.0"),("xcb_render","libxcb-render.so.0"),
        ("xcb_icccm","libxcb-icccm.so.4"),("xcb_image","libxcb-image.so.0"),
        ("xcb_randr","libxcb-randr.so.0"),("xcb_shm","libxcb-shm.so.0"),
        ("xcb_shape","libxcb-shape.so.0"),("xcb_sync","libxcb-sync.so.1"),
        ("xcb_aux","libxcb-util.so.1"),("xcb_xfixes","libxcb-xfixes.so.0"),
        ("xcb_keysyms","libxcb-keysyms.so.1"),("xcb_is_","libxcb-keysyms.so.1"),
        ("xcb_key_","libxcb-keysyms.so.1"),("drm","libdrm.so.2")]
def destino(nome, versao):
    if versao in ("ALSA_0.9","ALSA_0.9.0rc4"): return "libasound.so.2", versao
    if versao in MAPA_V: return MAPA_V[versao], versao
    if versao: return None, None
    if re.match(r"gl[A-Z]", nome): return "libGL.so.1", None
    for p, lib in PREF:
        if nome.startswith(p): return lib, None
    return None, None
grupos = {}
for nome, versao in precisa.items():
    lib, v = destino(nome, versao)
    if lib: grupos.setdefault((lib, v), set()).add(nome)
for (lib, versao), nomes in grupos.items():
    s = lib.replace(".","_")
    Path(f"{s}.c").write_text("\n".join(f"void {n}(void) {{}}" for n in sorted(nomes))+"\n")
    vscript = f'{versao} {{ global: *; }};' if versao else '{ global: *; };'
    Path(f"{s}.map").write_text(vscript+"\n")
    subprocess.run(["gcc","-shared","-fPIC",f"-Wl,--version-script={s}.map",
                    f"-Wl,-soname,{lib}","-o",lib,f"{s}.c"], check=True)
    print(f"  {lib}: {len(nomes)} símbolos")
    if lib in ("libGL.so.1","libEGL.so.1"):
        Path(lib.rsplit(".so",1)[0]+".so").write_bytes(Path(lib).read_bytes())
PY
python3 _build.py
rm -f _scan.py _build.py _precisa.json
echo "stubs prontos em $SAIDA"
