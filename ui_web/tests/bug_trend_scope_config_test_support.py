from playwright.sync_api import sync_playwright

from ui_web.tests.browser_launch_policy import browser_launch_options

from bug_metrics.app.api import bug_trend_api
from jira_sync.app.api.scope_metadata import ScopeConfigOptions, TrackerFieldOption, TrackerOption
from ui_web.tests import ui_geometry_contract as geometry
from ui_web.tests.dashboard_asset_support import inline_dashboard_assets
from ui_web.tests.required_field_browser_support import REQUIRED_STATE_SCRIPT


class FakeScopeMetadataFacade:
    def __init__(self):
        self.selected_projects = []

    def get_scope_config(self, scope_id):
        from bug_metrics.app.api import bug_trend_api
        return bug_trend_api.get_scope_config(scope_id)

    def scope_config_from_post(self, post_data):
        from ui_web.facades.bug_trend_facade import BugTrendFacade
        from bug_metrics.app.api import bug_trend_api
        return BugTrendFacade(bug_trend_api).scope_config_from_post(post_data)

    def get_scope_metadata_options(self, config, selected_projects=None):
        self.selected_projects.append(selected_projects or [])
        return {'warnings': ['Metadata refresh failed: offline'], 'options': None}

    def source_mode_context(self, config, query_data=None, scope_metadata=None):
        from ui_web.facades.bug_trend_facade import BugTrendFacade
        from bug_metrics.app.api import bug_trend_api
        return BugTrendFacade(bug_trend_api).source_mode_context(config, query_data, scope_metadata)

    def get_query_builder_metadata_validation(self, config, scope_metadata):
        from ui_web.facades.bug_trend_facade import BugTrendFacade
        from bug_metrics.app.api import bug_trend_api
        return BugTrendFacade(bug_trend_api).get_query_builder_metadata_validation(config, scope_metadata)

class FakeSuccessfulScopeMetadataApi:
    def discover_scope_options(self, *args, **kwargs):
        return successful_scope_metadata_options()


def successful_scope_metadata_options():
    return ScopeConfigOptions(
        projects=[TrackerOption('STDEL', 'STDEL')],
        item_types=[TrackerOption('1', 'Bug')],
        statuses=[TrackerOption('11', 'Open')],
        resolutions=[TrackerOption('21', 'Fixed')],
        priorities=[TrackerOption('31', 'P1-Critical')],
        fields=[
            TrackerFieldOption('customfield_12345', 'Severity', 'Severity (customfield_12345)'),
            TrackerFieldOption('customfield_36102', 'Storage', 'Storage (customfield_36102)'),
            TrackerFieldOption('customfield_40030', 'Component Label', 'Component Label (customfield_40030)'),
        ],
        components=[TrackerOption('41', 'Emulation')],
        versions=[TrackerOption('51', '2026.01')],
    )


class FakeSuccessfulScopeMetadataFacade(FakeScopeMetadataFacade):
    def get_scope_metadata_options(self, config, selected_projects=None):
        self.selected_projects.append(selected_projects or [])
        return successful_scope_metadata_options()


class FakePartialScopeMetadataFacade(FakeScopeMetadataFacade):
    def get_scope_metadata_options(self, config, selected_projects=None):
        self.selected_projects.append(selected_projects or [])
        return {
            'warnings': ['Unable to load component metadata'],
            'options': ScopeConfigOptions(
                projects=[TrackerOption('STDEL', 'STDEL')],
                fields=[TrackerFieldOption('customfield_12345', 'Severity', 'Severity (customfield_12345)')],
            ),
        }


class FakeEmptyScopeMetadataFacade(FakeScopeMetadataFacade):
    def get_scope_metadata_options(self, config, selected_projects=None):
        self.selected_projects.append(selected_projects or [])
        return ScopeConfigOptions()




