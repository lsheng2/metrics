import json

from playwright.sync_api import sync_playwright

from ui_web.tests.browser_launch_policy import browser_launch_options

from ui_web.tests import ui_geometry_contract as geometry
from ui_web.tests.dashboard_asset_support import inline_dashboard_assets
from ui_web.tests.required_field_browser_support import REQUIRED_STATE_SCRIPT


class ProviderSetupViewTestSupport:
    def _profile_payload(self):
        return {
            'action': 'save_draft',
            'id': '',
            'profile_id': 'new-provider-profile',
            'provider_id': 'jira',
            'display_name': 'New Provider Profile',
            'lifecycle_state': 'draft',
            'mapping_version': '1',
            'source_population': json.dumps({'native_query_text': 'project = NEW'}),
            'scope_labels': json.dumps({'ip': 'new-ip', 'project_or_product': 'new-project'}),
            'field_bindings': json.dumps({'severity': {'native_field': 'priority'}}),
            'value_mappings': json.dumps({'bug_type_values': ['Bug']}),
            'chart_bindings': json.dumps({'open_bug_trend': {'support_status': 'supported'}}),
            'sync_policy': json.dumps({'live_sync': 'supported'}),
            'readiness_policy': json.dumps({'ready_status': 'ready'}),
        }

    def _hsdes_profile_payload(self):
        payload = self._profile_payload()
        payload.update({
            'profile_id': 'new-hsdes-profile',
            'provider_id': 'hsdes',
            'display_name': 'New HSD-ES Profile',
            'connection_base_url': 'https://hsdes-api.intel.com/rest',
            'connection_auth_mode': 'kerberos',
            'credential_ref': 'profile:local',
            'source_population': json.dumps({'provider_id': 'hsdes', 'ownership_type': 'provider_owned_saved_query'}),
            'field_bindings': json.dumps({'item_id': {'native_field': 'id'}}),
            'chart_bindings': json.dumps({'component_bug': {'support_status': 'supported_from_seed_facts'}}),
        })
        return payload

    def _measure_provider_setup_layout(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            return {
                'desktop': self._measure_provider_setup_viewport(browser, html, 1440, 900),
                'phone': self._measure_provider_setup_viewport(browser, html, 390, 900),
            }
        finally:
            browser.close()
            playwright.stop()

    def _measure_provider_setup_viewport(self, browser, html, width, height):
        page = browser.new_page(viewport={'width': width, 'height': height})
        try:
            page.set_content(html, wait_until='domcontentloaded')
            return page.evaluate("""
                limits => {
                    const editor = document.querySelector('.provider-setup-editor');
                    const advanced = document.querySelector('.provider-advanced-config');
                    const tableBox = document.querySelector('.provider-profile-table-box');
                    const shell = document.querySelector('.provider-tab-shell');
                    const tabBody = document.querySelector('.provider-tab-body');
                    const contextPanel = document.querySelector('.provider-context-panel');
                    const identityRow = document.querySelector('.provider-identity-row');
                    const actions = document.querySelector('.provider-editor-actions');
                    const selectedCheck = document.querySelector('.provider-setup-choice.is-selected .provider-tab-check');
                    const selectedTab = document.querySelector('.provider-tab-list [aria-selected="true"]');
                    const primaryButtons = Array.from(document.querySelectorAll('.provider-row-primary-actions > .button, .provider-row-primary-actions > .provider-row-menu > summary.button'));
                    const primaryButtonHeights = primaryButtons
                        .map(button => Math.round(button.getBoundingClientRect().height))
                        .filter(height => height > 0);
                    const providerChoiceHeights = Array.from(document.querySelectorAll('.provider-setup-choice'))
                        .map(choice => Math.round(choice.getBoundingClientRect().height));
                    const formControlHeights = Array.from(document.querySelectorAll('.provider-form-field .input, .provider-form-field select'))
                        .map(control => Math.round(control.getBoundingClientRect().height))
                        .filter(height => height > 0);
                    const maxHeight = values => values.length ? Math.max(...values) : 0;
                    const minHeight = values => values.length ? Math.min(...values) : 0;
                    return {
                        page_horizontal_overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + limits.OVERFLOW_TOLERANCE,
                        table_horizontal_overflow: tableBox ? tableBox.scrollWidth > tableBox.clientWidth + limits.OVERFLOW_TOLERANCE : false,
                        inventory_visible: tableBox ? tableBox.getBoundingClientRect().height > 0 : false,
                        editor_visible: editor ? editor.getBoundingClientRect().height > 0 : false,
                        provider_choice_count: document.querySelectorAll('.scope-provider-choice').length,
                        advanced_json_open: advanced ? advanced.open : false,
                        primary_action_button_height_delta: maxHeight(primaryButtonHeights) - minHeight(primaryButtonHeights),
                        provider_choice_max_height: maxHeight(providerChoiceHeights),
                        selected_check_visible: selectedCheck ? selectedCheck.getBoundingClientRect().width >= limits.PROVIDER_CHECK_MIN_WIDTH : false,
                        tab_shell_wraps_context: Boolean(shell && contextPanel && identityRow && shell.contains(contextPanel) && shell.contains(identityRow)),
                        tab_body_visible: tabBody ? tabBody.getBoundingClientRect().height > 0 : false,
                        selected_tab_attached_to_body: Boolean(
                            selectedTab && tabBody
                            && Math.abs(selectedTab.getBoundingClientRect().bottom - tabBody.getBoundingClientRect().top) <= limits.TAB_ATTACHMENT_GAP_MAX
                        ),
                        tab_shell_wraps_editor_controls: Boolean(shell && advanced && actions && shell.contains(advanced) && shell.contains(actions)),
                        context_panel_left_border_width: contextPanel ? Math.round(parseFloat(getComputedStyle(contextPanel).borderLeftWidth)) : 0,
                        provider_form_control_height_delta: maxHeight(formControlHeights) - minHeight(formControlHeights),
                    };
                }
            """, geometry.browser_limits())
        finally:
            page.close()

    def _measure_provider_row_menu_visibility(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1660, 'height': 760})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                return page.evaluate("""
                    () => {
                        const menu = document.querySelector('.provider-row-menu');
                        if (menu) {
                            menu.open = true;
                        }
                        const panel = document.querySelector('.provider-row-menu .workbench-menu-panel');
                        const archiveButton = document.querySelector('button[value="archive_profile"]');
                        const duplicateButton = document.querySelector('button[value="duplicate_profile"]');
                        const actionCell = archiveButton ? archiveButton.closest('td') : null;
                        const centerHit = element => {
                            if (!element) {
                                return {matches: false, target: ''};
                            }
                            const rect = element.getBoundingClientRect();
                            const hit = document.elementFromPoint(
                                rect.left + rect.width / 2,
                                rect.top + rect.height / 2
                            );
                            return {
                                matches: hit === element || element.contains(hit),
                                target: hit ? `${hit.tagName}.${hit.className} ${hit.textContent}`.trim().slice(0, 120) : '',
                            };
                        };
                        const rectBottom = element => element ? Math.round(element.getBoundingClientRect().bottom) : 0;
                        const archiveHit = centerHit(archiveButton);
                        const duplicateHit = centerHit(duplicateButton);
                        return {
                            archive_action_in_dom: Boolean(archiveButton),
                            duplicate_action_in_dom: Boolean(duplicateButton),
                            archive_button_hit_target: archiveHit.matches,
                            duplicate_button_hit_target: duplicateHit.matches,
                            archive_hit_target: archiveHit.target,
                            duplicate_hit_target: duplicateHit.target,
                            action_cell_overflow: actionCell ? getComputedStyle(actionCell).overflow : '',
                            action_cell_bottom: rectBottom(actionCell),
                            archive_button_bottom: rectBottom(archiveButton),
                            menu_panel_height: panel ? Math.round(panel.getBoundingClientRect().height) : 0,
                        };
                    }
                """)
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _provider_setup_browser_html(self, html):
        return inline_dashboard_assets(html)

    def _measure_provider_auth_visibility(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                return page.evaluate("""
                    () => {
                        const activePanel = document.querySelector('.provider-auth-panel:not(.is-hidden)');
                        const inactiveInputs = Array.from(document.querySelectorAll('.provider-auth-panel.is-hidden input'));
                        const inactiveInputsDisabledBeforeSwitch = inactiveInputs.every(input => input.disabled);
                        const select = document.querySelector('[data-provider-auth-select]');
                        let cloudEmailVisibleAfterSwitch = false;
                        let cloudEmailValueAfterSwitch = '';
                        if (select) {
                            select.value = 'cloud_basic';
                            select.dispatchEvent(new Event('change', { bubbles: true }));
                            const cloudEmail = document.querySelector('#provider-connection-email');
                            cloudEmailVisibleAfterSwitch = Boolean(
                                cloudEmail
                                && !cloudEmail.disabled
                                && !cloudEmail.closest('.provider-auth-panel').classList.contains('is-hidden')
                            );
                            cloudEmailValueAfterSwitch = cloudEmail ? cloudEmail.value : '';
                        }
                        return {
                            initial_active_text: activePanel ? activePanel.innerText : '',
                            inactive_inputs_disabled: inactiveInputsDisabledBeforeSwitch,
                            cloud_email_visible_after_switch: cloudEmailVisibleAfterSwitch,
                            cloud_email_value_after_switch: cloudEmailValueAfterSwitch,
                        };
                    }
                """)
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_connection_test_result_layout(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                return page.evaluate("""
                    limits => {
                        const result = document.querySelector('#provider-connection-test-result');
                        const actions = document.querySelector('.provider-editor-actions');
                        return {
                            result_visible: result ? result.getBoundingClientRect().height > 0 : false,
                            result_before_actions: Boolean(
                                result && actions
                                && result.getBoundingClientRect().bottom <= actions.getBoundingClientRect().top + limits.ALIGNMENT_TOLERANCE
                            ),
                            result_text: result ? result.innerText : '',
                        };
                    }
                """, geometry.browser_limits())
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_provider_dirty_state(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                initial_dirty_fields = page.locator('.is-dirty-field').count()
                page.fill('#provider-hsdes-saved-query-id', '15017652869')
                dirty_state = page.evaluate("""
                    () => {
                        const field = document.querySelector('#provider-hsdes-saved-query-id');
                        const shell = field.closest('.provider-form-field');
                        const label = document.querySelector('label[for="provider-hsdes-saved-query-id"]');
                        const banner = document.querySelector('[data-dirty-banner]');
                        const cancel = document.querySelector('[data-dirty-reset]');
                        const actions = document.querySelector('.provider-editor-actions');
                        const heights = Array.from(actions.querySelectorAll('.button'))
                            .map(button => Math.round(button.getBoundingClientRect().height))
                            .filter(height => height > 0);
                        const dirtyControl = field.classList.contains('is-dirty-control');
                        field.focus();
                        field.style.transition = 'none';
                        const dirtyBorder = getComputedStyle(field).borderTopColor;
                        field.classList.remove('is-dirty-control');
                        const pristineBorder = getComputedStyle(field).borderTopColor;
                        field.classList.toggle('is-dirty-control', dirtyControl);
                        field.style.removeProperty('transition');
                        return {
                            dirty_field_highlighted: shell.classList.contains('is-dirty-field'),
                            dirty_control_highlighted: dirtyControl,
                            focused_dirty_border_distinct: dirtyBorder !== pristineBorder,
                            dirty_banner_visible: banner ? !banner.classList.contains('is-hidden') : false,
                            dirty_label_text: label ? label.innerText : '',
                            cancel_button_visible: cancel ? cancel.getBoundingClientRect().height > 0 : false,
                            action_button_height_delta: Math.max(...heights) - Math.min(...heights),
                            action_gap_px: Math.round(parseFloat(getComputedStyle(actions).columnGap || getComputedStyle(actions).gap || '0')),
                        };
                    }
                """)
                page.click('[data-dirty-reset]')
                page.wait_for_function("() => document.querySelectorAll('.is-dirty-field').length === 0")
                after_cancel = page.evaluate("""
                    () => {
                        const banner = document.querySelector('[data-dirty-banner]');
                        return {
                            after_cancel_value: document.querySelector('#provider-hsdes-saved-query-id').value,
                            after_cancel_dirty_fields: document.querySelectorAll('.is-dirty-field').length,
                            after_cancel_banner_visible: banner ? !banner.classList.contains('is-hidden') : false,
                        };
                    }
                """)
                return {'initial_dirty_fields': initial_dirty_fields, **dirty_state, **after_cancel}
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_existing_provider_editor_action_state(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                initial = page.evaluate("""
                    () => {
                        const save = document.querySelector('.provider-editor-actions button[value="save_draft"]');
                        const enable = document.querySelector('.provider-editor-actions button[value="enable_profile"]');
                        const test = document.querySelector('.provider-editor-actions button[value="test_connection"]');
                        return {
                            save_text: save ? save.textContent.trim() : '',
                            save_disabled: save ? save.disabled : false,
                            enable_disabled: enable ? enable.disabled : false,
                            test_connection_disabled: test ? test.disabled : true,
                        };
                    }
                """)
                page.fill('#provider-display-name', 'Chiplet 2A Jira updated')
                edited = page.evaluate("""
                    () => {
                        const save = document.querySelector('.provider-editor-actions button[value="save_draft"]');
                        const enable = document.querySelector('.provider-editor-actions button[value="enable_profile"]');
                        const banner = document.querySelector('[data-dirty-banner]');
                        return {
                            save_disabled_after_edit: save ? save.disabled : true,
                            enable_disabled_after_edit: enable ? enable.disabled : false,
                            dirty_banner_visible_after_edit: banner ? !banner.classList.contains('is-hidden') : false,
                        };
                    }
                """)
                page.click('[data-dirty-reset]')
                page.wait_for_function("""
                    () => {
                        const save = document.querySelector('.provider-editor-actions button[value="save_draft"]');
                        return save && save.disabled;
                    }
                """)
                after_reset = page.evaluate("""
                    () => {
                        const save = document.querySelector('.provider-editor-actions button[value="save_draft"]');
                        return {
                            save_disabled_after_reset: save ? save.disabled : false,
                        };
                    }
                """)
                return {**initial, **edited, **after_reset}
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_provider_editor_secondary_surfaces(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                return page.evaluate("""
                    limits => {
                        const summary = document.querySelector('.provider-advanced-config summary');
                        const actions = document.querySelector('.provider-editor-actions');
                        const signature = document.querySelector('.dashboard-signature-grid');
                        const signatureValues = Array.from(document.querySelectorAll('.dashboard-signature-value'));
                        const summaryStyle = summary ? getComputedStyle(summary) : null;
                        const actionsRect = actions ? actions.getBoundingClientRect() : null;
                        const signatureRect = signature ? signature.getBoundingClientRect() : null;
                        return {
                            advanced_summary_height: summary ? Math.round(summary.getBoundingClientRect().height) : 0,
                            advanced_summary_cursor: summaryStyle ? summaryStyle.cursor : '',
                            advanced_summary_display: summaryStyle ? summaryStyle.display : '',
                            signature_item_count: document.querySelectorAll('.dashboard-signature-item').length,
                            signature_horizontal_overflow: signature ? signature.scrollWidth > signature.clientWidth + limits.OVERFLOW_TOLERANCE : true,
                            signature_values_fit: signatureValues.every(value => value.scrollWidth <= value.clientWidth + limits.OVERFLOW_TOLERANCE),
                            actions_to_signature_gap: actionsRect && signatureRect ? Math.round(signatureRect.top - actionsRect.bottom) : 0,
                        };
                    }
                """, geometry.browser_limits())
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()

    def _measure_provider_required_validation(self, html):
        html = self._provider_setup_browser_html(html)
        launch_options = browser_launch_options(default_channel=None)
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(**launch_options)
        try:
            page = browser.new_page(viewport={'width': 1280, 'height': 820})
            try:
                page.set_content(html, wait_until='domcontentloaded')
                page.click('.provider-editor-actions button[value="save_draft"]')
                save_draft = page.evaluate(REQUIRED_STATE_SCRIPT)
                page.fill('#provider-profile-id', 'hsdes-required-test')
                page.fill('#provider-display-name', 'HSD-ES Required Test')
                page.click('.provider-editor-actions button[value="test_connection"]')
                test_connection = page.evaluate(REQUIRED_STATE_SCRIPT)
                return {
                    'save_draft_missing_names': save_draft['missing_names'],
                    'save_draft_summary_visible': save_draft['summary_visible'],
                    'save_draft_focused_id': save_draft['focused_id'],
                    'save_draft_messages': save_draft['messages'],
                    'test_connection_missing_names': test_connection['missing_names'],
                    'test_connection_summary_visible': test_connection['summary_visible'],
                    'test_connection_focused_id': test_connection['focused_id'],
                    'test_connection_messages': test_connection['messages'],
                }
            finally:
                page.close()
        finally:
            browser.close()
            playwright.stop()
