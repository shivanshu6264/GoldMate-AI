"""One-command local launcher for Windows, macOS and Linux."""
from pathlib import Path
import os
import subprocess
import sys
import venv

root = Path(__file__).resolve().parent
os.chdir(root)
python = root/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
if not python.exists():
    venv.create(root/".venv",with_pip=True)
subprocess.check_call([str(python),"-m","pip","install","-r","requirements.txt"])
if sys.argv[1:] == ["verify"]:
    subprocess.check_call([str(python),"verify.py"])
    subprocess.check_call([str(python),"-m","unittest","discover","-v"])
else:
    subprocess.check_call([str(python),"-m","uvicorn","goldmate.api:create_app","--factory"])
