# Development rules

Follow the organization's CODE_PRINCIPLES.md and TESTING.md. Keep core code
renderer-independent, use descriptive camelCase identifiers and classes,
keep business rules in one implementation, and separate logical stages with
blank lines (Rule 20). Test actual publishing scenarios using the installed
package; site-specific browser acceptance and snapshots belong to the consuming
sites. Run the core suite and both consumers' original suites before upgrading
a production dependency. For a bug, reproduce it in a failing regression test
before fixing it. Do not include site data or proprietary templates.

Run `python -m pip install -e .` and
`python -m unittest discover -s tests -p '*Test.py' -v` locally. Confirm the
public and private release gates for the same reviewed candidate before upgrading
consumer pins. The private gate must stay in the private repository.
