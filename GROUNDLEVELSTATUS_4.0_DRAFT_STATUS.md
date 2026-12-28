# GroundLevelStatus 4.0.0 — implementation branch status

Branch: groundlevelstatus-4.0-draft
Base: main (GroundLevelStatus 3.3.0 Firebase-integrated baseline)

This branch is reserved for the 4.0.0 implementation. The 4.0.0 implementation draft has been prepared locally, but the complete Android project has not yet been committed to this branch. Do not install or treat any draft as a production APK.

## Required release gates
- Preserve User ID + password login and internal Firebase identity mapping.
- Secure Super Admin authentication and server-side authorisation; no client-side privilege escalation.
- Transaction-safe, globally unique employee ID allocation with no ID reuse.
- Employee profile and administration workflows.
- Soft deletion/deactivation with historical record retention.
- Correct task-response progress semantics (Present, Absent, Not Reported are recorded outcomes; blank is pending).
- Existing schedules, alerts, checklists, assignments, reports, offline behavior and Firebase sync regression checks.
- Successful GitHub Actions Android build and device testing.

## Current status
- Branch created from main.
- Production source commit: pending.
- Firebase trusted backend/Super Admin provisioning: pending.
- Android build: not yet run for this branch.
- Device verification: pending.

Do not mark 4.0.0 complete until all release gates pass.
