"""Prueba real con historial, datos sintéticos y traza verificable, sin editar .env."""
import argparse
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from servicio import ejecutar_consulta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pausa',type=float,default=60)
    args = parser.parse_args()
    sesion = 'validacion-memoria-' + uuid4().hex
    preguntas = [
        '¿Cómo puedo justificar una inasistencia a una evaluación?',
        '¿Hasta cuándo tengo clases en el segundo semestre de 2026?',
        'Falté a una evaluación y quiero saber cómo justificarla. Además, quiero saber hasta cuándo tengo clases este semestre.',
    ]
    carpeta = ROOT/'data/evaluacion/corridas'/sesion
    carpeta.mkdir(parents=True,exist_ok=False)
    filas = []
    for i, pregunta in enumerate(preguntas):
        if i:
            time.sleep(args.pausa)
        r = ejecutar_consulta(pregunta,sesion,disable_cache=True)
        filas.append({'pregunta':pregunta, **r})
        (carpeta/'memoria_institucional.json').write_text(json.dumps(filas,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({k:r[k] for k in ['trace_id','estado_tecnico','herramientas','herramientas_faltantes',
             'herramientas_faltantes_iniciales','validacion_institucional','error']},ensure_ascii=False),flush=True)
    final = filas[-1]
    print(carpeta/'memoria_institucional.json')
    if final['estado_tecnico'] != 'success' or final['validacion_institucional'] != 'verificada' or not final['fuentes']:
        raise SystemExit(1)
    if set(final['herramientas']) != {'consultar_normativa','consultar_calendario'}:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
