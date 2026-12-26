from .action import can_submit
from .answer import validate_answer


class Validator:
    validate = staticmethod(validate_answer)
    can_submit = staticmethod(can_submit)
