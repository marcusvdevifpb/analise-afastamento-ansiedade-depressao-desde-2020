import importlib.util
import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPELINE))


def importar_script(nome: str):
    """Importa scripts com nome iniciado por dígito (ex.: 02_harmonize.py)."""
    spec = importlib.util.spec_from_file_location(nome.replace(".py", "").lstrip("0123456789_"), PIPELINE / nome)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
