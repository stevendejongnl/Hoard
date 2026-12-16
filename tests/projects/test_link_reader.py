from collections.abc import Callable

import httpx

from app.projects.infrastructure.link_reader import fetch_og

REAL_CLIENT = httpx.AsyncClient


def client_factory_answering(handler: Callable[[httpx.Request], httpx.Response]):
    def build(**options):
        return REAL_CLIENT(transport=httpx.MockTransport(handler), **options)

    return build


EMPTY = {"title": None, "description": None, "image_url": None, "print_settings": None}

MAKERWORLD_DESIGN = {
    "title": "Benchy",
    "summary": "A boat",
    "coverUrl": "https://cdn/cover.png",
    "instances": [
        {
            "extention": {
                "modelInfo": {
                    "projectSettings": {"layerHeight": "0.2", "wallLoops": 3, "sparseInfillDensity": "15%"},
                    "compatibility": {"nozzleDiameter": 0.4, "devProductName": "X1"},
                }
            }
        }
    ],
}

PRINTABLES_MODEL = {
    "data": {
        "print": {
            "name": "Clip",
            "summary": "A clip",
            "image": {"filePath": "media/clip.png"},
            "materials": [{"name": "PLA"}, {"name": None}, {"name": "PETG"}],
            "layerHeights": [0.2],
            "nozzleDiameters": [0.4],
            "weight": 12,
            "numPieces": 2,
        }
    }
}


async def test_makerworld_design_gives_title_cover_and_print_settings():
    factory = client_factory_answering(lambda request: httpx.Response(200, json=MAKERWORLD_DESIGN))
    result = await fetch_og("https://makerworld.com/en/models/123-benchy", factory)
    assert result == {
        "title": "Benchy",
        "description": "A boat",
        "image_url": "https://cdn/cover.png",
        "print_settings": {
            "layer_height": "0.2mm",
            "walls": 3,
            "infill": "15%",
            "nozzle": "0.4mm",
            "printer": "X1",
        },
    }


async def test_makerworld_design_without_instances_has_no_print_settings():
    factory = client_factory_answering(lambda request: httpx.Response(200, json={"title": "T", "instances": []}))
    result = await fetch_og("https://makerworld.com/en/models/123-t", factory)
    assert result["title"] == "T"
    assert result["print_settings"] is None


async def test_makerworld_url_without_model_id_gives_an_empty_result():
    factory = client_factory_answering(lambda request: httpx.Response(200, json=MAKERWORLD_DESIGN))
    assert await fetch_og("https://makerworld.com/nope", factory) == EMPTY


async def test_printables_url_without_model_id_gives_an_empty_result():
    factory = client_factory_answering(lambda request: httpx.Response(200, json=PRINTABLES_MODEL))
    assert await fetch_og("https://www.printables.com/nope", factory) == EMPTY


async def test_makerworld_numeric_layer_height_keeps_the_title_and_the_setting():
    design = {"title": "T", "instances": [{"extention": {"modelInfo": {"projectSettings": {"layerHeight": 0.2}}}}]}
    factory = client_factory_answering(lambda request: httpx.Response(200, json=design))
    result = await fetch_og("https://makerworld.com/en/models/123-t", factory)
    assert result["title"] == "T"
    assert result["print_settings"] == {"layer_height": "0.2mm"}


async def test_printables_model_gives_title_image_and_print_settings():
    factory = client_factory_answering(lambda request: httpx.Response(200, json=PRINTABLES_MODEL))
    result = await fetch_og("https://www.printables.com/model/77-clip", factory)
    assert result == {
        "title": "Clip",
        "description": "A clip",
        "image_url": "https://media.printables.com/media/clip.png",
        "print_settings": {
            "layer_height": [0.2],
            "nozzle": [0.4],
            "material": "PLA, PETG",
            "weight_g": "12g",
            "parts": "2",
        },
    }


async def test_printables_model_that_does_not_exist_is_empty():
    factory = client_factory_answering(lambda request: httpx.Response(200, json={"data": {"print": None}}))
    assert await fetch_og("https://www.printables.com/model/77-x", factory) == EMPTY


async def test_open_graph_page_gives_title_description_and_image_in_either_attribute_order():
    html = (
        '<meta property="og:title" content=" Hi ">'
        '<meta content="Desc" property="og:description">'
        '<meta property="og:image" content="https://i/x.png">'
    )
    factory = client_factory_answering(lambda request: httpx.Response(200, text=html))
    assert await fetch_og("https://example.com/a", factory) == {
        "title": "Hi",
        "description": "Desc",
        "image_url": "https://i/x.png",
        "print_settings": None,
    }


async def test_page_without_open_graph_title_falls_back_to_the_title_tag():
    factory = client_factory_answering(lambda request: httpx.Response(200, text="<title> Plain </title>"))
    assert (await fetch_og("https://example.com/a", factory))["title"] == "Plain"


async def test_empty_open_graph_title_falls_back_to_nothing_without_a_title_tag():
    factory = client_factory_answering(
        lambda request: httpx.Response(200, text='<meta property="og:title" content="">')
    )
    assert await fetch_og("https://example.com/a", factory) == EMPTY


async def test_a_failing_request_gives_the_empty_result():
    factory = client_factory_answering(lambda request: httpx.Response(404))
    assert await fetch_og("https://example.com/a", factory) == EMPTY


