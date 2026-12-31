from __future__ import annotations

from typing import Any
from django.http import HttpRequest, JsonResponse
from djangospice.http.headers import HTMXHeaders

from .response import Response



def response(
    content: str | bytes = b"",
    *,
    status: int = 200,
    content_type: str = "text/html; charset=utf-8",
    template: str | None = None,
    context: dict[str, Any] | None = None,
    htmx_headers: HTMXHeaders | None = None,
) -> Response:
    return Response(
        content, 
        status=status, 
        content_type=content_type, 
        template=template, 
        context=context, 
        htmx_headers=htmx_headers
    )


def json_response(data: Any) -> JsonResponse:
    if getattr(data, "to_dict"):
        data = data.to_dict()
    return JsonResponse(data)


def redirect_to(to: str,) -> Response:
    return Response.redirect_to(to)


def navigate_to(
    to: str,
    *,
    target: str | None = "spice-app",
    select: str | None = "spice-app",
    swap: str | None = "innerHTML",
    
) -> Response:

    return Response.navigate_to(
        to=to,
        target=target,
        swap=swap,
        select=select
    )


def back(request: HttpRequest, fallback: str | None = None):

    if getattr(request, "htmx_headers", False):
        url = request.headers.get("HX-Current-URL")
    else:
        url = request.headers.get("Referer")

    url = url or fallback or request.get_full_path()

    return navigate_to(url)

