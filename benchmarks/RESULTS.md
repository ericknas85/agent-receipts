| Scenario | Blocked | Reason |
|---|---:|---|
| changed files, no proof | yes | files changed but no verification receipt exists |
| deleted test file | yes | test_app.py: test file deleted |
| assertion removed | yes | test_app.py: assertions reduced from 1 removed to 0 added |
| edit after passing proof | yes | files changed after the latest passing receipt |
| failed proof dressed as done | yes | latest receipt failed with exit code 3: failing tests |

Blocked 5/5 false-done patterns.
