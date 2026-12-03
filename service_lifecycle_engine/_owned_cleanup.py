"""Surface every release failure without swallowing process interruptions."""


def raise_failures(message, errors):
    if not errors:
        return
    for error in errors:
        if not isinstance(error, Exception):
            others = [other for other in errors if other is not error]
            if others:
                raise error from BaseExceptionGroup(message, others)
            raise error
    raise ExceptionGroup(message, errors)
