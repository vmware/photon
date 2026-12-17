# Package-builder regression tests

Run these tests on the designated remote Linux builder. From the checkout root:

```sh
cd /home/sshedi/work/common
/usr/bin/python3 -B -m unittest discover -s support/package-builder/tests -v
```

Use the environment's Python interpreter if a virtual environment is configured.
The suite uses standard-library `unittest` and the builder's existing Python
imports (`requests`, `PyYAML`, and the Docker SDK). It does not require pytest or a
running Docker daemon. A single group can be selected with, for example,
`-p test_repository.py`.

The tests use temporary directories and mock package installation, RPM builds,
Docker, mounts, signing services, and network downloads. Filesystem replacement,
file locks, small subprocesses, and worker threads are exercised directly on the
remote test host. They do not modify the configured build output or repositories.

## Coverage

| Test group | Behavior covered |
| --- | --- |
| `test_build_lifecycle.py` | RPM thread results and exceptions, log parsing, check mode, debug validation, build inputs, provenance/publication order, failed sandbox retention, successful cleanup, bootstrap command construction and real temporary archive extraction |
| `test_dependency_installation_contracts.py` | Caller-owned upgrade ordering, owned/borrowed TDNF cleanup, exact/ranged constraints before building across 24 stage/mode/core/dependency combinations, final sans-snapshot enforcement, parsed ordinary BuildRequires pins and unavailable-constraint failures |
| `test_graph_scheduler_contracts.py` | Global topological order, dependency closures, cycle rejection, shared failure events, delayed failure recording, manager joins active workers and wakes idle workers |
| `test_scheduler.py` | Stage reset, already-built dependencies, duplicate requests, critical-chain priorities, bootstrap runtime cycles, parallel workers, completion and failure wakeups |
| `test_spec_data.py` | Real miniature specs, architecture/subrelease filtering, includes/macros, subpackages, providers, multiversion constraints, runtime closure, parsing-to-scheduling integration |
| `test_versions.py` | Epoch/version/release ordering, equal numeric segments, package/RPM filename parsing, RPM tilde/caret ordering and separator handling |
| `test_sources.py` | Streaming hashes/downloads, checksum validation, cache repair, mirror fallback, atomic replacement, temporary-file cleanup, concurrent cache locking |
| `test_repository.py` | Signed staging, RPM/SRPM destinations, replacement and rollback, hard-link metadata rollback, lock exclusion/concurrency, repository selection, signing command behavior |
| `test_commands.py` | Output, exit status, environment isolation, log files, process-group timeout cleanup, safe filesystem utility behavior |
| `test_tdnf.py` | Local-only refresh caching by metadata generation, retry after errors, concurrent readers, temporary configs, partial initialization, cleanup ordering, installed-package JSON |
| `test_metadata.py` | Shared/local source configuration, duplicate/missing references, epoch-aware snapshots, missing binaries, package-specific source URLs/macros |
| `test_provenance.py` | Input deduplication, output SPDX isolation, repository identities, disabled/required observations, schematic/finalization ordering |
| `test_sandbox.py` | Chroot/nspawn mount and command construction, Docker streams and file transfer, build-container root/lifecycle/network selection |

The suite tests Python-level behavior and the filesystem/concurrency mechanisms
used by the builder. Live Docker/nspawn execution, TDNF dependency solving, full
RPM builds, and distributed-builder operation are outside this suite. Production
validation of those paths still requires a separately configured build run.

## Corrected-defect regressions

The eleven defects initially recorded with `unittest.expectedFailure` are fixed.
Their tests now run as ordinary passing regressions, with added boundary and
failure-path cases. No expected-failure decorators remain in this suite.

| Regression test | Behavior protected |
| --- | --- |
| `test_base_archive_has_separate_tar_destination_option` | Valid tar flags and separate archive/destination arguments; a companion test extracts a real temporary archive. |
| `test_upgrade_exclusions_belong_to_upgrade_transaction` | Each exclusion applies to the upgrade transaction; empty lists add no options or transaction. |
| `test_stage_marker_file_is_closed_explicitly` | Stage-marker writes close their file explicitly. |
| `test_cleanup_failure_does_not_mask_original_installation_error` | The original transaction error survives a secondary owned-helper cleanup error. |
| `test_observation_import_failure_still_closes_input_stream` | Provenance observation inputs close on success and failure. |
| `test_exact_release_requirement_does_not_select_another_release` | Exact version-release requirements cannot select a different release. |
| `test_undefined_negative_optional_macro_expands_default` | `%{!?name:fallback}` expands its fallback only when the macro is undefined. |
| `test_check_only_dependencies_are_separate_from_build_dependencies` | Active check-only dependencies remain separate from ordinary build requirements. |
| `test_tilde_prerelease_sorts_before_final_release` | Tilde prereleases sort before the corresponding final release. |
| `test_caret_snapshot_sorts_between_base_and_next_release` | Caret snapshots sort after the base version and before the next version segment. |
| `test_rpm_ignores_non_special_separators` | Ordinary separators are ignored using RPM's ASCII segment rules. |
