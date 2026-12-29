# Security Policy: External Partner OAuth 2.1

## Grants & Lifetimes
Requires OAuth 2.1 auth_code + PKCE (S256) or private_key_jwt. Access tokens expire in 15m (900s); refresh tokens rotate single-use over 14d.

## Scopes
Maximum 5 granular scopes per token; wildcard (*) scopes are rejected.
