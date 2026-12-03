# Proposed one-shot entry oracle amendment

Approved by the owner at2026-12-03 23:17 (bd000fd); applied exactly. The first two file changes move the original32 IO seams
to their final verifier owner without changing business assertions or node ids.
The N6 changes retain every existing assertion and add direct-library refusal in
the SAME late child: no extra process, probe, deadline or native execution marker.
The native-attempt spy moves to the actual native boundary, not the facade call.
No native body has been executed by applying this patch.

```diff
*** Begin Patch
*** Update File: ai_host/tests/entry_admission_support.py
@@
     subject = import_module('ai_host.entry_admission')
+    verifier = import_module('service_lifecycle_engine._host_entry')
@@
     monkeypatch.setattr(subject, '_admitted_entry', None)
-    monkeypatch.setattr(subject, '_read_entry_profile', read_profile)
-    monkeypatch.setattr(subject, '_read_current_entry_facts', read_facts)
-    monkeypatch.setattr(subject, '_enter_host_observer', enter_observer)
+    monkeypatch.setattr(verifier, '_admission_state', 'new')
+    monkeypatch.setattr(verifier, '_read_entry_profile', read_profile)
+    monkeypatch.setattr(verifier, '_read_current_entry_facts', read_facts)
+    monkeypatch.setattr(verifier, '_enter_host_observer', enter_observer)
@@
-        subject=subject, profile=profile, facts=facts, events=events, observer=observer,
+        subject=subject, verifier=verifier, profile=profile, facts=facts, events=events, observer=observer,
*** Update File: ai_host/tests/test_windows_entry_admission_contract.py
@@
-        monkeypatch.setattr(harness.subject, '_read_entry_profile', unavailable)
+        monkeypatch.setattr(harness.verifier, '_read_entry_profile', unavailable)
@@
-    monkeypatch.setattr(harness.subject, '_read_current_entry_facts', unreadable)
+    monkeypatch.setattr(harness.verifier, '_read_current_entry_facts', unreadable)
*** Update File: ai_host/tests/owned_host_entry_proposal.py
@@
     from ai_host import entry_admission
+    from service_lifecycle_engine import EntryProofError, HostObservationScope
+    from service_lifecycle_engine import _host_entry as verifier
     import os
@@
-    profile = entry_admission._read_entry_profile(ENTRY)
-    facts = entry_admission._read_current_entry_facts(ENTRY)
+    profile = verifier._read_entry_profile(ENTRY)
+    facts = verifier._read_current_entry_facts(ENTRY)
@@
-    original_enter = entry_admission._enter_host_observer
+    original_enter = verifier._enter_host_observer
@@
-    entry_admission._enter_host_observer = witnessed_enter
+    verifier._enter_host_observer = witnessed_enter
     try:
+        try:
+            HostObservationScope.enter(ENTRY)
+        except EntryProofError as error:
+            library_code = error.code
+        else:
+            raise AssertionError("late direct-library entry was admitted")
+        assert library_code == "entry_not_fresh"
         try:
             entry_admission.admit_current_entry(ENTRY)
@@
-        entry_admission._enter_host_observer = original_enter
+        verifier._enter_host_observer = original_enter
@@
         "pid": os.getpid(), "code": code, "phase": facts["phase"],
+        "direct_library_code": library_code,
*** Update File: ai_host/tests/test_owned_host_native_proposal.py
@@
         assert refusal["code"] == "entry_not_fresh" and refusal["phase"] == "application"
+        assert refusal["direct_library_code"] == "entry_not_fresh"
*** End Patch
```
