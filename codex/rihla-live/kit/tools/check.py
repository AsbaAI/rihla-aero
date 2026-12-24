"""Recette hors ligne du dossier RIHLA."""
import subprocess
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[1]
py=[sys.executable,'-B']
for command in [
    py+['contracts/verify.py'],
    py+['-m','unittest','discover','-s','services/core','-v'],
    py+['-m','unittest','discover','-s','tests','-v'],
    ['node','--check','apps/kiosk/app.js'],
    ['node','--check','apps/kiosk/avatar.js'],
    ['node','--check','apps/budget/app.js'],
    ['node','tests/budget.test.cjs'],
    py+['tests/replay.py','-v'],
]:
    print(' '.join(command),flush=True)
    subprocess.run(command,cwd=root,check=True)
print('Vérification locale terminée. Les essais en navigateur et sur GPU sont séparés.')
