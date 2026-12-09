import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage
from test_sistema import ModeloTools
from agente import tools, modelos
from agente.agente import obtener_agente, memoria_corta
from agente.validacion_institucional import detectar_herramientas
from servicio import ejecutar_consulta

PREGUNTA = ('Falté a una evaluación y quiero saber cómo justificarla. '
            'Además, quiero saber hasta cuándo tengo clases este semestre.')
AMBAS = ['consultar_normativa', 'consultar_calendario']


class Vector:
    def similarity_search(self, *args, **kwargs):
        return [Document(page_content='Justificar la inasistencia.', metadata={'source':'Reglamento.pdf','page':11})]


class MemoriaInstitucionalTest(unittest.TestCase):
    def setUp(self):
        self.sesion = 'test-' + uuid4().hex
        obtener_agente.cache_clear()
        self.addCleanup(obtener_agente.cache_clear)
        self.addCleanup(memoria_corta.delete_thread, self.sesion)
        self.fake = ModeloTools(responses=[AIMessage(content='RESPUESTA_SOLO_MEMORIA')])
        for objeto, atributo, opciones in [
            ('agente.agente', 'modelo', {'return_value': self.fake}),
            (modelos, 'modelo', {'return_value': self.fake}),
            (tools, 'cargar_vectorstore', {'return_value': Vector()}),
            (tools, 'invocar_rag', {'return_value': AIMessage(content='RESPUESTA_DESDE_FUENTE')}),
        ]:
            parche = patch(objeto+'.'+atributo, **opciones) if isinstance(objeto,str) else patch.object(objeto,atributo,**opciones)
            parche.start()
            self.addCleanup(parche.stop)

    def ejecutar(self, texto, **kwargs):
        return ejecutar_consulta(texto, self.sesion, registrar=False, **kwargs)

    def test_multitool_misma_sesion_no_acepta_respuesta_memorizada(self):
        self.ejecutar('¿Cómo justificar una inasistencia a una evaluación?', disable_cache=True)
        self.ejecutar('¿Hasta cuándo hay clases en el segundo semestre de 2026?', disable_cache=True)
        r = self.ejecutar(PREGUNTA, disable_cache=True)
        self.assertEqual(r['estado_tecnico'], 'success', r['error'])
        self.assertEqual(r['herramientas'], AMBAS)
        self.assertEqual([c['tool'] for c in r['tool_calls']], AMBAS)
        self.assertEqual(r['herramientas_faltantes_iniciales'], AMBAS)
        self.assertEqual(r['herramientas_faltantes'], [])
        self.assertEqual(r['incidencias_resueltas'], ['missing_tool'])
        self.assertEqual(r['reintentos_herramientas'], 1)
        self.assertEqual(r['validacion_institucional'], 'verificada')
        self.assertEqual({f['tool'] for f in r['fuentes']}, set(AMBAS))
        self.assertNotIn('RESPUESTA_SOLO_MEMORIA', r['respuesta'])
        mensajes = obtener_agente().get_state({'configurable':{'thread_id':self.sesion}}).values['messages']
        self.assertEqual(sum(isinstance(m,HumanMessage) for m in mensajes),3)
        self.assertEqual(mensajes[-1].content, r['respuesta'])

    def test_si_modelo_usa_una_tool_solo_completa_la_faltante(self):
        llamada = dict(name='consultar_normativa', args={'pregunta':'¿Cómo justificar una evaluación?'},id='n',type='tool_call')
        self.fake.responses = [AIMessage(content='',tool_calls=[llamada]),AIMessage(content='Respuesta incompleta')]
        r = self.ejecutar(PREGUNTA, disable_cache=True)
        self.assertEqual(r['herramientas_faltantes_iniciales'], ['consultar_calendario'])
        self.assertEqual([c['tool'] for c in r['tool_calls']], AMBAS)

    def test_sin_fuentes_bloquea_y_no_cachea(self):
        with patch.object(tools,'buscar_articulos',return_value=[]), patch.object(Vector,'similarity_search',return_value=[]), patch('servicio.guardar_en_cache') as guardar:
            r = self.ejecutar('¿Cómo justificar una evaluación?')
        guardar.assert_not_called()
        self.assertEqual(r['validacion_institucional'],'bloqueada')
        self.assertEqual(r['calidad'],'incorrecta')
        self.assertIn('unsupported_answer',r['tipos_error'])
        self.assertNotIn('RESPUESTA_SOLO_MEMORIA',r['respuesta'])

    def test_fallo_de_tool_faltante_no_entrega_respuesta_memorizada(self):
        with patch.object(tools,'invocar_rag',side_effect=RuntimeError('fallo controlado')):
            r = self.ejecutar(PREGUNTA, disable_cache=True)
        self.assertEqual(r['estado_tecnico'],'error')
        self.assertEqual(r['calidad'],'incorrecta')
        self.assertIn('missing_tool',r['tipos_error'])
        self.assertNotIn('RESPUESTA_SOLO_MEMORIA',r['respuesta'])

    def test_hit_institucional_requiere_ejecutar_tools(self):
        with patch('servicio.buscar_en_cache',return_value=('RESPUESTA_CACHE',1.0,PREGUNTA)):
            r = self.ejecutar(PREGUNTA)
        self.assertFalse(r['cache_hit'])
        self.assertTrue(r['cache_candidate_hit'])
        self.assertEqual(r['herramientas'],AMBAS)
        self.assertNotIn('RESPUESTA_CACHE',r['respuesta'])

    def test_referencias_no_usan_historial_como_fuente(self):
        self.assertEqual(detectar_herramientas('¿Y eso?', [PREGUNTA]),AMBAS)
        self.assertEqual(detectar_herramientas('¿Cuáles son mis recordatorios?', [PREGUNTA]),[])

    def test_reparacion_conserva_tokens_y_tiempos_de_llamadas_rag(self):
        self.fake.responses = [AIMessage(content='RESPUESTA_SOLO_MEMORIA',
            usage_metadata={'input_tokens':2,'output_tokens':1,'total_tokens':3})]
        rag = ModeloTools(responses=[AIMessage(content='Respuesta de las fuentes',
            usage_metadata={'input_tokens':3,'output_tokens':2,'total_tokens':5})])
        with patch.object(tools,'invocar_rag',side_effect=lambda prompt: rag.invoke(prompt)):
            r = self.ejecutar(PREGUNTA, disable_cache=True)
        self.assertEqual(len(r['llm_calls']),3)
        self.assertEqual(r['total_tokens'],13)
        self.assertEqual(set(r['tool_timings']),set(AMBAS))


if __name__ == '__main__':
    unittest.main()
