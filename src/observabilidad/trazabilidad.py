import uuid


def crear_session_id():
    return f"session-{uuid.uuid4()}"


def crear_trace_id():
    return f"trace-{uuid.uuid4()}"