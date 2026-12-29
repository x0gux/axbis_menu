"""Collect the public Tool cafeteria menu for the scheduled GitHub workflow."""
import os

import jwt
import requests
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from tool_menu import collect_tool_menu

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
ISSUER = "https://token.actions.githubusercontent.com"
AUDIENCE = "https://axbis-menu.vercel.app/internal/crawl-tool"
WORKFLOW = "x0gux/axbis_menu/.github/workflows/crawl_meal.yml@refs/heads/main"
keys = jwt.PyJWKClient(f"{ISSUER}/.well-known/jwks", timeout=5)


def authorize(authorization):
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "GitHub Actions token required")
    try:
        key = keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, key.key, algorithms=["RS256"], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["exp", "iat", "nbf"]},
        )
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "GitHub signing keys unavailable")
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid GitHub Actions token")
    if (
        claims.get("repository_id") != "1356915018"
        or claims.get("workflow_ref") != WORKFLOW
        or claims.get("ref") != "refs/heads/main"
        or claims.get("event_name") not in {"schedule", "workflow_dispatch"}
    ):
        raise HTTPException(403, "Only the production meal workflow can collect menus")


@app.post("/internal/crawl-tool")
def crawl_tool(authorization: str | None = Header(default=None)):
    authorize(authorization)
    region = os.environ.get("VERCEL_REGION")
    aws_region = os.environ.get("AWS_REGION")
    if region != "icn1" or (aws_region and aws_region != "ap-northeast-2"):
        raise HTTPException(503, f"Expected Seoul, got Vercel {region}, AWS {aws_region}")
    try:
        with requests.Session() as session:
            session.headers["User-Agent"] = "axbis-menu/1.0 (+https://github.com/x0gux/axbis_menu)"
            menu = collect_tool_menu(session)
    except requests.HTTPError as error:
        raise HTTPException(502, f"Tool News returned HTTP {error.response.status_code}")
    except requests.RequestException:
        raise HTTPException(502, "Tool News connection failed")
    except ValueError as error:
        raise HTTPException(502, str(error))
    return JSONResponse(menu, headers={"Cache-Control": "no-store", "X-Crawl-Region": region})
