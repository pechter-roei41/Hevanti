# Mac spike

A throwaway experiment, not a Mac version of Hevanti: can a free (ad-hoc signed) Mac app do what Hevanti needs?
Nothing in `System/` uses it. `.github/workflows/mac-spike.yml` builds a small app with its own Python and runs nine checks on
GitHub's Macs (15, 26, 27) on every push to `claude/mac-spike`. Only made-up sound and a made-up slide are used.

`run_checks.py` writes permissions straight into the Mac's permission database. That works only on a throwaway CI machine with
SIP off: never run it on a real Mac. A green run means that the checks ran, not that they passed: read the table on the summary page.
