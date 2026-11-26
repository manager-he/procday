from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service


def test_invalid_main_menu_choice_reprompts_and_quit_is_clean(app_service, run_app):
    output = run_app(app_service, ["invalid", "q"])

    assert any("Choose one of: 1, 2, 3, 4, 5, q." in line for line in output)
    assert output[-1] == "Goodbye."


def test_cancel_at_main_menu_returns_to_menu(app_service, run_app):
    output = run_app(app_service, [":cancel", "q"])

    assert "Cancelled." in output
    assert output[-1] == "Goodbye."


def test_first_launch_asks_for_a_name_and_sets_up_the_user(run_app):
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory)

    output = run_app(service, ["Gene", "q"])

    assert "Welcome! Let's set up your profile." in output
    assert "Hello, Gene." in output
    assert service.user().name == "Gene"
    assert "\nGene" in run_app(service, ["q"])
