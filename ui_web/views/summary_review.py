import json

from django.shortcuts import redirect
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views import View

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.app.api.factories import build_capture_archive_service
from project_management.app.api.summary_analysis import AnalysisError
from ui_web.project_access import ProjectAccessError, private_no_store
from ui_web.summary_review_forms import SummaryAdoptionForm
from ui_web.views.project_management_views import ProjectAccessMixin


class SummaryReviewView(ProjectAccessMixin, View):
    archive_factory = staticmethod(build_capture_archive_service)

    def get(self, request, project_id, stage_id, summary_id):
        try:
            actor = self.actor(request)
            if request.GET:
                raise AnalysisError('ANALYSIS_INVALID')
            review = self.archive_factory().read_analysis_review(
                actor, str(project_id), str(stage_id), str(summary_id),
            )
            ids = {'project_id': project_id, 'stage_id': stage_id, 'summary_id': summary_id}
            return self.render_private(request, 'projects/reports/summary_review.html', {
                **ids, 'review': review,
                'trust_label': _('Human adopted') if review.trust_level == 'human_adopted' else _('Not human reviewed'),
                'form': SummaryAdoptionForm(initial={
                    'expected_revision': review.revision, 'expected_content_sha256': review.candidate_sha256,
                }),
                'candidate_json': json.dumps(dict(review.candidate), ensure_ascii=False, indent=2),
                'evidence_entries': tuple({
                    'ref_id': item['ref_id'], 'text': json.dumps(item['value'], ensure_ascii=False, indent=2),
                } for item in review.evidence),
                'project_language_return_url': reverse('ui_web:summary_review', kwargs=ids),
            })
        except (ProjectAccessError, ProjectError, ArchiveError, AnalysisError) as error:
            return self.error_response(request, error)

    def post(self, request, project_id, stage_id, summary_id):
        try:
            actor = self.actor(request)
            fields = set(SummaryAdoptionForm.base_fields)
            if (request.GET or set(request.POST) - fields - {'csrfmiddlewaretoken'}
                    or any(len(request.POST.getlist(name)) != 1 for name in fields)):
                raise AnalysisError('ANALYSIS_INVALID')
            form = SummaryAdoptionForm(request.POST)
            if not form.is_valid():
                raise AnalysisError('ANALYSIS_INVALID')
            self.archive_factory().adopt_analysis(
                actor, str(project_id), str(stage_id), str(summary_id), **form.cleaned_data,
            )
            return private_no_store(redirect(
                'ui_web:summary_review', project_id=project_id, stage_id=stage_id, summary_id=summary_id,
            ))
        except (ProjectAccessError, ProjectError, ArchiveError, AnalysisError) as error:
            return self.error_response(request, error)

    def error_response(self, request, error):
        if isinstance(error, ArchiveError):
            status = 409 if error.code == 'ARCHIVE_BUSY' else 503
            return self.ui_error_response(request, _('AI summary review is temporarily unavailable.'), status)
        if isinstance(error, AnalysisError):
            conflict = error.code == 'ANALYSIS_ACCEPTANCE_CONFLICT'
            message = (_('The candidate or source changed. Review the current candidate before adopting.')
                       if conflict else _('The AI summary review could not be verified.'))
            return self.ui_error_response(request, message, 409 if conflict else 400)
        return super().error_response(request, error)
