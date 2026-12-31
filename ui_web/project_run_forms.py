from django import forms
from django.utils.translation import gettext_lazy as _

from project_management.app.api.project_runs import FRAGMENT_RECIPE, FragmentBudget, FragmentRunRequest, RunRequest
from project_management.app.api.reports import TemplateSelection
from ui_web.report_forms import new_command_id


class ProjectRunSubmitForm(forms.Form):
    command_id = forms.UUIDField(widget=forms.HiddenInput)
    expected_stage_hash = forms.CharField(widget=forms.HiddenInput, min_length=64, max_length=64)
    template_id = forms.ChoiceField(choices=(('daily-standup', 'Daily standup'),))
    template_version = forms.ChoiceField(choices=(('1', '1'),), widget=forms.HiddenInput)
    timezone = forms.CharField(max_length=128)
    analysis_recipe = forms.ChoiceField(
        label=_('Summary processing'), required=False,
        choices=(('', _('Standard (single task)')), (FRAGMENT_RECIPE, _('Bounded fragments (large input)'))),
        help_text=_('No automatic fallback; bounded fragments use up to 16 fragments and one merge per item.'),
    )

    def request(self):
        arguments = (
            str(self.cleaned_data['command_id']),
            self.cleaned_data['expected_stage_hash'],
            TemplateSelection(
                self.cleaned_data['template_id'],
                self.cleaned_data['template_version'],
                {},
            ),
            self.cleaned_data['timezone'],
        )
        if self.cleaned_data['analysis_recipe'] == FRAGMENT_RECIPE:
            return FragmentRunRequest(*arguments, recipe=FRAGMENT_RECIPE, budget=FragmentBudget())
        return RunRequest(*arguments)


class ProjectRunRevisionForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1)


def run_submit_form(stage, data=None):
    return ProjectRunSubmitForm(data, initial={
        'command_id': new_command_id(),
        'expected_stage_hash': stage.definition_hash,
        'template_id': 'daily-standup',
        'template_version': '1',
        'timezone': 'Asia/Shanghai',
        'analysis_recipe': '',
    })
