"""What is read from a link: the Open Graph tags of a page, and the answers of the MakerWorld and Printables APIs."""

from app.projects.domain.link_metadata import (
    EMPTY_LINK_METADATA,
    cover_of_enriched_link,
    is_host_or_subdomain,
    is_http_url,
    makerworld_design_id,
    makerworld_metadata,
    open_graph_metadata,
    printables_metadata,
    printables_model_id,
)


def test_the_open_graph_tags_of_a_page_give_title_description_and_image():
    html = (
        '<meta property="og:title" content="Box"><meta content="A box" property="og:description">'
        "<meta property='og:image' content='https://x/y.png'>"
    )
    assert open_graph_metadata(html) == {
        "title": "Box",
        "description": "A box",
        "image_url": "https://x/y.png",
        "print_settings": None,
    }


def test_a_page_without_an_open_graph_title_uses_its_title_tag():
    assert open_graph_metadata("<title> Plain page </title>")["title"] == "Plain page"
    assert open_graph_metadata("<p>nothing</p>") == EMPTY_LINK_METADATA


def test_a_makerworld_design_gives_title_cover_and_print_settings():
    design = {
        "title": "Benchy",
        "summary": "A boat",
        "coverUrl": "https://cdn/c.png",
        "instances": [
            {
                "extention": {
                    "modelInfo": {"projectSettings": {"layerHeight": "0.2"}, "compatibility": {"nozzleDiameter": 0.4}}
                }
            }
        ],
    }
    assert makerworld_metadata(design) == {
        "title": "Benchy",
        "description": "A boat",
        "image_url": "https://cdn/c.png",
        "print_settings": {"layer_height": "0.2mm", "nozzle": "0.4mm"},
    }


def test_a_makerworld_design_without_instances_has_no_print_settings():
    assert makerworld_metadata({"title": "T"})["print_settings"] is None


def test_a_printables_model_gives_title_image_and_print_settings():
    answer = {
        "data": {
            "print": {"name": "Clip", "image": {"filePath": "m/c.png"}, "materials": [{"name": "PLA"}, {"name": None}]}
        }
    }
    assert printables_metadata(answer) == {
        "title": "Clip",
        "description": None,
        "image_url": "https://media.printables.com/m/c.png",
        "print_settings": {"material": "PLA"},
    }


def test_a_printables_answer_without_a_model_is_empty_but_for_its_keys():
    assert printables_metadata({"data": {"print": None}}) == EMPTY_LINK_METADATA


def test_the_id_of_a_model_comes_from_the_address():
    assert makerworld_design_id("https://makerworld.com/en/models/123-box") == "123"
    assert makerworld_design_id("https://makerworld.com/en") is None
    assert printables_model_id("https://www.printables.com/model/45-clip") == "45"
    assert printables_model_id("https://www.printables.com/de/models/46") == "46"
    assert printables_model_id("https://www.printables.com/") is None


def test_only_an_http_address_is_requested():
    assert is_http_url("https://a.test/x") is True
    assert is_http_url("ftp://a.test/x") is False


def test_a_host_matches_a_domain_only_by_its_name_or_as_a_subdomain():
    assert is_host_or_subdomain("https://makerworld.com/x", "makerworld.com")
    assert is_host_or_subdomain("https://www.makerworld.com/x", "makerworld.com")
    assert not is_host_or_subdomain("https://evil.test/makerworld.com", "makerworld.com")


def test_an_enriched_link_gives_the_cover_only_to_a_project_without_one():
    metadata = {"image_url": "https://x/y.png"}
    assert cover_of_enriched_link(None, metadata) == "https://x/y.png"
    assert cover_of_enriched_link("", metadata) == "https://x/y.png"
    assert cover_of_enriched_link("/api/projects/1/cover", metadata) is None
    assert cover_of_enriched_link(None, {"image_url": None}) is None
