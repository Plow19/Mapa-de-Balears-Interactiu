"""Executa totes les proves automàtiques del mapa (Playwright + Chrome instal·lat).

Ús: python eines/proves/totes.py   (abans: python eines/5_construeix.py)
"""
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent
errors = 0
for prova in ("prova_interaccio.py", "prova_cercador.py", "prova_fitxes.py", "prova_cerca_rapida.py",
               "prova_reserva.py", "prova_navegadors.py", "prova_totes_capes.py", "prova_enllac.py", "prova_mesura.py"):
    print(f"\n######## {prova}")
    r = subprocess.run([sys.executable, str(AQUI / prova)], capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.rstrip())
    if r.returncode or "errors JS: cap" not in r.stdout:
        errors += 1
        print(r.stderr[-2000:])
print(f"\n{'✓ Totes les proves han passat' if not errors else f'✗ {errors} proves amb errors'}")
sys.exit(1 if errors else 0)
