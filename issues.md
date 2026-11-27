# Issues

## Web app has no assistant yet

The assistant (Assistant 01-04) is in the console only. To add it: `POST /api/assistant/messages {message, conversation_id?}` and `POST /api/assistant/confirmations {conversation_id, token, approve}` returning `AgentReply`, plus `DELETE /api/assistant/conversations/{id}`; build the assistant in `server.py` with `build_assistant`. It needs confirmations on, so fix the issue below first. `Assistant` is not thread-safe, and FastAPI runs sync endpoints on a thread pool, so guard it with a lock.

## Web app does not use Confirm 01 yet

The web app builds its service with confirmations off, so its sensitive calls run without the service asking. The default frontend still hard-codes its own delete confirmation, and series-wide edits and tag merges run without a question. To fix: map `ConfirmationRequired` to an HTTP response carrying the token and message, add an endpoint that calls `confirm`, turn confirmations on in `server.py`, and let the frontend show the service's question.
