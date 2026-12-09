"""Escaneo local de patrones en archivos versionados e historial, sin imprimir valores."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATRON = re.compile(r'(?:gsk_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')


def auditar():
    archivos = subprocess.check_output(['git','ls-files','-z'], cwd=ROOT).decode('utf-8').split('\0')
    archivos += subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'], cwd=ROOT).decode('utf-8').split('\0')
    hallazgos = []
    for nombre in filter(None, archivos):
        ruta = ROOT / nombre
        if ruta.suffix == '.pdf' or not ruta.exists():
            continue
        if PATRON.search(ruta.read_text(encoding='utf-8', errors='replace')):
            hallazgos.append(nombre)
    historial = subprocess.check_output(['git','log','--all','--format=','-p','--','*.py','*.md','*.txt','.env','*.json','*.toml'],cwd=ROOT).decode('utf-8',errors='replace')
    historicos = set()
    archivo = ''
    for linea in historial.splitlines():
        if linea.startswith('+++ b/'):
            archivo = linea[6:]
        elif PATRON.search(linea):
            historicos.add(archivo)
    print('Archivos actuales versionados/nuevos con patrones de secretos:', hallazgos)
    print('Archivos históricos con patrones de secretos:', sorted(historicos))
    print('Alcance: patrones conocidos; no certifica ausencia de otros secretos.')
    return bool(hallazgos or historicos)


if __name__ == '__main__':
    raise SystemExit(1 if auditar() else 0)
