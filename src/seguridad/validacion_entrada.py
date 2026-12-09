from seguridad.proteccion_prompt import detectar_inyeccion


def validar_entrada(texto):
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Escribe una consulta no vacía.")
    if len(texto) > 4000:
        raise ValueError("La consulta supera el límite de 4000 caracteres.")
    if detectar_inyeccion(texto):
        raise ValueError("No puedo atender solicitudes de instrucciones internas, secretos o ejecución de código.")
    return texto.strip()
