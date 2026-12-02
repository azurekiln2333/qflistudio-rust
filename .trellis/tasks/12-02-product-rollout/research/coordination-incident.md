# Accidental Android CLI bootstrap

## Observed event

On 2026-12-02 at 10:35:20-10:35:26 Asia/Shanghai, a P3 Herdr handoff
used an apostrophe inside a single-quoted PowerShell argument. The shell
interpreted parts of the message as commands, including `android main`.
The tool response at `2026-12-02T02:35:26.573Z` reported downloading the
Android CLI, unpacking its embedded installation, then rejecting `main` as
an invalid command. This violated the cloud-only execution policy.

The existing launcher resolves to
`D:/ProgramData/Android/Sdk/cmdline-tools/latest/bin/android.exe`.
Its creation and write times are 2026-09-01 23:23:30; it was not created by
this incident. No project build, test, lint or README probe ran in this step.
The incident is also disclosed in `readme-review.md`.

## Read-only inventory

The coordinator inspected directory entries and timestamps without executing
the launcher, reading credentials or downloading artifacts.

| Newly created root | Files | Bytes | File creation times, Asia/Shanghai |
| --- | ---: | ---: | --- |
| `C:/Users/lichengyu/.android/bin` | 1 | 76,160,664 | 2026-12-02 10:35:20 |
| `C:/Users/lichengyu/.android/cli` | 205 | 263,098,860 | 2026-12-02 10:35:23-10:35:25 |
| Total | 206 | 339,259,524 | |

The first root contains `android-cli.exe`. The second contains `bundles/`,
`analytics/` and `tos_displayed`. Neither inventory contains reparse points.
The process inventory found no executable running from these roots at the
inspection time. A bounded top-level inventory of the user's Windows Temp
directory found no entries created between 10:34:00 and 10:36:30.
This establishes the two observed bootstrap roots, not an exhaustive audit
of operating-system or network side effects.

Disposition: retain both roots in place. No file was deleted or moved.
The existing shared SDK, Android credentials, other Android state and other
applications remain outside this incident's cleanup scope. These runtime files
are not repository content and will not be committed. Repository Git status
showed only the assigned rollout changes and the pre-existing user icon.

## Coordination correction

Send Herdr prose from a PowerShell single-quoted here-string assigned to a
variable, then pass that variable as one argument. Do not place prose with
apostrophes inside a single surrounding quote or interpolate it as shell code.
The coordinator issued this rule in P3's fresh handoff and the other active
worker handoffs. Git Bash slash commands still require `MSYS_NO_PATHCONV=1`.

The incident is separate from earlier socket exhaustion and model-provider
errors. It is not a passing local validation result or permission for local
tool bootstrap. Product validation remains on GitHub-hosted runners.
