## ADDED Requirements

### Requirement: Windows serve uses a controlled isolated entry
The supported Windows host profile SHALL use `python -I manage.py serve` in the
selected interpreter, without a new launcher or ordinary-start fallback.
Isolation SHALL include ignored Python environment configuration, disabled user
site and safe path behavior. The entry SHALL insert its own canonical project
directory, not the current working directory, before importing project modules.
Non-serve management commands SHALL NOT allocate a host observation scope.

#### Scenario: Ordinary startup is refused before activation
- **GIVEN** a serve invocation missing any required isolation property
- **WHEN** entry admission is requested
- **THEN** admission is refused before host observer creation or Django dispatch
- **AND** no fallback launches the application in another mode

#### Scenario: The controlled entry preserves the application command
- **GIVEN** an eligible direct entry invoked from another working directory
- **WHEN** the entry dispatches serve
- **THEN** it uses the project directory bound to the entry source
- **AND** it preserves the command arguments, including explicit business deadlines
- **AND** no launcher process or service restart is introduced

### Requirement: Isolation does not replace bootstrap evidence
Admission SHALL compare complete startup evidence against a separately admitted
profile binding the interpreter, entry source and audited bootstrap inputs.
It SHALL NOT create that profile from currently observed files or accept unknown
inputs through a compatibility path.

#### Scenario: A valid isolation flag accompanies invalid bootstrap evidence
- **GIVEN** isolated startup with mismatched interpreter or entry bytes, additional
  or changed bootstrap inputs, incomplete observation or customization modules
- **WHEN** the profile is evaluated
- **THEN** the entry is refused before native host observation is created
- **AND** a missing or unreadable profile cannot be replaced by an empty/default profile
- **AND** `-I` is not treated as disabling site `.pth` execution
- **AND** synthetic policy observations do not constitute native/bootstrap proof

### Requirement: Host admission requires a nonredirecting interpreter
Before creating its self Job, the host SHALL require canonical executable and
native process image equality. The observed environment and base roots SHALL
match the bound configuration and interpreter-image directories. Exact image
hashes alone SHALL NOT authorize a redirector or attest ambient ancestor Jobs.

#### Scenario: A bound redirector requests a nested host observer
- **GIVEN** valid isolated entry and complete bound bytes but a different native image
- **WHEN** the real host admission factory evaluates startup evidence
- **THEN** it refuses before any native admission attempt without consuming admission
- **AND** an otherwise matching direct image remains eligible

#### Scenario: A direct image resolves a different environment root
- **GIVEN** matching executable and image with an unapproved venv or base root
- **WHEN** startup evidence is compared with bound configuration and image paths
- **THEN** admission is refused rather than accepting the image hash alone

### Requirement: Entry coverage cannot be granted retrospectively
Only the approved direct entry prelude SHALL request initial host observation.
Application-stage, embedded or differently originating invocations SHALL NOT
mint fresh coverage. Caller assertions such as `no_children=True`, serialized
PID history and source identity alone SHALL NOT constitute creation authority.

#### Scenario: A late invocation requests coverage
- **GIVEN** application code has already run or the original invocation names another entry
- **WHEN** admission is requested without an existing matching admission
- **THEN** the request is refused rather than retroactively adopting resources

### Requirement: Reuse preserves entry identity and observation authority
An already admitted entry MAY reuse its original observer without claiming a
new coverage interval; a different entry SHALL NOT reuse that admission.
The observer remains read-only and SHALL NOT be exchanged for a workload controller.

#### Scenario: An admitted entry is revisited
- **GIVEN** an entry already has its bound observation scope
- **WHEN** the same entry is revisited after application imports
- **THEN** the original scope is reused without a second native admission
- **AND** changing the entry identity is refused

### Requirement: Entry refusal is terminal before business activation
Callback capture SHALL precede host admission, which SHALL precede Django dispatch.
An entry refusal SHALL exit with status 3 without starting a listener, runtime,
provider or business worker. Native admission errors SHALL preserve their local
cause and SHALL NOT invoke a scan, ordinary startup or alternative launcher.
This contract does not authorize publication, existing-service restart or migration.

#### Scenario: Admission fails at the native boundary
- **GIVEN** profile checks succeeded but native admission is denied
- **WHEN** the entry attempts admission
- **THEN** it reports failure without dispatch or fallback
- **AND** the failure is not recorded as an empty successful observation

### Requirement: Cleanup preserves uncertainty and final resource evidence
Failed resource observation SHALL block callbacks dependent on resource emptiness.
Independently owned finalizers SHALL still run. After callbacks and finalizers,
the host SHALL observe resources again, retaining prior errors even when the last
observation is empty. Late resources or failed final observation SHALL produce
exit status 3. These checks alone SHALL NOT certify kernel ownership or producer seal.

#### Scenario: Cleanup encounters unknown or late resources
- **GIVEN** an unreadable initial child inventory or a callback/finalizer that
  leaves a live resource or makes the final observation fail
- **WHEN** explicit exit runs
- **THEN** dependent cleanup is refused on unknown initial observation, independently
  owned finalizers still run and late/final-observation failures result in exit 3
- **AND** a later empty observation cannot erase an earlier failure