class BugTrendScopeConfigViewTestSupport:
    def _post_payload(self, scope, critical_high_values):
        return {
            'id': str(scope.id),
            'name': scope.name,
            'ip': scope.ip,
            'project_label': scope.project_label,
            'jql': scope.jql,
            'bug_type_values': '\n'.join(scope.bug_type_values),
            'open_status_values': '\n'.join(scope.open_status_values),
            'fixed_status_values': '\n'.join(scope.fixed_status_values),
            'closed_status_values': '\n'.join(scope.closed_status_values),
            'terminal_excluded_status_values': '\n'.join(scope.terminal_excluded_status_values),
            'fixed_resolution_values': '\n'.join(scope.fixed_resolution_values),
            'closed_resolution_values': '\n'.join(scope.closed_resolution_values),
            'reopen_status_values': '\n'.join(scope.reopen_status_values),
            'severity_field': scope.severity_field,
            'critical_high_values': critical_high_values,
            'medium_low_values': '\n'.join(scope.medium_low_values),
            'component_field': scope.component_field,
            'owner_field': scope.owner_field,
            'team_field': scope.team_field,
            'milestone_field': scope.milestone_field,
            'fix_version_field': scope.fix_version_field,
            'package_version_field': scope.package_version_field,
            'display_fields': '\n'.join(scope.display_fields),
            'timezone': scope.timezone,
            'bucket_granularity': scope.bucket_granularity,
            'enabled': 'on',
        }

    def _measure_scope_config_provider_tabs(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            return {
                'desktop': self._measure_scope_config_provider_tabs_viewport(browser, html, 1440, 900),
                'phone': self._measure_scope_config_provider_tabs_viewport(browser, html, 390, 900),
            }
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_config_dirty_state(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                initial_dirty_fields = page.locator('.is-dirty-field').count()
                page.fill('#scope-name', 'Unsaved scope name')
                return page.evaluate("""
                    ({initialDirtyFields, limits}) => {
                        const field = document.querySelector('#scope-name');
                        const shell = field.closest('.scope-config-form-field');
                        const label = document.querySelector('label[for="scope-name"]');
                        const banner = document.querySelector('[data-dirty-banner]');
                        const cancel = document.querySelector('.scope-editor-actions button[value="discard"]');
                        const actions = document.querySelector('.scope-editor-actions');
                        const heights = Array.from(actions.querySelectorAll('.button'))
                            .map(button => Math.round(button.getBoundingClientRect().height))
                            .filter(height => height > 0);
                        return {
                            initial_dirty_fields: initialDirtyFields,
                            dirty_field_highlighted: shell.classList.contains('is-dirty-field'),
                            dirty_control_highlighted: field.classList.contains('is-dirty-control'),
                            dirty_banner_visible: banner ? !banner.classList.contains('is-hidden') : false,
                            dirty_label_text: label ? label.innerText : '',
                            cancel_button_visible: cancel ? cancel.getBoundingClientRect().height > 0 : false,
                            action_button_height_delta: Math.max(...heights) - Math.min(...heights),
                            action_gap_px: Math.round(parseFloat(getComputedStyle(actions).columnGap || getComputedStyle(actions).gap || '0')),
                            page_horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                        };
                    }
                """, {'initialDirtyFields': initial_dirty_fields, 'limits': geometry.browser_limits()})
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_editor_signature_spacing(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                return page.evaluate("""
                    limits => {
                        const actions = document.querySelector('.scope-editor-actions');
                        const signature = document.querySelector('.dashboard-signature-grid');
                        const values = Array.from(document.querySelectorAll('.dashboard-signature-value'));
                        const actionsRect = actions ? actions.getBoundingClientRect() : null;
                        const signatureRect = signature ? signature.getBoundingClientRect() : null;
                        return {
                            signature_item_count: document.querySelectorAll('.dashboard-signature-item').length,
                            signature_horizontal_overflow: signature ? signature.scrollWidth > signature.clientWidth + limits.OVERFLOW_TOLERANCE : true,
                            signature_values_fit: values.every(value => value.scrollWidth <= value.clientWidth + limits.OVERFLOW_TOLERANCE),
                            actions_to_signature_gap: actionsRect && signatureRect ? Math.round(signatureRect.top - actionsRect.bottom) : 0,
                        };
                    }
                """, geometry.browser_limits())
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_query_builder_metadata_controls(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            return {
                'desktop': self._measure_scope_query_builder_metadata_controls_viewport(browser, html, 1280, 900),
                'phone': self._measure_scope_query_builder_metadata_controls_viewport(browser, html, 390, 900),
            }
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_query_builder_metadata_controls_viewport(self, browser, html, width, height):
        page = browser.new_page(viewport={'width': width, 'height': height})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            priority_picker = page.locator('[data-searchable-value-picker]:has(#query-builder-priorities)')
            priority_picker.locator('[data-searchable-value-picker-toggle]').click()
            priority_picker.locator('[data-searchable-value-picker-option][data-searchable-value-picker-value="P1-Critical"]').click()
            page.locator('textarea[name="query_builder_resolutions"]').fill('Fixed')
            return page.evaluate("""
                limits => ({
                    page_horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                    issue_type_value: document.querySelector('textarea[name="query_builder_issue_types"]').value,
                    component_value: document.querySelector('textarea[name="query_builder_components"]').value,
                    metadata_option_count: document.querySelectorAll('[data-searchable-value-picker-option]').length,
                    custom_field_option_count: document.querySelectorAll('.scope-query-builder-custom-field [data-searchable-value-picker-option]').length,
                    preview_value: document.querySelector('#query-builder-preview').value,
                })
            """, geometry.browser_limits())
        finally:
            page.close()

    def _measure_scope_query_builder_empty_metadata_layout(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            return page.evaluate("""
                () => {
                    const isVisible = node => Boolean(node.offsetWidth || node.offsetHeight || node.getClientRects().length);
                    const advancedControls = Array.from(document.querySelectorAll(
                        '.scope-query-builder-advanced input, .scope-query-builder-advanced textarea'
                    ));
                    return {
                        visible_advanced_control_count: advancedControls.filter(isVisible).length,
                        advanced_summary_count: document.querySelectorAll('.scope-query-builder-advanced summary').length,
                        editable_picker_count: document.querySelectorAll('[data-searchable-value-picker]').length,
                        picker_statuses: Array.from(document.querySelectorAll('[data-searchable-value-picker-status]')).map(node => node.textContent.trim()),
                        open_advanced_count: document.querySelectorAll('.scope-query-builder-advanced[open]').length,
                        empty_messages: Array.from(document.querySelectorAll('.scope-query-builder-empty')).map(node => node.textContent.trim()),
                        body_text: document.body.innerText,
                    };
                }
            """)
        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _measure_scope_query_builder_picker_after_mode_switch(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            before = page.evaluate("""
                () => ({
                    query_checked: document.querySelector('#source-mode-query-builder').checked,
                    project_disabled: document.querySelector('#query-builder-project').disabled,
                    toggle_disabled: document.querySelector('#query-builder-project-toggle').disabled,
                    toggle_text: document.querySelector('#query-builder-project-toggle').innerText.trim(),
                })
            """)
            page.locator('label[for="source-mode-query-builder"]').click()
            after = page.evaluate("""
                () => ({
                    query_checked: document.querySelector('#source-mode-query-builder').checked,
                    project_disabled: document.querySelector('#query-builder-project').disabled,
                    toggle_disabled: document.querySelector('#query-builder-project-toggle').disabled,
                    toggle_text: document.querySelector('#query-builder-project-toggle').innerText.trim(),
                })
            """)
            return {'before': before, 'after': after}
        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _measure_scope_query_builder_searchable_field_picker(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            picker = page.locator('.scope-query-builder-custom-field [data-searchable-value-picker]').first
            page.locator('textarea[name="query_builder_custom_values_1"]').fill('Persistent')
            picker.locator('[data-searchable-value-picker-toggle]').click()
            picker.locator('[data-searchable-value-picker-search]').fill('stor')
            visible_labels = picker.locator('[data-searchable-value-picker-option]:visible').evaluate_all(
                'options => options.map(option => option.textContent.trim())'
            )
            picker.locator('[data-searchable-value-picker-option][data-searchable-value-picker-value="customfield_36102"]').click()
            return page.evaluate("""
                labels => {
                    const field = document.querySelector('input[name="query_builder_custom_field_1"]');
                    const menu = document.querySelector('.scope-query-builder-custom-field [data-searchable-value-picker-menu]');
                    const shell = field.closest('.scope-config-form-field');
                    return {
                        visible_labels: labels,
                        selected_value: field.value,
                        selected_options: Array.from(document.querySelectorAll('.scope-query-builder-custom-field [data-searchable-value-picker-option][aria-selected="true"]')).map(option => option.textContent.trim()),
                        preview_value: document.querySelector('#query-builder-preview').value,
                        menu_hidden_after_select: menu.hidden,
                        dirty_field_highlighted: shell.classList.contains('is-dirty-field'),
                    };
                }
            """, visible_labels)
        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _measure_scope_required_validation(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                page.click('.scope-editor-actions button[value="save_draft"]')
                save_draft = page.evaluate(REQUIRED_STATE_SCRIPT)
                page.fill('#scope-name', 'Required visual scope')
                page.fill('#scope-jql', 'project = STDEL')
                page.fill('#scope-bug-types', 'Bug')
                page.click('.scope-editor-actions button[value="save_enable"]')
                enable = page.evaluate(REQUIRED_STATE_SCRIPT)
                return {
                    'save_draft_missing_names': save_draft['missing_names'],
                    'save_draft_visible_border_count': save_draft['visible_border_count'],
                    'save_draft_summary_visible': save_draft['summary_visible'],
                    'save_draft_focused_id': save_draft['focused_id'],
                    'save_draft_messages': save_draft['messages'],
                    'enable_missing_names': enable['missing_names'],
                    'enable_visible_border_count': enable['visible_border_count'],
                    'enable_summary_visible': enable['summary_visible'],
                    'enable_focused_id': enable['focused_id'],
                    'enable_messages': enable['messages'],
                }
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_config_provider_tabs_viewport(self, browser, html, width, height):
        page = browser.new_page(viewport={'width': width, 'height': height})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            return page.evaluate("""
                limits => {
                    const shell = document.querySelector('.scope-config-provider-panel.provider-tab-shell');
                    const workflowFrame = document.querySelector('.scope-config-provider-workflow');
                    const tabBody = document.querySelector('.provider-tab-body');
                    const contextGrid = document.querySelector('.scope-provider-grid');
                    const detailPanel = document.querySelector('.scope-provider-detail-panel');
                    const sourcePanel = document.querySelector('.scope-config-source-panel, textarea[name="jql"]');
                    const mappingSection = document.querySelector('#scope-bug-types');
                    const actionBar = document.querySelector('.scope-editor-actions');
                    const profileSelect = document.querySelector('select[name="profile_id"]');
                    const selectedTab = document.querySelector('.provider-tab-list [aria-selected="true"]');
                    const selectedCheck = selectedTab ? selectedTab.querySelector('.provider-tab-check') : null;
                    const providerChoiceHeights = Array.from(document.querySelectorAll('.provider-tab-list .provider-setup-choice'))
                        .map(choice => Math.round(choice.getBoundingClientRect().height));
                    const formControlHeights = Array.from(document.querySelectorAll('.scope-config-form-field .input, .scope-config-form-field select'))
                        .map(control => Math.round(control.getBoundingClientRect().height))
                        .filter(height => height > 0);
                    const maxHeight = values => values.length ? Math.max(...values) : 0;
                    const minHeight = values => values.length ? Math.min(...values) : 0;
                    const selectedTabUnderlineColor = selectedTab ? getComputedStyle(selectedTab).borderBottomColor : '';
                    const workflowBorderColor = workflowFrame ? getComputedStyle(workflowFrame).borderLeftColor : '';
                    return {
                        page_horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                        tab_count: document.querySelectorAll('.provider-tab-list [role="tab"]').length,
                        selected_check_visible: selectedCheck ? selectedCheck.getBoundingClientRect().width >= limits.PROVIDER_CHECK_MIN_WIDTH : false,
                        tab_shell_wraps_provider_content: Boolean(
                            shell && contextGrid && detailPanel && profileSelect
                            && shell.contains(contextGrid)
                            && shell.contains(detailPanel)
                            && shell.contains(profileSelect)
                        ),
                        tab_body_visible: tabBody ? tabBody.getBoundingClientRect().height > 0 : false,
                        selected_tab_attached_to_body: Boolean(
                            selectedTab && tabBody
                            && Math.abs(selectedTab.getBoundingClientRect().bottom - tabBody.getBoundingClientRect().top) <= limits.TAB_ATTACHMENT_GAP_MAX
                        ),
                        selected_tab_is_hsdes: selectedTab ? selectedTab.textContent.includes('HSD-ES') : false,
                        selected_tab_underline_is_blue: selectedTabUnderlineColor === 'rgb(28, 126, 214)',
                        workflow_frame_is_blue: workflowBorderColor === 'rgb(28, 126, 214)',
                        workflow_frame_wraps_work_area: Boolean(
                            workflowFrame && shell && sourcePanel && mappingSection && actionBar
                            && workflowFrame.contains(shell)
                            && workflowFrame.contains(sourcePanel)
                            && workflowFrame.contains(mappingSection)
                            && workflowFrame.contains(actionBar)
                        ),
                        detail_panel_left_border_width: detailPanel ? Math.round(parseFloat(getComputedStyle(detailPanel).borderLeftWidth)) : 0,
                        provider_choice_max_height: maxHeight(providerChoiceHeights),
                        scope_form_control_height_delta: maxHeight(formControlHeights) - minHeight(formControlHeights),
                    };
                }
            """, geometry.browser_limits())
        finally:
            page.close()

    def _measure_scope_library_row_actions(self, html):
        html = inline_dashboard_assets(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            import_file_visible_initial = page.locator('.scope-import-panel').is_visible()
            page.locator('.scope-import-menu summary').click()
            import_file_visible_after_open = page.locator('.scope-import-panel').is_visible()
            page.locator('.scope-import-menu').evaluate('menu => { menu.open = false; }')
            page.locator('.scope-library-header .page-header__title').hover()
            page.wait_for_timeout(180)
            help_result = page.evaluate("""
                () => {
                    const helpTip = document.querySelector('.help-tip');
                    const iconHelpTip = document.querySelector('.help-tip.is-icon');
                    const helpTipBubble = helpTip ? getComputedStyle(helpTip, '::after') : null;
                    const helpTipRect = helpTip ? helpTip.getBoundingClientRect() : null;
                    const iconHelpTipRect = iconHelpTip ? iconHelpTip.getBoundingClientRect() : null;
                    return {
                        help_tip_visible_on_hover: helpTipBubble ? Number(helpTipBubble.opacity) > 0.9 : false,
                        help_tip_width: helpTipRect ? Math.round(helpTipRect.width) : 0,
                        icon_help_tip_width: iconHelpTipRect ? Math.round(iconHelpTipRect.width) : 0,
                    };
                }
            """)
            page.locator('.scope-row-menu summary').first.click()
            result = page.evaluate("""
                limits => {
                    const actions = document.querySelector('tbody tr .scope-primary-actions');
                    const primaryButtons = Array.from(actions.querySelectorAll(':scope > .button, :scope > .scope-row-menu > summary.button'));
                    const primaryRects = primaryButtons.map(button => button.getBoundingClientRect());
                    const panel = actions.querySelector('.workbench-menu-panel').getBoundingClientRect();
                    const cell = actions.closest('td').getBoundingClientRect();
                    const menu = actions.querySelector('.scope-row-menu');
                    const archiveButton = actions.querySelector('button[value="disable"]');
                    const archiveRect = archiveButton ? archiveButton.getBoundingClientRect() : null;
                    return {
                        same_row: primaryRects.length >= 2 && Math.abs(primaryRects[0].top - primaryRects[1].top) <= limits.ALIGNMENT_TOLERANCE,
                        primary_heights: Array.from(new Set(primaryRects.map(rect => Math.round(rect.height)))).sort((a, b) => a - b),
                        primary_widths: Array.from(new Set(primaryRects.map(rect => Math.round(rect.width)))).sort((a, b) => a - b),
                        panel_width: Math.round(panel.width),
                        action_cell_width: Math.round(cell.width),
                        archive_action_visible: archiveRect !== null && archiveRect.width > 0 && archiveRect.height > 0,
                        horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                        open_after_summary_click: menu.open,
                    };
                }
            """, geometry.browser_limits())
            result.update(help_result)
            result['import_file_visible_initial'] = import_file_visible_initial
            result['import_file_visible_after_open'] = import_file_visible_after_open
            page.locator('.app-crumbs__page').click()
            result['open_after_blank_click'] = page.locator('.scope-row-menu').first.evaluate('menu => menu.open')
            page.locator('.scope-row-menu summary').first.click()
            page.keyboard.press('Escape')
            result['open_after_escape'] = page.locator('.scope-row-menu').first.evaluate('menu => menu.open')
            return result
        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _measure_scope_library_delete_confirmation(self, html, confirmation):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            page.locator('button[value="delete_archived"]').evaluate("button => { button.closest('details').open = true; }")
            page.evaluate("""
                confirmation => {
                    window.__deleteResult = {
                        submitted: false,
                        confirm_message: '',
                        prompt_message: '',
                        prompt_default: '',
                        posted_confirmation: '',
                    };
                    window.confirm = message => {
                        window.__deleteResult.confirm_message = message;
                        return true;
                    };
                    window.prompt = (message, defaultValue) => {
                        window.__deleteResult.prompt_message = message;
                        window.__deleteResult.prompt_default = defaultValue || '';
                        return confirmation;
                    };
                    const form = document.querySelector('button[value="delete_archived"]').closest('form');
                    form.addEventListener('submit', event => {
                        event.preventDefault();
                        window.__deleteResult.submitted = true;
                        window.__deleteResult.posted_confirmation = new FormData(form).get('delete_confirmation') || '';
                    });
                }
            """, confirmation)
            page.locator('button[value="delete_archived"]').click()
            return page.evaluate("() => window.__deleteResult")
        finally:
            page.close()
            browser.close()
            playwright.stop()

    def _measure_scope_library_responsive_table(self, html):
        html = self._scope_library_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            return {
                'wide': self._measure_scope_library_viewport(browser, html, 1920, 900),
                'desktop': self._measure_scope_library_viewport(browser, html, 1532, 768),
                'medium': self._measure_scope_library_viewport(browser, html, 1180, 820),
                'phone': self._measure_scope_library_viewport(browser, html, 390, 900),
            }
        finally:
            browser.close()
            playwright.stop()

    def _measure_scope_library_viewport(self, browser, html, width, height):
        page = browser.new_page(viewport={'width': width, 'height': height})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            return page.evaluate("""
                limits => {
                    const rows = Array.from(document.querySelectorAll('.scope-library-table tbody tr'));
                    const bodyRowHeights = rows.map(row => Math.round(row.getBoundingClientRect().height));
                    const primaryActionLeftOffsets = rows
                        .map(row => {
                            const cell = row.querySelector('td.scope-col-actions');
                            const actions = row.querySelector('.scope-primary-actions');
                            if (!cell || !actions) {
                                return null;
                            }
                            return Math.round(actions.getBoundingClientRect().left - cell.getBoundingClientRect().left);
                        })
                        .filter(offset => offset !== null);
                    const firstActions = document.querySelector('tbody tr .scope-primary-actions');
                    const actionRects = firstActions
                        ? Array.from(firstActions.querySelectorAll(':scope > .button, :scope > form .button, :scope > .scope-row-menu > summary.button')).map(button => button.getBoundingClientRect())
                        : [];
                    const hashCell = document.querySelector('.scope-library-table tbody td.scope-col-hash');
                    const ipCell = document.querySelector('.scope-library-table tbody td.scope-col-ip');
                    const projectCell = document.querySelector('.scope-library-table tbody td.scope-col-project');
                    const lifecycle = document.querySelector('.scope-lifecycle-guide');
                    const thead = document.querySelector('.scope-library-table thead');
                    const firstCell = document.querySelector('.scope-library-table tbody td');
                    return {
                        page_horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                        table_horizontal_overflow: document.querySelector('.scope-library-table-box').scrollWidth > document.querySelector('.scope-library-table-box').clientWidth + limits.OVERFLOW_TOLERANCE,
                        scope_lifecycle_height: lifecycle ? Math.round(lifecycle.getBoundingClientRect().height) : 0,
                        max_body_row_height: Math.max(...bodyRowHeights),
                        actions_wrap: actionRects.length >= 2 && Math.abs(actionRects[0].top - actionRects[1].top) > limits.ALIGNMENT_TOLERANCE,
                        primary_action_left_offset_delta: Math.max(...primaryActionLeftOffsets) - Math.min(...primaryActionLeftOffsets),
                        hash_column_display: hashCell ? getComputedStyle(hashCell).display : '',
                        ip_column_display: ipCell ? getComputedStyle(ipCell).display : '',
                        project_column_display: projectCell ? getComputedStyle(projectCell).display : '',
                        thead_display: thead ? getComputedStyle(thead).display : '',
                        first_cell_display: firstCell ? getComputedStyle(firstCell).display : '',
                    };
                }
            """, geometry.browser_limits())
        finally:
            page.close()

    def _scope_library_browser_html(self, html):
        return inline_dashboard_assets(html)
