# Security policy

Use the latest version of this project. By default the tool reads only the input bundle files and dictionary path supplied by the user. Preview mode writes no bundle files. With `--write`, generated bundles go only to the selected output directory; an existing output file requires `--force`. A JSON report is written only when `--report` is supplied, and its path must not alias an input, dictionary, or generated bundle.

For a suspected vulnerability, contact the repository owner privately through GitHub rather than posting sensitive details in a public issue. Do not include real application bundles, credentials, private dictionaries, or personal data in a report.
