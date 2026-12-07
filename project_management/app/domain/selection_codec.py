from .contracts import ProjectError, ScopeSelection
from .validation import validate_selection


def selection_to_json(selection):
    validate_selection(selection)
    value = {'profile_id': selection.profile_id, 'scope_id': selection.scope_id}
    if selection.frozen_list_id is not None:
        value['frozen_list_id'] = selection.frozen_list_id
    return value


def selection_from_json(value):
    if (type(value) is not dict or not {'profile_id', 'scope_id'} <= value.keys()
            or value.keys() - {'profile_id', 'scope_id', 'frozen_list_id'}):
        raise ProjectError('INVALID_SELECTION')
    selection = ScopeSelection(**value)
    validate_selection(selection)
    return selection
