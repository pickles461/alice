# Suggested starter issues

These are proposals for contributors. No GitHub issues have been filed.

## Explain invalid settings

The CLI currently reports a general error when a config fails validation.
Identify the offending setting without printing its value or the file path.
Test invalid types, invalid limits and unknown keys with synthetic data.

## Show the prompt budget on request

Add a local command that shows the most recent prompt token count and the
configured reply allowance. Keep it off by default and omit message contents.
Check that clearing the session also resets these counts.

## Improve topic transitions

Recognize “let's change the subject” as a topic switch. Add a two-topic test
showing that an explicit recall request can still access the first topic.
Keep the test independent of a model.
