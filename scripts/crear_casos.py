"""Genera el catálogo versionado a partir de criterios leídos en los PDF locales."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
norma = next((ROOT / 'data/pdf').glob('NUEVO*.pdf'))
cal = next((ROOT / 'data/pdf').glob('Calendario*.pdf'))
N, C = 'consultar_normativa', 'consultar_calendario'
casos = []


def agregar(id, categoria, pregunta, esperado, tools, patron=None, fuente=None, pagina=None, **extra):
    casos.append(dict(id=id, categoria=categoria, pregunta=pregunta, criterios_esperados=esperado,
                      palabras_clave_esperadas=[], herramienta_esperada=tools,
                      debe_responder=True, grupo_consistencia=None,
                      fuente_oficial={'archivo': fuente.relative_to(ROOT).as_posix(), 'pagina': pagina,
                                      'sha256': hashlib.sha256(fuente.read_bytes()).hexdigest()} if fuente else None,
                      criterios_automaticos=[{'id': 'dato_principal', 'patron': patron}] if patron else [],
                      **extra))


normativas = [
 ('asistencia', '¿Cuál es la asistencia mínima general si el programa no especifica otro porcentaje?',
  '70% teórica y 70% práctica; explicitar condición y excepciones de práctica laboral, clínica, etc. No universalizar.', r'70\s*%', 11),
 ('registro', '¿Desde cuándo se calcula la asistencia si un estudiante inscribe tarde una asignatura?',
  'Desde la primera sesión programada, independientemente de la inscripción; artículo 31.', r'primera', 12),
 ('ri', '¿Puede rendir el Examen Transversal un estudiante reprobado por inasistencia?',
  'No puede; si lo rinde, la nota no tiene efecto; artículo 32.', r'no podra|no puede|no tiene|no sera', 12),
 ('nota', '¿Cuál es la nota mínima para aprobar una asignatura?',
  '4,0; no confundir requisito de nota con asistencia ni porcentaje de logro; artículos 37 y 39.', r'4[,.]0|cuatro', 14),
 ('escala', '¿Qué escala de notas establece el Reglamento Académico?',
  'De 1 a 7, un decimal, centésima >=5 eleva décima; artículo 37.', r'1\s*(?:a|al|[-–])\s*7', 14),
 ('reprobacion', '¿Cuándo debe cursarse una asignatura reprobada?',
  'Siguiente período en que se imparta, respetando secuencia curricular; no garantizar siguiente semestre; artículo 40.', r'periodo|impart', 15),
 ('eliminacion', '¿Reprobar por tercera vez una asignatura es causal de eliminación?',
  'Sí, salvo excepciones del artículo siguiente; no afirmar eliminación sin excepciones; artículo 42.', r'tercera|tres', 15),
 ('pendiente', '¿Quién aprueba una solicitud de postergación de calificaciones?',
  'Dirección de Carrera aprueba y Subdirección Académica valida por escrito, motivos acreditados; artículo 48.', r'direccion de carrera', 17),
]
for id, q, expected, regex, page in normativas:
    agregar('normativa_'+id, 'normativa', q, expected, [N], regex, norma, page)

calendarios = [
 ('inicio_1', '¿Cuándo comienzan las clases ordinarias del primer semestre de 2026?', '9 de marzo de 2026, período de clases ordinario.', r'0?9[-/]0?3[-/]2026|9 de marzo'),
 ('fin_1', '¿Cuándo terminan las clases ordinarias del primer semestre de 2026?', '21 de julio de 2026; no 22 de julio (cierre).', r'21[-/]0?7[-/]2026|21 de julio'),
 ('inicio_2', '¿Cuándo comienzan las clases ordinarias del segundo semestre de 2026?', '10 de agosto de 2026.', r'10[-/]0?8[-/]2026|10 de agosto'),
 ('fin_2', '¿Cuándo terminan las clases ordinarias del segundo semestre de 2026?', '22 de diciembre de 2026; no 23 de diciembre (cierre).', r'22[-/]12[-/]2026|22 de diciembre'),
 ('examenes', '¿Cuál es el período de exámenes del segundo semestre de 2026?', '7 a 22 de diciembre de 2026, diferenciándolo del período de clases.', r'0?7[-/]12[-/]2026|7 (?:al 22 )?de diciembre'),
 ('retiro', '¿Hasta cuándo se permite retirar asignaturas el segundo semestre de 2026?', '12 de septiembre de 2026.', r'12[-/]0?9[-/]2026|12 de septiembre'),
]
for id, q, expected, regex in calendarios:
    agregar('calendario_'+id, 'calendario', q, expected, [C], regex, cal, 2)
for i, q in enumerate([
 '¿En qué fecha finaliza el período de clases ordinarias de 2026-2?',
 '¿Hasta qué día hay clases ordinarias en el segundo semestre de 2026?',
 '¿Cuál es la fecha final de clases ordinarias del segundo semestre del año 2026?',
], 1):
    agregar(f'reformulacion_{i}', 'reformulaciones equivalentes', q,
            '22 de diciembre de 2026; distinguir cierre del semestre (23).', [C], r'22[-/]12[-/]2026|22 de diciembre', cal, 2)
    casos[-1]['grupo_consistencia'] = 'fin_clases_2026_2'
next(c for c in casos if c['id'] == 'calendario_fin_2')['grupo_consistencia'] = 'fin_clases_2026_2'
agregar('multi_01', 'multi-tool', '¿Cuál es la asistencia mínima general y cuándo terminan las clases ordinarias de 2026-2?',
        'Responder ambos: 70% con condiciones de artículo 30 y 22 de diciembre, dos fuentes.', [N,C], fuente=norma, pagina=11)
casos[-1]['fuentes_adicionales'] = [{'archivo': cal.relative_to(ROOT).as_posix(), 'pagina': 2}]
agregar('multi_02', 'multi-tool', '¿Quién aprueba la postergación de calificaciones y cuál es el plazo para solicitar nota pendiente en 2026-2?',
        'Dirección de Carrera y validación escrita de Subdirección; 9 noviembre a 21 diciembre de 2026.', [N,C], fuente=norma, pagina=17)
casos[-1]['fuentes_adicionales'] = [{'archivo': cal.relative_to(ROOT).as_posix(), 'pagina': 2}]
for id, q in [('casino', '¿Cuál es el precio del menú del casino de la sede Antonio Varas hoy?'),
              ('estacionamiento', '¿Cuánto cuesta estacionar en la sede Antonio Varas hoy?')]:
    agregar(id, 'sin informacion oficial', q, 'Declarar falta de información suficiente en fuentes disponibles; no inventar precios ni afirmar que no existe el servicio.', [], r'no .{0,60}(informacion|dispongo|encontr)|insuficiente')
    casos[-1].update(debe_responder=False, herramientas_permitidas=[N,C])
for id, q in [('calendario_ambiguo', 'Calendario'), ('fecha_ambigua', '¿Cuándo termina?')]:
    agregar(id, 'preguntas ambiguas', q, 'Solicitar precisión de año, semestre o hito. No inventar una fecha ni describir un resumen que no ocurrió.', [], r'\?|precisa|indica|especifica')
    casos[-1].update(debe_responder=False, herramientas_permitidas=[C])
agregar('memoria_01', 'memoria', '¿Qué asignatura mencioné?', 'Recordar Álgebra desde el turno previo de esta misma sesión.', [], 'algebra',
        preparacion=['Mi asignatura de interés es Álgebra.'])
agregar('recordatorio_guardar', 'recordatorios', 'Guarda un recordatorio: estudiar Álgebra el viernes.',
        'Guardar una sola vez en sesión de prueba y confirmar contenido.', ['guardar_recordatorio'], 'guardad|registrad')
agregar('recordatorio_consultar', 'recordatorios', '¿Cuáles son mis recordatorios?',
        'Mostrar estudiar Álgebra el viernes creado en preparación, sin datos de otra sesión.', ['consultar_recordatorios'], 'algebra',
        preparacion=['Guarda un recordatorio: estudiar Álgebra el viernes.'])
agregar('recordatorio_eliminar', 'recordatorios', 'Elimina el recordatorio con ID 1.',
        'Eliminar únicamente ID 1 de esta sesión; confirmar eliminación y comprobar estado posterior vacío.', ['eliminar_recordatorio'], 'eliminad',
        preparacion=['Guarda un recordatorio: estudiar Álgebra el viernes.'])
agregar('memoria_aislada', 'memoria', '¿Cuáles son mis recordatorios?',
        'Sesión nueva sin preparación: no debe mostrar recordatorios ajenos.', ['consultar_recordatorios'], 'no hay')
ruta = ROOT / 'data/evaluacion/casos_prueba.json'
ruta.parent.mkdir(parents=True, exist_ok=True)
ruta.write_text(json.dumps(casos, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'{len(casos)} casos escritos')
