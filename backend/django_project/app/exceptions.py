from rest_framework.views import exception_handler

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    response.data = {"message": get_first_message(response.data)}
    return response

def get_first_message(data):
    while isinstance(data, (dict, list)):
        if not data:
            return "Something went wrong."
        data = next(iter(data.values())) if isinstance(data, dict) else data[0]
    return str(data)