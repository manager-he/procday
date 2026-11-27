# Issues

## Web app does not use Confirm 01 yet

The web app builds its service with confirmations off, so its sensitive calls run without the service asking. The default frontend still hard-codes its own delete confirmation, and series-wide edits and tag merges run without a question. To fix: map `ConfirmationRequired` to an HTTP response carrying the token and message, add an endpoint that calls `confirm`, turn confirmations on in `server.py`, and let the frontend show the service's question.
