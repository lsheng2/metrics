from dataclasses import dataclass
import unicodedata


@dataclass(frozen=True, slots=True, kw_only=True)
class TaskExecutionProvenance:
    format_version: int
    planned_output_mode: str
    wire_output_mode: str
    request_intents: int
    responses_observed: int
    reported_model: str | None
    reported_model_state: str
    model_observation_complete: bool

    def __post_init__(self):
        if type(self.format_version) is not int or self.format_version != 1:
            raise ValueError('Unsupported task provenance format')
        for value, allowed in (
            (self.planned_output_mode, {'text', 'prompted_schema'}),
            (self.wire_output_mode, {'not_observed', 'text', 'prompted_schema', 'mixed', 'unrecognized'}),
            (self.reported_model_state, {'unknown', 'single', 'multiple'}),
        ):
            if type(value) is not str or value not in allowed:
                raise ValueError('Invalid task provenance mode')
        if (
            type(self.request_intents) is not int or type(self.responses_observed) is not int
            or not 0 <= self.responses_observed <= self.request_intents <= 2**63 - 1
            or type(self.model_observation_complete) is not bool
            or (self.request_intents == 0) != (self.wire_output_mode == 'not_observed')
        ):
            raise ValueError('Invalid task provenance counts')
        if self.reported_model_state == 'single':
            label = self.reported_model
            if (
                type(label) is not str or not label or label.strip() != label
                or any(unicodedata.category(char).startswith('C') for char in label)
                or len(label.encode('utf-8')) > 256 or self.responses_observed == 0
            ):
                raise ValueError('Invalid reported model label')
        elif self.reported_model is not None:
            raise ValueError('Unexpected reported model label')
        if self.reported_model_state == 'multiple' and self.responses_observed < 2:
            raise ValueError('Insufficient model observations')
        if self.model_observation_complete and (
            self.request_intents == 0 or self.responses_observed != self.request_intents
            or self.reported_model_state == 'unknown'
        ):
            raise ValueError('Incomplete model observations')
