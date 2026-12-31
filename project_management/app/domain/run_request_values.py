from typing import Mapping

from project_management.app.domain.report_presentation import TemplateSelection
from project_management.app.domain.run_contracts import DailyRunRequest, RunError, RunRequest
from project_management.app.domain.run_fragment_contracts import FragmentRunRequest
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget, RECIPE
from project_management.app.domain.run_daily_values import (
    daily_target_from_mapping,
    daily_target_payload,
    daily_template_from_mapping,
    daily_template_payload,
)


def request_from_mapping(value: Mapping):
    if set(value) == {'command_id', 'expected_stage_hash', 'template', 'timezone'}:
        template = value['template']
        if not isinstance(template, Mapping) or set(template) != {'template_id', 'version', 'options'}:
            raise RunError('RUN_STORAGE_INVALID')
        return RunRequest(
            _uuid(value['command_id']),
            _hash(value['expected_stage_hash']),
            TemplateSelection(_text(template['template_id']), _text(template['version']), _mapping(template['options'])),
            _text(value['timezone'], 128),
        )
    if set(value) == {'schema_version', 'command_id', 'expected_stage_hash', 'template', 'timezone', 'recipe', 'budget'}:
        return _fragment_from_mapping(value)
    if set(value) != {'schema_version', 'command_id', 'expected_stage_hash', 'template', 'timezone', 'target'}:
        raise RunError('RUN_STORAGE_INVALID')
    if value['schema_version'] != 2 or not isinstance(value['template'], Mapping):
        raise RunError('RUN_STORAGE_INVALID')
    return DailyRunRequest(
        _uuid(value['command_id']),
        _hash(value['expected_stage_hash']),
        daily_template_from_mapping(value['template']),
        _text(value['timezone'], 128),
        daily_target_from_mapping(_mapping(value['target'])),
    )


def _fragment_from_mapping(value):
    try:
        if type(value['schema_version']) is not int or value['schema_version'] != 3 or value['recipe'] != RECIPE:
            raise ValueError
        budget = value['budget']
        if not isinstance(budget, Mapping) or set(budget) != {'max_starts', 'max_total_tokens'}:
            raise ValueError
        selected_budget = FragmentBudget(**budget)
        ordinary = request_from_mapping({key: value[key] for key in (
            'command_id', 'expected_stage_hash', 'template', 'timezone',
        )})
        return FragmentRunRequest(ordinary.command_id, ordinary.expected_stage_hash, ordinary.template,
                                  ordinary.timezone, value['recipe'], selected_budget)
    except (AnalysisError, RunError, TypeError, ValueError):
        raise RunError('RUN_STORAGE_INVALID') from None


def request_payload(request):
    if isinstance(request, FragmentRunRequest):
        return {
            'schema_version': 3,
            'command_id': request.command_id,
            'expected_stage_hash': request.expected_stage_hash,
            'template': template_payload(request.template),
            'timezone': request.timezone,
            'recipe': request.recipe,
            'budget': {'max_starts': request.budget.max_starts,
                       'max_total_tokens': request.budget.max_total_tokens},
        }
    if isinstance(request, DailyRunRequest):
        return {
            'schema_version': 2,
            'command_id': request.command_id,
            'expected_stage_hash': request.expected_stage_hash,
            'template': daily_template_payload(request.template),
            'timezone': request.timezone,
            'target': daily_target_payload(request.target),
        }
    return {
        'command_id': request.command_id,
        'expected_stage_hash': request.expected_stage_hash,
        'template': template_payload(request.template),
        'timezone': request.timezone,
    }


def template_payload(template: TemplateSelection):
    return {
        'template_id': template.template_id,
        'version': template.version,
        'options': template.options,
    }


def _uuid(value):
    from project_management.app.domain.run_daily_values import _uuid as validate

    return validate(value)


def _hash(value):
    from project_management.app.domain.run_daily_values import _hash as validate

    return validate(value)


def _text(value, limit=2048):
    if type(value) is not str or not value or len(value) > limit or value != value.strip() or any(ord(char) < 32 for char in value):
        raise RunError('RUN_INVALID')
    return value


def _mapping(value):
    if not isinstance(value, Mapping):
        raise RunError('RUN_STORAGE_INVALID')
    return value
