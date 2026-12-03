## ADDED Requirements

### Requirement: Library-owned one-shot current-entry admission
The service_lifecycle_engine package SHALL expose
HostObservationScope.enter(entry_file: Path), treating the path as a request,
not authority. It SHALL verify current facts against its fixed deployment policy
immediately before self-Job admission, without a transferable proof or
caller-supplied verification evidence.

#### Scenario: Policy selection is independent of the requested entry
- **GIVEN** the requested entry and working directory differ from the library deployment
- **WHEN** the library reads its entry policy
- **THEN** it uses the fixed co-deployed ops/entry/windows-isolated-serve-v1.json artifact
- **AND** the caller cannot select another policy through its entry path, working directory or environment

#### Scenario: Verify and admit the current entry in one public operation
- **GIVEN** the current isolated direct entry and bootstrap match the fixed deployment policy and are still in the approved early prelude
- **WHEN** HostObservationScope.enter is called with that entry's path
- **THEN** the library performs final verification before exactly one native self-Job admission
- **AND** the returned capability is read-only and its coverage begins at actual admission

#### Scenario: Caller assertions cannot authorize an observer
- **GIVEN** an object, dictionary or eligibility object that claims a valid entry and bootstrap
- **WHEN** the caller supplies that object instead of an entry-path request
- **THEN** the library raises EntryProofError before policy selection, fact collection or native admission

#### Scenario: Late or changed entries are rejected by the final owner
- **GIVEN** a listed entry is already in application phase or its bootstrap no longer matches policy
- **WHEN** the caller invokes the library factory directly
- **THEN** the library rejects it with the original entry diagnostic code and performs zero native admissions
- **AND** an earlier application eligibility result cannot override this decision
- **AND** deterministic refusal before native admission does not consume an admission attempt or mask the same late-entry diagnostic on a subsequent facade call

#### Scenario: A second direct admission cannot replace the original interval
- **GIVEN** this interpreter has already acquired its original host observer
- **WHEN** a caller directly invokes the factory again
- **THEN** the library refuses a second native admission
- **AND** legitimate repeated application access continues to use ai_host's original observer cache

#### Scenario: Native failure is not an alternate admission path
- **GIVEN** final verification succeeds but native self-Job admission fails
- **WHEN** the factory reports the failure
- **THEN** EntryProofError retains the original cause and stable entry_observation_failed code
- **AND** there is no retry, ordinary-entry fallback, empty-inventory success or newly backdated interval
