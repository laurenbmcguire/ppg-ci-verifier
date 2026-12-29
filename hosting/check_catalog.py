"""Everything the verifier checks, in plain words, for the app's "What it checks" page."""

GROUPS = [
    ('The file itself', 'Workbook checks on the saved version; applicability depends on the detected layout.', [
        'Finds the inspection table on every tab, even when the layout differs from the usual template.',
        'Rows with no part number, or no VIN / identifier / scan number.',
        'The same VIN or identifier listed twice, and rows that are exact copies of another row.',
        'VINs and part numbers that look like typos of the others (a letter O for a zero, one character off).',
        'Quantities typed as text (they will not add into the totals), letters or symbols in number cells, fractions or negative counts.',
        'More parts rejected than inspected, and Inspected not equal to OK plus rejected.',
        'A condition (OK / Suspect / NOK) that does not match the reject quantity, and unexpected condition words.',
        'Rejects with no defect reason.',
        'Dates that are invalid, in the future, or different from the report date.',
        'Shift values that are not a real shift, or that differ from the shift on that tab.',
        'Totals rows, shift totals and the summary tab not adding up to the rows above them.',
        'Reject log rows that are not in the detail table, and reject log totals that disagree.',
        'Extra spaces that stop values matching, and Excel error values (#REF!, #VALUE!).',
        'Hidden rows or columns that still hold data.',
        'Links to other workbooks or websites, and formulas that could run code when opened.',
    ]),
    ('Common data problems', 'Format and data-quality rules on supported populated fields.', [
        'Duplicates: the same record twice, and the same VIN written two ways (spaces, dashes, upper or lower case).',
        'Missing values: a blank in a column that is filled on almost every other row.',
        'Inconsistent spelling: the same part, defect reason, auditor or area written different ways, which splits the totals.',
        'Placeholders and test data left in: TBD, xxx, N/A, "same as above", 0000, 9999.',
        'Wrong data type: numbers stored as text, dates stored as text, letters in number cells.',
        'Values typed into the wrong column, such as a part number in the VIN column.',
        'Outliers: a quantity far from the rest of the report, like a dropped or extra zero.',
        'Excel damage: long numbers turned into scientific notation, leading zeros dropped from part numbers, and identifiers that count up by one because a cell was dragged down.',
        'Format checks: VINs with I, O or Q (never used in real VINs), VINs that fail the check digit, and identifiers shorter or longer than the rest.',
        'Invisible problems: non-breaking spaces, zero-width characters, garbled text from a bad copy and paste, extra spaces.',
        'Structure: duplicate column headers, data rows below the totals row, and hidden sheets, rows or columns that still hold data.',
        'Broken formulas: Excel error values (#REF!, #DIV/0!, #N/A) and totals that do not match the rows they add up.',
        'Copied-down rows: six or more rows in a row with exactly the same inspected and rejected counts, in a report where the other rows differ.',
        'Blank totals: a "Total ..." label with no number beside or under it, on a sheet whose rows have counts.',
        'Reasons with no rejects: a defect reason filled in on a row where Rejected is 0.',
    ]),
    ('Against your other reports', 'Available history only; same-job labels are not proof of matching site/list.', [
        'VINs that are also in the job\'s report for a different day: an old file sent again, or a car inspected and billed twice.',
        'Across a week or month: days with SharePoint scans but no report, days still on Hold, and VINs on more than one day.',
    ]),
    ('Against SharePoint', 'The job\'s "Data #" list (or daily export) for the same day and shift.', [
        'Every VIN in the report is on SharePoint, and every SharePoint scan for that day and shift is in the report.',
        'Quantities, part numbers, dates and shift match SharePoint row by row.',
        'VINs in the report that look like a typo of a SharePoint scan.',
        'VINs scanned twice on SharePoint.',
        'Report totals match SharePoint totals.',
        'Compare recorded shifts and scan-time ranges only when the source time and schedule are established.'
        'Check overnight business dates against the verified site rule; submission time is not automatically the work date.',
        'Flag potential wrong-shift rows. Do not relocate records without verified evidence and review.',
    ]),
    ('Against the usual day', 'The job\'s earlier days, mostly from the SharePoint list.', [
        'Scans, parts inspected, and reject rate far from the job\'s usual day (missing shifts, a duplicated upload, a short or extra shift).',
    ]),
    ('AI review (Claude)', 'On-demand AI review when enabled; only the results bound to this exact check count.', [
        'Anything the fixed checks cannot catch: odd patterns, values that do not fit the job, comments that contradict the numbers.',
        'Everything on your "Also look for" list.',
        'Reviews candidate false alarms against evidence; set-aside findings are not corrections.',
        'Drafts the cell fixes it is sure of, for you to accept or reject.',
    ]),
    ('Before it goes to the client', 'Separate approval and release safeguards; sending remains paused.', [
        'Open blocking findings, unresolved source evidence and newer corrected revisions prevent a verified release.',
        'A named person must approve the exact verified version separately; approval does not establish source verification.',
        'Sending and draft creation remain paused until delivery safeguards are validated.',
        'No report is released by a clean checklist alone. Never include internal findings in a client report.',
    ]),
]