async def test_an_apostrophe_in_a_double_quoted_open_graph_value_is_kept():
    html = '<meta property="og:title" content="Bob\'s Benchy">'
    factory = client_factory_answering(lambda request: httpx.Response(200, text=html))
    assert (await fetch_og("https://example.com/a", factory))["title"] == "Bob's Benchy"


async def test_a_double_quote_in_a_single_quoted_open_graph_value_is_kept():
    html = "<meta content='The \"Big\" Boat' property='og:title'>"
    factory = client_factory_answering(lambda request: httpx.Response(200, text=html))
    assert (await fetch_og("https://example.com/a", factory))["title"] == 'The "Big" Boat'


async def test_html_entities_in_open_graph_values_are_decoded():
    html = '<meta property="og:description" content="Tom &amp; Jerry &#39;s">'
    factory = client_factory_answering(lambda request: httpx.Response(200, text=html))
    assert (await fetch_og("https://example.com/a", factory))["description"] == "Tom & Jerry 's"


async def test_html_entities_in_the_title_tag_are_decoded():
    factory = client_factory_answering(lambda request: httpx.Response(200, text="<title>Tom &amp; Jerry</title>"))
    assert (await fetch_og("https://example.com/a", factory))["title"] == "Tom & Jerry"


async def test_a_host_that_only_mentions_makerworld_in_its_path_is_scraped_not_sent_to_the_makerworld_api():
    requested_hosts: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested_hosts.append(request.url.host)
        return httpx.Response(200, text="<title>Other</title>")

    await fetch_og("https://evil.example/makerworld.com/en/models/5", client_factory_answering(answer))
    assert requested_hosts == ["evil.example"]


async def test_a_host_that_only_mentions_printables_in_its_query_is_scraped_not_sent_to_the_printables_api():
    requested_hosts: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested_hosts.append(request.url.host)
        return httpx.Response(200, text="<title>Other</title>")

    await fetch_og("https://evil.example/?next=printables.com/model/5", client_factory_answering(answer))
    assert requested_hosts == ["evil.example"]


async def test_a_subdomain_of_makerworld_still_uses_the_makerworld_api():
    requested_hosts: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requested_hosts.append(request.url.host)
        return httpx.Response(200, json=MAKERWORLD_DESIGN)

    await fetch_og("https://www.makerworld.com/en/models/5", client_factory_answering(answer))
    assert requested_hosts == ["makerworld.com"]


async def test_a_url_that_is_not_http_is_never_requested():
    requests: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text="<title>x</title>")

    assert await fetch_og("file:///etc/passwd", client_factory_answering(answer)) == EMPTY
    assert requests == []


async def test_a_redirect_is_followed_to_the_page_that_holds_the_open_graph_tags():
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/short":
            return httpx.Response(302, headers={"location": "https://example.com/long"})
        return httpx.Response(200, text='<meta property="og:title" content="Landed">')

    result = await fetch_og("https://example.com/short", client_factory_answering(answer))
    assert result["title"] == "Landed"


def redirecting_handler(hops: int) -> Callable[[httpx.Request], httpx.Response]:
    def answer(request: httpx.Request) -> httpx.Response:
        step = int(request.url.params.get("step", "0"))
        if step < hops:
            return httpx.Response(302, headers={"Location": f"https://example.com/a?step={step + 1}"})
        return httpx.Response(200, text="<title>Arrived</title>")

    return answer


async def test_a_page_behind_three_redirects_is_read():
    factory = client_factory_answering(redirecting_handler(3))
    assert (await fetch_og("https://example.com/a", factory))["title"] == "Arrived"


async def test_a_page_behind_four_redirects_gives_the_empty_result():
    factory = client_factory_answering(redirecting_handler(4))
    assert await fetch_og("https://example.com/a", factory) == EMPTY


async def test_a_page_on_a_lan_address_is_still_read():
    factory = client_factory_answering(lambda request: httpx.Response(200, text="<title>Printer</title>"))
    assert (await fetch_og("http://192.168.1.20/page", factory))["title"] == "Printer"


class CountingBody(httpx.AsyncByteStream):
    """An endless page that counts the bytes the reader takes from it."""

    def __init__(self, first_chunk: bytes) -> None:
        self.first_chunk = first_chunk
        self.bytes_taken = 0

    async def __aiter__(self):
        yield self.first_chunk
        self.bytes_taken += len(self.first_chunk)
        filler = b"x" * 65536
        for _ in range(1024):
            yield filler
            self.bytes_taken += len(filler)


async def test_the_body_is_read_to_one_megabyte_and_no_further():
    body = CountingBody(b"<title>Big</title>")
    factory = client_factory_answering(lambda request: httpx.Response(200, stream=body))
    assert (await fetch_og("https://example.com/a", factory))["title"] == "Big"
    assert body.bytes_taken <= 1024 * 1024 + 65536


async def test_an_open_graph_tag_after_the_first_megabyte_is_not_seen():
    class LateTag(CountingBody):
        async def __aiter__(self):
            filler = b"x" * 65536
            for _ in range(20):
                yield filler
            yield b'<meta property="og:title" content="Late">'

    factory = client_factory_answering(lambda request: httpx.Response(200, stream=LateTag(b"")))
    assert await fetch_og("https://example.com/a", factory) == EMPTY
