"""Ejecutar desde la raíz: python src/evaluacion/ejecutar_evaluacion.py --help."""
import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from evaluacion.casos_prueba import cargar_casos, DEFAULT
from evaluacion.evaluador import evaluar, aplicar_revision
from evaluacion.metricas_calidad import calcular_calidad
from seguridad.sanitizacion import sanitizar


def guardar(ruta, documento):
    ruta.write_text(json.dumps(documento, ensure_ascii=False, indent=2), encoding='utf-8')
    filas = documento['resultados']
    if filas:
        with ruta.with_suffix('.csv').open('w', newline='', encoding='utf-8-sig') as archivo:
            writer = csv.DictWriter(archivo, fieldnames=list(dict.fromkeys(k for f in filas for k in f)))
            writer.writeheader()
            for f in filas:
                writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else
                                 ("'" + v if isinstance(v, str) and v.startswith(('=', '+', '-', '@')) else v)
                                 for k, v in f.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--casos', type=Path, default=DEFAULT)
    parser.add_argument('--repeticiones', type=int, default=3)
    parser.add_argument('--ids', nargs='+', help='Subconjunto explícito; queda registrado en el alcance')
    parser.add_argument('--force-fallback', action='store_true')
    parser.add_argument('--pausa', type=float, default=15, help='Segundos entre escenarios para moderar cuotas de API')
    parser.add_argument('--validar', action='store_true', help='Validar catálogo y hashes, sin llamar a Groq')
    parser.add_argument('--revisar', type=Path, help='JSON de resultados a revisar sin sobrescribirlo')
    parser.add_argument('--revisiones', type=Path, help='JSON: lista de revisiones identificadas por trace_id')
    args = parser.parse_args()
    if args.revisar:
        if not args.revisiones:
            parser.error('--revisar requiere --revisiones')
        doc = json.loads(args.revisar.read_text(encoding='utf-8'))
        revisiones = json.loads(args.revisiones.read_text(encoding='utf-8'))
        por_trace = {r['trace_id']: r for r in revisiones}
        if len(por_trace) != len(revisiones) or not set(por_trace).issubset({f['trace_id'] for f in doc['resultados']}):
            parser.error('Revisiones duplicadas o trace_id inexistente')
        doc['resultados'] = [aplicar_revision(f, por_trace[f['trace_id']]) if f['trace_id'] in por_trace else f for f in doc['resultados']]
        doc['metricas'] = calcular_calidad(doc['resultados'])
        doc['revisado_en'] = datetime.now(timezone.utc).isoformat()
        destino = args.revisar.with_name(f'resultados_revisados_{uuid4().hex[:8]}.json')
        guardar(destino, doc)
        print(destino)
        return
    casos = cargar_casos(args.casos)
    if args.ids:
        faltantes = set(args.ids) - {c['id'] for c in casos}
        if faltantes:
            parser.error('IDs desconocidos: ' + ', '.join(sorted(faltantes)))
        casos = [c for c in casos if c['id'] in args.ids]
    if args.validar:
        print(f'Catálogo válido: {len(casos)} escenarios. Sin ejecuciones del modelo.')
        return
    if args.repeticiones < 1 or args.pausa < 0:
        parser.error('Repeticiones positivas y pausa no negativa requeridas')
    from servicio import ejecutar_consulta, registrar_resultado
    from observabilidad.contexto import consulta_actual
    from agente.recordatorios import cargar_recordatorios
    nombre = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid4().hex[:8]
    carpeta = ROOT / 'data/evaluacion/corridas' / nombre
    carpeta.mkdir(parents=True, exist_ok=False)
    destino = carpeta / 'resultados_evaluacion.json'
    versiones = {p: importlib.metadata.version(p) for p in ('langchain', 'langchain-groq', 'langgraph', 'langchain-core')}
    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    doc = {'run_id': nombre, 'fecha': datetime.now(timezone.utc).isoformat(), 'python': platform.python_version(),
           'versiones': versiones, 'commit': commit, 'cache_desactivada': True,
           'fallback_forzado': args.force_fallback, 'repeticiones': args.repeticiones,
           'ids': [c['id'] for c in casos], 'casos_sha256': hashlib.sha256(args.casos.read_bytes()).hexdigest(),
           'casos': casos, 'preparacion': [], 'resultados': []}
    doc['codigo_sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted((ROOT/'src').rglob('*.py'))}
    doc['working_tree_modificado'] = bool(subprocess.run(['git','status','--porcelain'],capture_output=True,text=True,cwd=ROOT).stdout)
    for repeticion in range(1, args.repeticiones+1):
        for caso in casos:
            if doc['resultados']:
                time.sleep(args.pausa)
            sesion = 'eval-' + uuid4().hex
            opciones = dict(disable_cache=True, force_fallback=args.force_fallback,
                            memory_dir=carpeta / 'memoria', registrar=False)
            preparacion_ok = True
            for pregunta in caso.get('preparacion', []):
                previo = ejecutar_consulta(pregunta, sesion, **opciones)
                previo.update(rol='preparacion', caso_id=caso['id'], categoria=caso['categoria'], run_id=nombre)
                previo['respuesta'] = sanitizar(previo['respuesta'])
                registrar_resultado(pregunta, previo)
                doc['preparacion'].append(previo)
                preparacion_ok &= previo['estado_tecnico'] == 'success'
            resultado = ejecutar_consulta(caso['pregunta'], sesion, **opciones)
            resultado.update(evaluar(caso, resultado))
            resultado.update(caso_id=caso['id'], categoria=caso['categoria'], grupo_consistencia=caso.get('grupo_consistencia'),
                             repeticion=repeticion, run_id=nombre, rol='prueba', preparacion_ok=preparacion_ok,
                             pregunta=sanitizar(caso['pregunta']))
            if not preparacion_ok:
                resultado.update(calidad='no evaluable', revision_pendiente=False)
            resultado['respuesta'] = sanitizar(resultado['respuesta'])
            token = consulta_actual.set({'session_id': sesion, 'memory_dir': carpeta / 'memoria'})
            try:
                resultado['recordatorios_finales'] = cargar_recordatorios()
            finally:
                consulta_actual.reset(token)
            registrar_resultado(caso['pregunta'], resultado)
            doc['resultados'].append(resultado)
            doc['metricas'] = calcular_calidad(doc['resultados'])
            guardar(destino, doc)
            print(f"{caso['id']} repetición {repeticion}: {resultado['estado_tecnico']} / {resultado['calidad']} / {resultado['trace_id']}", flush=True)
            from agente.agente import memoria_corta
            memoria_corta.delete_thread(sesion)
    plantilla = [{'trace_id': f['trace_id'], 'calidad': 'no evaluable', 'revisor': '', 'justificacion': '',
                  'evidencia_fuente': '', 'tipos_error': [], 'equivalencia': None} for f in doc['resultados']]
    (carpeta / 'revisiones_plantilla.json').write_text(json.dumps(plantilla, ensure_ascii=False, indent=2), encoding='utf-8')
    print(destino)


if __name__ == '__main__':
    main()