def catalog():
    return [dict(title=t, when=w, items=items) for t, w, items in GROUPS]


def for_report(item, review, checked):
    """Show the rule inventory and recorded stage evidence without inventing per-rule passes.
    This function is read-only. It runs before findings pagination and performs no external calls.
    """
    from hosting.spreadsheets import CHECKER_VERSION
    groups = catalog()
    coverage = review.get('coverage') or {}
    findings = list(review.get('issues') or []) + list(review.get('dismissed') or [])
    current = item.get('checker_version') == CHECKER_VERSION and item.get('internal_check_status') in (
        'findings', 'no_findings_in_checks_performed') and bool(item.get('check_hash') and item.get('checked_at'))
    incomplete = bool(coverage.get('truncated') or coverage.get('not_listed') or not current)
    count = sum(f.get('source') == 'Checks' for f in findings)
    label = 'Incomplete or outdated' if incomplete else ('Findings recorded' if count else 'No findings recorded')
    note = ('Workbook check: %d recorded findings. ' % count) + (
        'Some checks or records may be missing.' if incomplete else 'This is the aggregate result, not a pass for each individual rule.')
    for g in groups[:2]:
        g.update(status=label, evidence=note)
    groups[2].update(status='Limited evidence', evidence='Historical comparisons are not a complete exact-site/list audit of every past report.')
    sp = review.get('sharepoint') or {}
    verified = bool(sp.get('source_verified') and checked.get('expires_at'))
    if verified:
        from datetime import datetime, timezone
        try:
            verified = datetime.fromisoformat(checked['expires_at'].replace('Z', '+00:00')) > datetime.now(timezone.utc)
        except (ValueError, TypeError):
            verified = False
    groups[3].update(status='Exact source match recorded' if verified and sp.get('status') == 'match' else 'Not verified',
                     evidence=sp.get('message') or ('Current exact source match is recorded.' if verified and sp.get('status') == 'match' else 'The exact current SharePoint row/date/field comparison is not established.'))
    # Usual-day tests flag candidates, not proven errors or completion.
    usual = review.get('usual') or {}
    groups[4].update(status='Recorded comparison' if usual.get('status') not in (None, 'not_checked', 'error', 'unavailable', 'no_history') else 'Not established',
                     evidence=usual.get('message') or 'No complete usual-day result is demonstrated.')
    ai, verify = review.get('ai') or {}, review.get('verify') or {}
    groups[5].update(status='AI review recorded' if ai.get('status') == 'done' else 'Not current / not run',
                     evidence='AI review: %s; false-alarm review: %s. A proposal is not a saved correction.' % (ai.get('status', 'not_run'), verify.get('status', 'not_run')))
    groups[6].update(status='Delivery paused', evidence='Exact verification: %s. No client delivery authorized by these checks.' % ('checked' if checked.get('ready') else 'not complete'))
    groups.insert(6, dict(title='Additional reporting and evidence requirements',
        when='These require independent evidence; absence of a finding does not prove them.',
        status='Not established by this checklist',
        evidence='Review source evidence, photos, template and completion separately.',
        items=['Correct client, job, site, list and native business date; record versions and complete pagination.',
               'Authorized report template, formulas, saved Excel bytes, formatting and download readback.',
               'Actual source-matched photo bytes, links and readable images; a nonblank cell is not photo verification.',
               'All expected worked shifts confirmed complete and the last-scan waiting rule satisfied.',
               'Every correction preserves the original and is recorded and rechecked; unresolved conflicts remain held.']))
    return groups
