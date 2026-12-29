# API Reference: Cursor Pagination and Filtering

## Pagination
Use opaque Base64URL cursor parameter and limit (default 50, max 200) ordered by (created_at DESC, id DESC).

## Filtering
Use bracket syntax filter[status]=active; unindexed fields return HTTP 400 ERR_UNINDEXED_FILTER_FIELD.
